# -*- coding: utf-8 -*-
"""
知乎每日 20 条高赞回答长图
流程: 推荐流 -> 逐条点开 -> 逐屏截图拼接 -> 返回 -> 下一条
"""
import os
import re
import sys
import time
import datetime

from PIL import Image
from zhihu_longshot import sh, dump_nodes, capture, scroll_to_top

SKIP_WORDS = ("赞同", "收藏", "评论", "关注", "推荐", "热榜", "故事", "圈子",
              "知识", "直播", "北京", "邀请回答", "写回答", "搜索",
              "回答 ·", "个回答", "编辑于", "发布于", "共有", "条评论", "万元",
              "展开", "查看全部", "赞同了", "不感兴趣")

# 海外华人受众关心的选题（标题命中任一关键词才采集）
TOPIC_KEYWORDS = (
    "移民", "润", "回国", "出国", "海外", "留学", "绿卡", "华侨", "华人", "外派", "签证", "护照",
    "美国", "日本", "欧洲", "新加坡", "加拿大", "澳洲", "英国", "德国", "俄罗斯", "乌克兰", "以色列", "中东",
    "经济", "房价", "就业", "失业", "内卷", "躺平", "消费", "工资", "物价", "裁员", "考公", "降薪", "存款",
    "教育", "高考", "医疗", "养老", "生育", "婚姻", "彩礼", "社保", "退休",
    "台湾", "香港", "新疆", "西藏", "大陆", "国内", "中国",
    "文革", "大跃进", "抗战", "民国", "苏联", "改革开放", "历史", "朝鲜战争", "越战",
    "体制", "公务员", "国企", "民营", "外交", "中美", "贸易", "关税", "战争", "军事", "政治",
    "科技", "AI", "人工智能", "芯片", "新能源", "电动车", "制造业", "供应链",
)


def is_topic_ok(t):
    return any(k in t for k in TOPIC_KEYWORDS)


def pick_cards(loose=False):
    """loose=True 时不按海外华人话题关键词过滤（候选不足时兜底，防死循环）"""
    nodes = dump_nodes(os.path.join(os.path.dirname(os.path.abspath(__file__)), "_u_feed.xml"))
    cand = []
    for (t, d, x1, y1, x2, y2) in nodes:
        if not t:
            continue
        t = t.strip()
        if len(t) < 8 or len(t) > 120:
            continue
        h = y2 - y1
        # font_scale=2.0 实测：卡片标题单行 h≈86、两行 h≈170；正文摘要单行 h≈67、两行 h≈135
        one_line = 70 <= h <= 105
        two_line = 155 <= h <= 185
        if not (one_line or two_line):
            continue
        if y1 < 200 or y2 > 1700:
            continue
        if x1 > 70:
            continue
        if any(k in t for k in SKIP_WORDS):
            continue
        if (x2 - x1) < 400:
            continue
        if not loose and not is_topic_ok(t):
            continue
        cand.append((y1, t, (x1 + x2) // 2, (y1 + y2) // 2))
    cand.sort()
    return cand


def generate_index(outdir):
    """在日期目录里生成 index.md 清单；文件名规则 <日期>-<序号>.png"""
    day = os.path.basename(outdir)
    titles = {}
    tf = os.path.join(outdir, "_titles.txt")
    if os.path.exists(tf):
        for line in open(tf, encoding="utf-8"):
            parts = line.rstrip("\n").split("\t")
            if len(parts) >= 2:
                titles[parts[0].strip()] = parts[1].strip()
    pngs = os.listdir(outdir)
    files = sorted(f for f in pngs if re.match(r"^\d{4}-\d{2}-\d{2}-\d{2}\.png$", f))
    lines = [
        "# 知乎高赞回答长图 · " + day,
        "",
        "共 %d 条，每条为一张竖版长图（从问题标题截到回答末尾时间行），并切成 1080x1350 推特竖图。" % len(files),
        "",
        "| # | 文件 | 标题 | 尺寸 | 切片 |",
        "|---|---|---|---|---|",
    ]
    for f in files:
        key = f[:-4]
        try:
            im = Image.open(os.path.join(outdir, f))
            size = f"{im.width}x{im.height}"
        except Exception:
            size = "-"
        tiles = len([x for x in pngs if re.match(r"^%s-\d{2}\.png$" % re.escape(key), x)])
        lines.append("| %s | %s | %s | %s | %d 张 |" % (
            key.split("-")[-1], f, titles.get(key, "").replace("|", "/"), size, tiles))
    with open(os.path.join(outdir, "index.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    print("清单已生成: " + os.path.join(outdir, "index.md"))


def main(n=20):
    outdir = os.path.join(r"D:\自媒体\zhihu-shot", datetime.date.today().isoformat())
    os.makedirs(outdir, exist_ok=True)
    day = os.path.basename(outdir)
    done = 0
    seen = set()
    tf = os.path.join(outdir, "_titles.txt")
    if os.path.exists(tf):
        for line in open(tf, encoding="utf-8"):
            parts = line.strip().split("\t")
            if len(parts) >= 2 and parts[1]:
                seen.add(parts[1])
    existing = len(seen)
    # 用实际文件里最大的编号做基准，避免补采时覆盖已删除条目腾出的编号
    nums = [int(m.group(1)) for f in os.listdir(outdir)
            if (m := re.match(r"^%s-(\d{2})\.png$" % re.escape(day), f))]
    idx_base = max(nums) if nums else 0
    target = max(0, n - existing)
    print(f"已有 {existing} 条，本次补 {target} 条")
    tries = 0
    stuck = 0
    while done < target and tries < n * 8:
        tries += 1
        loose = stuck >= 4
        cards = pick_cards(loose=loose)
        card = None
        for c in cards:
            if c[1] not in seen:
                card = c
                break
        if not card:
            print(f"没有新卡片，向下滚动 (已 {existing+done}/{n})" + ("，已放宽话题过滤" if loose else ""))
            sh("shell", "input", "swipe", "540", "1550", "540", "650", "650")
            time.sleep(2)
            stuck += 1
            if stuck >= 10:
                # 滚到底了：回到顶部重新找
                print("连续无候选，回到推荐流顶部重新找")
                try:
                    scroll_to_top(6)
                except Exception:
                    pass
                stuck = 0
            continue
        stuck = 0
        y1, t, cx, cy = card
        idx = idx_base + done + 1
        print(f"[{idx}/{n}] 卡片: {t[:34]} @({cx},{cy})")
        sh("shell", "input", "tap", str(cx), str(cy))
        time.sleep(5)
        out = os.path.join(outdir, "%s-%02d.png" % (day, idx))
        ok = capture(out)
        sh("shell", "input", "keyevent", "KEYCODE_BACK")
        time.sleep(2.5)
        if ok:
            done += 1
            seen.add(t)
            with open(os.path.join(outdir, "_titles.txt"), "a", encoding="utf-8") as f:
                f.write(f"{day}-{idx:02d}\t{t}\n")
        else:
            seen.add(t)
        sh("shell", "input", "swipe", "540", "1550", "540", "700", "600")
        time.sleep(1.8)
    print(f"完成 {done}/{n}")
    generate_index(outdir)


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    main(n)
