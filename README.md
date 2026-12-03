# zhihu-daily-longshot

把知乎 App 里的高赞回答，在安卓模拟器里逐屏截图、拼接成一张可读的竖版长图。

- 从**问题标题**开始截，标题以上的搜索栏/导航栏全部切掉
- 自动给作者头像、签名、关注按钮、赞同行**打马赛克**，只保留作者 ID
- 截到**「编辑于 / 发布于」那一行**为止，「相关圈子」「评论区」都不带
- 每天从推荐流批量采 30 条，可按关键词筛选选题方向
- 支持断点续采（重跑只补没采过的）

## 效果

```
问题标题
知乎 · 1,032 个回答 · 3,788 个关注
[头像马赛克] 作者ID  [签名马赛克] [关注按钮马赛克]
正文第 1 屏 ……
（逐屏拼接，内容连续无重叠）
[图片] ……
……
编辑于 2026-11-14 11:26 · 广西      ← 到这里结束
```

单条输出为 `1080 x N` 的 PNG，短回答几千像素，长图文回答可达 4 万像素。

## 安装

```bash
pip install pillow numpy opencv-python
```

需要：

1. **MuMu Player 12**（默认 `D:\Program Files\Netease\MuMu Player 12\`，可用环境变量 `MUMU_PLAYER` 指定 `MuMuPlayer.exe`）
2. **adb**（默认 `D:\DSH\tools\platform-tools\adb.exe`，可用 `ADB` 覆盖）
3. 模拟器里装好知乎 App 并**登录**（账号被停用也能正常浏览）

```bash
adb connect 127.0.0.1:16384
adb devices        # 应该看到 127.0.0.1:16384  device
```

## 使用

```powershell
# 采一条（当前已在回答详情页）
python scripts/zhihu_longshot.py capture out.png

# 从推荐流采 30 条
python scripts/zhihu_daily.py 20

# 一键全自动：启动模拟器 → 连接 adb → 打开知乎 → 采集 → 打日志
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_daily.ps1
```

产物默认在仓库根目录，每天一个文件夹，文件名是 `日期-番号.png`：

```
out/
  2026-12-03/
    2026-12-03-01.png
    2026-12-03-02.png
    ...
    index.md         当天清单（标题 + 尺寸）
    _titles.txt      断点续采用
  2026-12-04/
    ...
```

## 配置（环境变量）

| 变量 | 默认 | 说明 |
|---|---|---|
| `ADB` | `D:\DSH\tools\platform-tools\adb.exe` | adb 路径 |
| `ADB_SERIAL` | `127.0.0.1:16384` | 设备序列号 |
| `MUMU_PLAYER` | MuMu 安装路径下的 `MuMuPlayer.exe` | 模拟器主程序 |
| `ZHIHU_OUT` | 仓库根目录 | 长图输出根目录 |
| `ZHIHU_DIR` | `run_daily.ps1` 的上一级 | 运行目录 |
| `ZHIHU_COUNT` | `20` | 每次采集条数 |

`scripts/zhihu_longshot.py` 顶部还有 `TOP_CROP` / `BOTTOM_CROP` / `MAX_SHOTS`，换分辨率时改这里。

## 每天自动跑

Windows 任务计划程序：

```powershell
schtasks /create /tn "ZhihuDailyLongshot" /tr "powershell -NoProfile -ExecutionPolicy Bypass -File D:\path\to\scripts\run_daily.ps1" /sc daily /st 08:00
```

## 已知限制

- 屏幕尺寸按 1080x1920 调的，其他分辨率要改裁剪参数
- 超长图文回答可能撞 `MAX_SHOTS` 上限被截断
- 模拟器 + 拼接吃内存，机器内存紧张时可能失败
- 仅用于个人阅读备份，请遵守知乎用户协议，不要二次分发

## License

MIT
