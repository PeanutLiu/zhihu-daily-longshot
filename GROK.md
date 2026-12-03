# 给 Grok Bot「力天使^_^」的对接说明

这个文件是给 Grok Bot 里的助手（力天使^_^）看的。看到这份说明，你就知道怎么指挥本机做「每日知乎高赞长图」。

## 一句话触发

在 Windows 上执行：

```
D:\自媒体\zhihu-shot\zhihu.bat
```

它会**立即返回**（后台跑，约 30–60 分钟），不要等它跑完。

## 跑完之后产物在哪

```
D:\自媒体\zhihu-shot\<今天日期>\
```

- `YYYY-MM-DD-01.png` … `YYYY-MM-DD-20.png` —— 20 条高赞回答的竖版长图（2 倍字号，适合老年读者）
- `YYYY-MM-DD-NN-MM.png` —— 每条回答切成 1080x1350 的推特竖图（不切断图片，放不下就留白转下一页）
- `index.md` —— 清单：编号、文件名、标题、尺寸、切片数

## 怎么知道跑完了

读最新的日志：

```
D:\自媒体\zhihu-shot\logs\run_YYYYMMDD_HHMM.log
```

最后一行是 `=== 结束 ===`，倒数第三行左右有 `采集完成: N 条长图, M 张推特图`。

也可以直接看今天的目录里 `index.md` 有多少行。

## 注意

- 同一时间只允许跑一个：脚本里有锁文件 `logs\.running`，重复触发会直接退出并提示「已有采集在运行」。
- 需要 MuMu 模拟器在运行（脚本会自动拉起，约等 100 秒）。
- 如果日志里出现大量「页面加载失败」，是知乎临时抽风，重跑一次即可（脚本会自动跳过已有的编号，不会覆盖）。
- 脚本会把模拟器系统字号设成 2.0 并重启知乎——这是刻意的，别改回小字号。

## 相关文件

- `run_daily.ps1` —— 主流程（MuMu 启动 → adb → 字号 2.0 → 采集 → 切推特图 → 生成清单）
- `scripts/zhihu_daily.py` —— 采集 + 拼长图
- `scripts/zhihu_twitter.py` —— 切 1080x1350
- `scripts/zhihu_longshot.py` —— 截图拼接底层
- 完整技能说明：`C:\Users\Peanu\.agents\skills\zhihu-daily-longshot\SKILL.md`
- GitHub：https://github.com/PeanutLiu/zhihu-daily-longshot
