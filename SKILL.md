---
name: zhihu-daily-longshot
description: 在 Windows 上用 MuMu 安卓模拟器 + adb 从知乎 App 自动采集高赞回答，逐屏截图拼接成竖版长图（自动切掉标题以上、给作者资料打码只留 ID、截到「编辑于/发布于」行）。当用户要「每天抓知乎高赞回答」「知乎回答转长图」「把知乎回答存成图片」「知乎日报截图」时使用。
---

# 知乎高赞回答 → 长图

在安卓模拟器里跑真实知乎 App，用 adb 逐屏截图再拼接，产出从问题标题到回答末尾时间行的整篇竖版长图。

## 前置条件

| 依赖 | 说明 |
|---|---|
| MuMu Player 12 | 默认 `D:\Program Files\Netease\MuMu Player 12\shell\MuMuPlayer.exe`，可用 `MUMU_PLAYER` 覆盖 |
| adb | 默认 `D:\DSH\tools\platform-tools\adb.exe`，可用 `ADB` 覆盖 |
| 知乎 App | 模拟器内已安装 `com.zhihu.android` 且**已登录**（账号停用也能浏览） |
| Python | `pip install pillow numpy opencv-python` |

模拟器默认 adb 端口 `16384`（`ADB_SERIAL=127.0.0.1:16384`）。屏幕按 1080x1920 设计，其他分辨率需改 `TOP_CROP` / `BOTTOM_CROP` / 手指坐标。

## 用法

```powershell
# 单条：当前已在某回答详情页，直接采集
cd scripts
python zhihu_longshot.py capture out.png

# 每日 20 条：从推荐流逐条点开采集
python zhihu_daily.py 20

# 全自动（启动模拟器 → 开知乎 → 采集 → 汇总日志）
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_daily.ps1
```

输出在 `ZHIHU_OUT`（默认仓库根目录）/`yyyy-MM-dd`/ ，文件名 `<日期>-<番号>.png`（如 `2026-12-03-01.png`），同目录还有 `index.md` 清单和 `_titles.txt` 标题记录。重跑只补没采过的，可断点续采。

## 采集流程（脚本已实现）

1. `scroll_to_top()`：连拖 8 次回到回答顶部
2. 每屏：`screencap` → `adb pull` → 裁掉顶部导航（`TOP_CROP=120`）与底部赞同栏（`BOTTOM_CROP=1845`）
3. 相邻屏用 `cv2.matchTemplate(TM_SQDIFF_NORMED)` 在已拼图底部找重叠位置，PIL 增量 `paste` 拼接
4. `uiautomator dump` 解析文本节点：第一屏从问题标题开始裁、识别「编辑于/发布于/`2026-xx-xx hh:mm`/`N 小时前`」作为结束行并精确裁到该行
5. 打码：作者栏（头像、徽章、签名、关注按钮、赞同行）整体马赛克，再把 ID 区域贴回原图保持清晰

## 选题过滤

`zhihu_daily.py` 的 `TOPIC_KEYWORDS` 控制选题（默认偏海外华人关心的历史/时政/经济/军事）。要换方向直接改这个元组。

## 踩过的坑

- **MuMu 安装器报 `Nemu Server Network Error 203`**：是 WinHTTP 代理没清，`netsh winhttp reset proxy`（需提权）后重启安装器。
- **拼接 OOM**：不要用 `np.vstack` 累积大图（几十屏会分配数百 MB），逐张 PIL `paste`。
- **`"编辑于"` 匹配不到**：知乎有的回答结尾是 `2026-11-29 20:39・北京`（点号是全角 `・`）或 `5 小时前・重庆`，要用正则 `^(\d+\s*(分钟|小时|天)前|\d{4}-\d{2}-\d{2})` 且整行长度 ≤40。
- **`"个回答"` 误匹配**：不要用 `个回答` 当结束标记，正文里会出现「某个回答」。
- **进入详情页不在顶部**：知乎会恢复上次滚动位置，采集前必须 `scroll_to_top()`。
- **返回后重复采同一条**：推荐流 back 后滚动量不足会点到同一张卡，要用标题集合去重。
- **长回答超过上限**：`MAX_SHOTS` 默认 80，超长图文仍可能截断。
- **powershell 5.1 中文乱码**：`.ps1` 必须存成 UTF-8 **BOM**，脚本内日志用纯英文。
- **内存紧张**：模拟器 + 拼接同时吃内存，机器只剩不到 1GB 时容易 `MemoryError`，先关后台程序。

## 合规提醒

仅用于个人阅读备份；采集的是公开内容，不要二次分发牟利，注意知乎用户协议与著作权。
