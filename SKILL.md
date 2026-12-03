---
name: zhihu-daily-longshot
description: 在 Windows 上用 MuMu 安卓模拟器 + adb 从知乎 App 自动采集高赞回答，逐屏截图拼接成竖版长图（自动切掉标题以上、给作者资料打码只留 ID、截到「编辑于/发布于」行），再切成 1080x1350 推特竖图（不切断图片）。当用户要「每天抓知乎高赞回答」「知乎回答转长图」「把知乎回答切成推特图」「知乎日报截图」时使用。
---

# 知乎高赞回答 → 长图 → 推特图

在安卓模拟器里跑真实知乎 App，用 adb 逐屏截图再拼接，产出从问题标题到回答末尾时间行的整篇竖版长图，再切成 1080x1350（4:5）的推特竖图。

## 前置条件

| 依赖 | 说明 |
|---|---|
| MuMu Player 12 | 默认 `D:\Program Files\Netease\MuMu Player 12\shell\MuMuPlayer.exe`，可用 `MUMU_PLAYER` 覆盖 |
| adb | 默认 `D:\DSH\tools\platform-tools\adb.exe`，可用 `ADB` 覆盖 |
| 知乎 App | 模拟器内已安装 `com.zhihu.android` 且**已登录**（账号停用也能浏览） |
| Python | `pip install pillow numpy opencv-python` |

模拟器默认 adb 端口 `16384`（`ADB_SERIAL=127.0.0.1:16384`）。屏幕按 1080x1920 设计，其他分辨率需改 `TOP_CROP` / `BOTTOM_CROP` / 手指坐标。

**字号**：跑 `run_daily.ps1` 会自动把模拟器系统字号设成 `font_scale=2.0`（面向老年读者，一屏约 12 行字）；手动跑 `zhihu_longshot.py` 前记得先设一次并重启知乎，否则还是小字。改字号后卡片/摘要的行高会变，必须同步校准 `pick_cards()` 的判据。

## 用法

```powershell
# 单条：当前已在某回答详情页，直接采集
cd scripts
python zhihu_longshot.py capture out.png

# 每日 20 条：从推荐流逐条点开采集
python zhihu_daily.py 20

# 切片：长图 -> 1080x1350 推特图（同目录，文件名 = 原图名 + -01/-02…）
python zhihu_twitter.py ..\2026-12-03

# 全自动（启动模拟器 → 开知乎 → 采集 → 切片 → 汇总日志）
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_daily.ps1
```

输出在 `ZHIHU_OUT`（默认仓库根目录）/`yyyy-MM-dd`/，长图文件名 `<日期>-<番号>.png`（如 `2026-12-03-01.png`），切片是 `2026-12-03-01-01.png`…，同目录还有 `index.md` 清单、`_titles.txt` 标题记录、`<长图名>_blocks.json` 图片块坐标。重跑只补没采过的，可断点续采。

## 被 Grok Bot / 其他 agent 触发

Grok Bot（或任何有本地命令执行能力的 agent）只需执行一行：

```bat
D:\自媒体\zhihu-shot\zhihu.bat
```

它会 `start` 一个隐藏窗口跑 `run_daily.ps1` 后**立即返回**，不会阻塞对话。跑完的产物在 `D:\自媒体\zhihu-shot\<日期>\`，日志在 `logs\run_YYYYMMDD_HHMM.log`，最后一行是 `=== 结束 ===`。

- 互斥：`run_daily.ps1` 用锁文件 `logs\.running` 防重复触发，锁文件超过 3 小时视为残留可自动清理
- 给 agent 看的说明：仓库根目录 `GROK.md`（触发命令、产物位置、怎么判断跑完、注意事项）
- 已知账号：Grok Bot 里的 teammate「力天使^_^」（id `abce97f4-e692-4834-ba2c-e8bf03b91d7e`），其 teammate 元数据存在 `%APPDATA%\Grok Bot\sand-client-persistence\*.blob` 的 `{"schemaVersion":4,"value":{"rows":[...]}}` 里，云端 sandbox 路径 `/home/box/sand-data/agents/<id>/store.db`，本地无法直接改它的指令——要靠用户在对话里说一次「执行 `D:\自媒体\zhihu-shot\zhihu.bat`」或让它读 `GROK.md`

## 采集流程（脚本已实现）

0. 启动前 `adb -s $serial shell settings put system font_scale 2.0`，再 `am force-stop com.zhihu.android` 重启 App 让字号生效 —— **字号放大 2 倍，老年人也能看清**（副作用：每屏内容变少约 45%，长图和切片相应变多，超长回答可能撞 `MAX_SHOTS`）
1. `scroll_to_top()`：连拖 8 次回到回答顶部
2. 每屏：`screencap` → `adb pull` → 裁掉顶部导航（`TOP_CROP=120`）与底部赞同栏（`BOTTOM_CROP=1845`）
3. 相邻屏用 `cv2.matchTemplate(TM_SQDIFF_NORMED)` 在已拼图底部找重叠位置，PIL 增量 `paste` 拼接（**不要用 `np.vstack`**）
4. `uiautomator dump` 解析文本节点：第一屏从问题标题开始裁、识别「编辑于/发布于/`2026-xx-xx hh:mm`/`N 小时前`」作为结束行并精确裁到该行
5. 打码：作者栏（头像、徽章、签名、关注按钮、赞同行）整体马赛克，再把 ID 区域贴回原图保持清晰
6. 记录 `content-desc="图片"` 节点的位置，按每屏在长图中的偏移换算成 `_blocks.json` 里的图片区间

## 切推特尺寸的规则

- 每片 **1080x1350（4:5）**：推特竖图最大占屏比例，时间线里不点开也能看清字
- 切点必须在**连续纯白带**上（≥6 行非白像素占比 <0.004），保证不切断正文
- **绝不切断图片**：优先用 `_blocks.json` 的图片区间避让；图片放不下就整张移到下一页，上一页底部留白
- 没有 `_blocks.json` 的老长图只能靠白带，白底线图（地图/示意图）可能被误切——重新采集即可
- 每片贴到 1080x1350 白底画布顶部；纯白页丢弃；重跑会先删掉同前缀旧片

## 选题过滤

`zhihu_daily.py` 的 `TOPIC_KEYWORDS` 控制选题（默认偏海外华人关心的历史/时政/经济/军事）。要换方向直接改这个元组。`pick_cards()` 会跳过已采标题、跳过不含关键词的卡片。

## 踩过的坑

- **MuMu 安装器报 `Nemu Server Network Error 203`**：是 WinHTTP 代理没清，`netsh winhttp reset proxy`（需提权）后重启安装器。
- **拼接 OOM**：不要用 `np.vstack` 累积大图（几十屏会分配数百 MB），逐张 PIL `paste`。
- **OpenBLAS 分配失败**（`Memory allocation still failed after 10 retries`）：机器内存紧张时 numpy 连缓冲都分不出，先设 `OPENBLAS_NUM_THREADS=1`、`OMP_NUM_THREADS=1`，并把行统计分块算。
- **白底线图骗过"白带"检测**：地图/线稿内部有整行纯白，按白带切会把它拦腰截断 —— 必须用 DOM 的图片节点坐标（`_blocks.json`）避让，纯像素判断不可靠。
- **`"编辑于"` 匹配不到**：知乎有的回答结尾是 `2026-11-29 20:39・北京`（点号是全角 `・`）或 `5 小时前・重庆`，要用正则 `^(\d+\s*(分钟|小时|天)前|\d{4}-\d{2}-\d{2})` 且整行长度 ≤40。
- **`"个回答"` 误匹配**：不要用 `个回答` 当结束标记，正文里会出现「某个回答」。
- **进入详情页不在顶部**：知乎会恢复上次滚动位置，采集前必须 `scroll_to_top()`。
- **返回后重复采同一条**：推荐流 back 后滚动量不足会点到同一张卡，要用标题集合去重。
- **长回答超过上限**：`MAX_SHOTS` 默认 80，超长图文仍可能截断。
- **powershell 5.1 中文乱码**：`.ps1` 必须存成 UTF-8 **BOM**，脚本内日志用纯英文。
- **切片重跑把片当输入**：目录模式下要跳过 `-\d{2}\.png$` 的文件，否则切片会被再切一次。
- **大字号下认不出卡片（`没有新卡片，向下滚动` 死循环）**：`font_scale=2.0` 实测卡片标题单行 `h≈86`、两行 `h≈170`；正文摘要单行 `h≈67`、两行 `h≈135`。`pick_cards()` 判据：`70 ≤ h ≤ 105` 或 `155 ≤ h ≤ 185`、`x1 ≤ 70`（标题左对齐 28，作者名 73、热榜条 79 被排除）、`宽度 > 400`、`y1 ≥ 200`。**换字号必须重新 dump 一次校准这两个高度**。
- **关键词过滤把候选滤空**：`TOPIC_KEYWORDS` 太严时一屏可能全不命中，主循环 `stuck ≥ 4` 自动切 `pick_cards(loose=True)`（不过滤话题）；`stuck ≥ 10` 说明滚到底了，`scroll_to_top(6)` 回顶再找。
- **`SKIP_WORDS` 不能含「专栏」**：会误杀「新专栏预告——房间里的象群」这类正常标题；频道 tab 文本都短于 8 字，已由长度过滤挡住。
- **`index.md` 的「切片」列全是 0**：清单在采集结束时生成、切片在其后，切完必须再跑一次 `generate_index(目录)`（`run_daily.ps1` 已把这一步补在切片之后）。
- **补采覆盖已有长图**：`idx` 若按「标题条数 + 1」算，删掉某条后补采会撞上现存编号并覆盖文件；改用「扫描目录里最大的 `日期-NN.png` 编号 + 1」（`idx_base`）。真删乱了就用临时名重排一遍再重编号。
- **整屏 `页面加载失败`**：知乎偶发限流/网络抖动，采到的是一张只有 `页面加载失败 / 重新加载` 的占位图（多屏时表现为「第1屏与上一屏相同，到底」）。采完必须抽查几张；命中占位图的条目删掉重采，别让它混进成品。
- **采到专栏文章**：卡片可能是专栏而非回答（结尾是 `欢迎参与讨论`、高度只有 1 屏），不是用户要的「回答」，应剔除。

## 合规提醒

仅用于个人阅读备份；采集的是公开内容，不要二次分发牟利，注意知乎用户协议与著作权。
