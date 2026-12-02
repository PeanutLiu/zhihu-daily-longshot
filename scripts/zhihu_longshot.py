# -*- coding: utf-8 -*-
"""
知乎回答长图采集器（单条回答）
用法:
  python zhihu_longshot.py capture <输出png>
"""
import os
import re
import sys
import time
import glob
import json
import subprocess

import numpy as np
import cv2
from PIL import Image

ADB = r"D:\DSH\tools\platform-tools\adb.exe"
SERIAL = "127.0.0.1:16384"

TOP_CROP = 120      # 顶部导航栏以下
BOTTOM_CROP = 1845  # 底部操作栏以上
MAX_SHOTS = 80
SWIPE_MS = 700

END_MARKS = ("编辑于", "发布于")
TIME_RE = re.compile(r'^(\d+\s*(分钟|小时|天)前|\d{4}-\d{2}-\d{2})')


def is_end_text(t):
    """判断是否回答末尾的时间/来源行"""
    t = (t or "").strip()
    if not t:
        return False
    if t.startswith("编辑于") or t.startswith("发布于"):
        return True
    # "2026-11-29 20:39・北京" / "5 小时前・重庆" 这类行（点号可能是・或·）
    if TIME_RE.search(t) and len(t) <= 40:
        return True
    return False


def sh(*args, timeout=40):
    try:
        p = subprocess.run([ADB, "-s", SERIAL] + list(args),
                           capture_output=True, timeout=timeout)
        return p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired:
        return -1, b"", b"timeout"


def screenshot(path):
    sh("shell", "screencap", "-p", "/sdcard/_cap.png")
    rc, _, _ = sh("pull", "/sdcard/_cap.png", path)
    return rc == 0 and os.path.exists(path) and os.path.getsize(path) > 50000


def swipe_up():
    sh("shell", "input", "swipe", "540", "1600", "540", "700", str(SWIPE_MS))


def scroll_to_top(n=8):
    """往下拖，把页面拉回顶部"""
    for _ in range(n):
        sh("shell", "input", "swipe", "540", "600", "540", "1700", "250")
        time.sleep(0.35)


def dump_nodes(local_xml):
    """返回 [(text, desc, x1,y1,x2,y2), ...]"""
    sh("shell", "uiautomator", "dump", "/sdcard/_u.xml", timeout=30)
    sh("pull", "/sdcard/_u.xml", local_xml, timeout=30)
    try:
        xml = open(local_xml, encoding="utf-8").read()
    except Exception:
        return []
    out = []
    for m in re.finditer(r'<node[^>]*?/?>', xml):
        s = m.group(0)
        t = re.search(r'text="([^"]*)"', s)
        d = re.search(r'content-desc="([^"]*)"', s)
        b = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', s)
        if b:
            out.append((t.group(1) if t else "", d.group(1) if d else "",
                        int(b.group(1)), int(b.group(2)), int(b.group(3)), int(b.group(4))))
    return out


def find_title_y(nodes):
    """问题标题的 y（从标题开始截图，标题以上全部切掉）"""
    for (t, d, x1, y1, x2, y2) in nodes:
        if t and len(t.strip()) > 6 and 120 <= y1 <= 330 and (x2 - x1) > 420 and x1 < 140:
            return max(0, y1 - 8)
    return TOP_CROP


def find_author_name(nodes):
    # 先找头像（无文字、近似正方形、靠左）
    avatar = None
    for (t, d, x1, y1, x2, y2) in nodes:
        if t:
            continue
        w, h = x2 - x1, y2 - y1
        if 44 <= w <= 120 and 44 <= h <= 120 and x1 < 200 and 250 <= y1 <= 390:
            avatar = (x1, y1, x2, y2)
            break
    cand = []
    for (t, d, x1, y1, x2, y2) in nodes:
        t = (t or "").strip()
        if not t or len(t) > 16:
            continue
        if any(k in t for k in ("收录于", "编辑于", "发布于", "赞同", "关注", "回答", "文章", "·")):
            continue
        if avatar:
            if y1 >= avatar[1] - 12 and y2 <= avatar[3] + 12 and x1 >= avatar[2] - 6:
                cand.append((y1, t, x1, y1, x2, y2))
    if cand:
        cand.sort()
        return cand[0][1:]
    # 回退：头像右侧第一段短文本
    for (t, d, x1, y1, x2, y2) in nodes:
        t = (t or "").strip()
        if 2 <= len(t) <= 16 and 260 <= y1 <= 340 and 80 <= x1 <= 540 and (x2 - x1) < 430:
            if not any(k in t for k in ("收录于", "编辑于", "发布于", "赞同", "关注", "回答", "·")):
                return (t, x1, y1, x2, y2)
    return None


def mosaic(im, box, block=14):
    x1, y1, x2, y2 = [int(v) for v in box]
    x1, y1 = max(0, x1), max(0, y1)
    x2, y2 = min(im.width, x2), min(im.height, y2)
    if x2 - x1 < 4 or y2 - y1 < 4:
        return
    reg = im.crop((x1, y1, x2, y2))
    w = max(1, (x2 - x1) // block)
    h = max(1, (y2 - y1) // block)
    small = reg.resize((w, h), Image.BILINEAR)
    im.paste(small.resize((x2 - x1, y2 - y1), Image.NEAREST), (x1, y1))


def anonymize_author(img, nodes):
    """作者资料栏整体打码，只保留 ID 文字清晰"""
    orig = img.copy()
    name = find_author_name(nodes)
    print(f"    [author] {name}")
    if name:
        _, nx1, ny1, nx2, ny2 = name
        band = (0, max(0, ny1 - 20), img.width, min(img.height, ny2 + 45))
    else:
        band = (0, 270, img.width, 358)
    mosaic(img, band)
    # 单独打码"X 人赞同了该回答"那一行
    for (t, d, x1, y1, x2, y2) in nodes:
        t = (t or "").strip()
        if t and "赞同" in t and 340 <= y1 <= 460:
            mosaic(img, (0, y1 - 6, img.width, y2 + 6))
    if name:
        _, nx1, ny1, nx2, ny2 = name
        pad = 8
        box = (max(0, nx1 - pad), max(0, ny1 - pad),
               min(img.width, nx2 + pad), min(img.height, ny2 + pad))
        img.paste(orig.crop(box), (box[0], box[1]))
    return img


def find_end_y(nodes, screen_h=None):
    """找正文结束行：优先时间戳/编辑于，兜底相关圈子、写评论"""
    for (t, d, x1, y1, x2, y2) in nodes:
        if y1 <= 500:
            continue
        if is_end_text(t) or is_end_text(d):
            return y1, t
    for (t, d, x1, y1, x2, y2) in nodes:
        if y1 <= 500:
            continue
        tt = (t or "").strip()
        if tt in ("相关圈子", "写评论", "相关搜索", "查看全部回答", "欢迎参与讨论"):
            return y1, tt
    return None, None


def crop(img, bottom=None):
    return img.crop((0, TOP_CROP, img.width, bottom or BOTTOM_CROP))


def stitch(imgs, verbose=True):
    """用 PIL 增量拼接，避免整图 numpy 拷贝导致内存爆炸
    返回 (长图, 每屏在长图中的起点 y 列表)"""
    if not imgs:
        return None, []
    offsets = [0]
    result = imgs[0].convert("RGB")
    for i, img in enumerate(imgs[1:], 1):
        img = img.convert("RGB")
        hb = img.height
        search_h = min(result.height, hb + 400)
        tail = np.array(result.crop((0, result.height - search_h, result.width, result.height)).convert("L"))
        th = 140
        tmpl = np.array(img.crop((0, 0, img.width, th)).convert("L"))
        if tmpl.std() < 3:
            th = min(400, hb)
            tmpl = np.array(img.crop((0, 0, img.width, th)).convert("L"))
        res = cv2.matchTemplate(tail, tmpl, cv2.TM_SQDIFF_NORMED)
        minv, _, minloc, _ = cv2.minMaxLoc(res)
        y = result.height - search_h + minloc[1]
        if minv > 0.25 or y <= 0:
            y = max(0, result.height - hb // 2)
            if verbose:
                print(f"  [warn] shot{i}: 匹配不可靠(minv={minv:.3f})，兜底 y={y}")
        elif verbose:
            print(f"  shot{i}: y={y} minv={minv:.4f}")
        out = Image.new("RGB", (result.width, y + hb))
        out.paste(result.crop((0, 0, result.width, y)), (0, 0))
        out.paste(img, (0, y))
        result = out
        del out
        offsets.append(y)
    return result, offsets


def capture(out_png, workdir=None):
    workdir = workdir or os.path.dirname(os.path.abspath(out_png))
    os.makedirs(workdir, exist_ok=True)
    shots = []
    img_marks = []   # (屏序号, 裁剪图内 y0, y1) 图片块位置
    prev = None
    end_y = None
    ended = False
    scroll_to_top()
    print("开始逐屏截图...")
    for i in range(MAX_SHOTS):
        tmp = os.path.join(workdir, f"_cap_{i:02d}.png")
        if not screenshot(tmp):
            time.sleep(1.5)
            if not screenshot(tmp):
                print(f"  第{i}屏截图失败，停止")
                break
        img = Image.open(tmp).convert("RGB")

        nodes = dump_nodes(os.path.join(workdir, "_u.xml"))
        ey, mark = find_end_y(nodes)
        if ey:
            end_y = ey
            ended = True

        if i == 0:
            top = find_title_y(nodes)
            anonymize_author(img, nodes)
            bottom = min(end_y + 58, BOTTOM_CROP) if (ended and end_y) else BOTTOM_CROP
            cur = img.crop((0, top, img.width, bottom))
            local_off = top
        else:
            local_off = TOP_CROP
            if ended and end_y and end_y > TOP_CROP:
                # 截到"编辑于/发布于"那一行，含该行整行
                cut = min(end_y + 58, BOTTOM_CROP)
                cur = img.crop((0, TOP_CROP, img.width, cut))
            else:
                cur = crop(img)

        # 记下图片块在裁剪图里的位置，切片时避开它们
        for (_t, _d, _x1, _y1, _x2, _y2) in nodes:
            if _d == "图片":
                ly0, ly1 = _y1 - local_off, _y2 - local_off
                if ly1 > 0 and ly0 < cur.height:
                    img_marks.append((len(shots), max(0, ly0), min(cur.height, ly1)))

        if prev is not None and not ended:
            h = min(cur.height, prev.height)
            sa = cur.crop((0, 0, cur.width, h)).resize((270, max(1, h // 4)))
            sb = prev.crop((0, 0, prev.width, h)).resize((270, max(1, h // 4)))
            diff = np.mean(np.abs(np.array(sa, dtype=np.int16) - np.array(sb, dtype=np.int16)))
            if diff < 1.0:
                print(f"  第{i}屏与上一屏相同(diff={diff:.3f})，到底")
                shots.append(cur)
                break
        shots.append(cur)
        prev = cur
        print(f"  第{i}屏 ok" + (f"  [结束标记: {mark}]" if ended else ""))
        if ended:
            break
        swipe_up()
        time.sleep(1.6)

    print(f"共 {len(shots)} 屏，拼接...")
    big, offsets = stitch(shots)
    if big is None:
        print("无内容")
        return False
    big.save(out_png, quality=88)
    # 把图片块位置换算到长图坐标，写 sidecar
    merged = []
    for (_i, _y0, _y1) in img_marks:
        if _i < len(offsets):
            a, b = offsets[_i] + _y0, offsets[_i] + _y1
            if merged and a <= merged[-1][1] + 4:
                merged[-1][1] = max(merged[-1][1], b)
            else:
                merged.append([a, b])
    block_path = os.path.splitext(out_png)[0] + "_blocks.json"
    try:
        with open(block_path, "w", encoding="utf-8") as f:
            json.dump({"height": big.height, "images": merged}, f)
    except Exception as e:
        print("  [warn] blocks 写入失败:", e)
    print(f"完成: {out_png}  {big.width}x{big.height}  图片块 {len(merged)} 个")
    for t in glob.glob(os.path.join(workdir, "_cap_*.png")):
        try:
            os.remove(t)
        except Exception:
            pass
    return True


if __name__ == "__main__":
    out = sys.argv[2] if len(sys.argv) > 2 else r"D:\自媒体\zhihu-shot\long.png"
    capture(out)
