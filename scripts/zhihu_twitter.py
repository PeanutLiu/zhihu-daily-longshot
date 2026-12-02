# -*- coding: utf-8 -*-
"""
把知乎长图切成推特竖图尺寸（1080x1350，4:5）

切法：
  1. 优先用采集时记录的图片块位置（<原图名>_blocks.json），切点绝不落在图片里；
  2. 其余位置只在"连续纯白带"处切，保证不切断正文；
  3. 图片放不下时整张移到下一页，上一页底部留白。

命名：原图名 + "-01"、"-02" …（例：2026-12-03-05.png -> 2026-12-03-05-01.png）
输出：与原图同目录。

用法：
  python zhihu_twitter.py 输入长图
  python zhihu_twitter.py 输入目录          # 批量处理目录下所有 png 长图
"""
import json
import os
import re
import sys

import numpy as np
from PIL import Image

W_TARGET = 1080
H_TARGET = 1350
SEARCH = 260          # 在理想切点上下这么远找白带
WHITE_RATIO = 0.004   # 一行非白像素比例低于此值视为"白行"
MIN_BAND = 6          # 连续白行至少这么多才算白带
MIN_PAGE = 300        # 一页最少内容高度
IMG_PAD = 8           # 图片块周围额外避让


def load_scaled(path: str) -> Image.Image:
    im = Image.open(path).convert("RGB")
    if im.width != W_TARGET:
        h = max(1, round(im.height * W_TARGET / im.width))
        im = im.resize((W_TARGET, h), Image.LANCZOS)
    return im


def row_nonwhite(im: Image.Image, chunk: int = 600) -> np.ndarray:
    """每行非白像素占比，分块算，省内存"""
    g = np.asarray(im.convert("L"), dtype=np.uint8)
    h = g.shape[0]
    out = np.empty(h, dtype=np.float32)
    for y0 in range(0, h, chunk):
        y1 = min(h, y0 + chunk)
        out[y0:y1] = (g[y0:y1] < 240).mean(axis=1)
    return out


def white_bands(nonwhite: np.ndarray, min_len: int = MIN_BAND):
    bands = []
    start = None
    for y, v in enumerate(nonwhite):
        if v < WHITE_RATIO:
            if start is None:
                start = y
        else:
            if start is not None:
                if y - start >= min_len:
                    bands.append((start, y))
                start = None
    if start is not None and len(nonwhite) - start >= min_len:
        bands.append((start, len(nonwhite)))
    return bands


def in_blocks(a: int, b: int, blocks) -> bool:
    for x, y in blocks:
        if a < y + IMG_PAD and b > x - IMG_PAD:
            return True
    return False


def cut_positions(nonwhite: np.ndarray, height: int, blocks=None) -> list:
    blocks = blocks or []
    bands = white_bands(nonwhite)
    cuts = []
    y = 0
    while y + H_TARGET < height:
        ideal = y + H_TARGET
        lo, hi = max(y + MIN_PAGE, ideal - SEARCH), min(height - 1, ideal + SEARCH)
        best, best_d = None, None
        for a, b in bands:
            if b <= lo or a >= hi:
                continue
            c = max(lo, min(hi, (a + b) // 2))
            if in_blocks(c, c, blocks):
                continue
            d = abs(c - ideal)
            if best is None or d < best_d:
                best, best_d = c, d
        if best is None:
            # 附近没有可用的白带：挑一个不在图片块里的最接近点
            cand = None
            for blk in blocks:
                a, b = blk
                if b <= y + MIN_PAGE:
                    continue
                if a > y + MIN_PAGE and a < ideal + SEARCH:
                    cand = a - IMG_PAD
                    break
            if cand and cand - y >= MIN_PAGE:
                best = cand
            else:
                best = max(y + MIN_PAGE, ideal)
        if height - best < 150:
            break  # 剩余内容太少，并入最后一片，避免切出一张只有一行字的图
        cuts.append(best)
        y = best
    return cuts


def load_blocks(src: str, height: int):
    """读取采集时记录的图片块，并把坐标缩放到当前长图高度"""
    p = os.path.splitext(src)[0] + "_blocks.json"
    if not os.path.exists(p):
        return []
    try:
        j = json.load(open(p, encoding="utf-8"))
    except Exception:
        return []
    src_h = j.get("height") or height
    k = height / float(src_h)
    return [[int(a * k), int(b * k)] for a, b in j.get("images", [])]


def split_one(src: str, outdir=None) -> int:
    im = load_scaled(src)
    outdir = outdir or os.path.dirname(os.path.abspath(src))
    # 高度超过页面 85% 的「图片块」放不下，不予避让（否则会把整页让空）
    blocks = [(a, b) for a, b in load_blocks(src, im.height) if b - a <= H_TARGET * 0.85]
    nonwhite = row_nonwhite(im)
    cuts = cut_positions(nonwhite, im.height, blocks)
    bounds = [0] + cuts + [im.height]
    prefix = os.path.splitext(os.path.basename(src))[0]
    # 先删掉旧切片，避免重跑残留
    for old in os.listdir(outdir):
        if old.startswith(prefix + "-") and old.endswith(".png") and old != os.path.basename(src):
            try:
                os.remove(os.path.join(outdir, old))
            except Exception:
                pass
    n = 0
    for i in range(len(bounds) - 1):
        a, b = bounds[i], bounds[i + 1]
        if b - a < 40:
            continue
        seg = im.crop((0, a, W_TARGET, b))
        if seg.height > H_TARGET:
            seg = seg.crop((0, 0, W_TARGET, H_TARGET))
        if (np.asarray(seg.convert("L")) < 240).mean() < 0.01:
            continue
        canvas = Image.new("RGB", (W_TARGET, H_TARGET), "white")
        canvas.paste(seg, (0, 0))
        n += 1
        canvas.save(os.path.join(outdir, "%s-%02d.png" % (prefix, n)))
    return n


def main():
    if len(sys.argv) < 2:
        print("用法: python zhihu_twitter.py <长图或目录>")
        return
    src = sys.argv[1]
    total = 0
    if os.path.isdir(src):
        for name in sorted(os.listdir(src)):
            if not name.lower().endswith(".png"):
                continue
            if "_blocks" in name or re.match(r"^\d{4}-\d{2}-\d{2}-\d{2}-\d{2}\.png$", name):
                continue  # 跳过已切好的片和元数据（长图是 4 段数字，切片是 5 段）
            k = split_one(os.path.join(src, name))
            total += k
            print("%-30s -> %d 张" % (name, k))
    else:
        total = split_one(src)
        print("%s -> %d 张" % (os.path.basename(src), total))
    print("共 %d 张" % total)


if __name__ == "__main__":
    main()
