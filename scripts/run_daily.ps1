$ErrorActionPreference = 'Continue'

# 可通过环境变量覆盖，默认值为本机安装位置
$adb    = if ($env:ADB)          { $env:ADB }          else { "D:\DSH\tools\platform-tools\adb.exe" }
$serial = if ($env:ADB_SERIAL)   { $env:ADB_SERIAL }   else { "127.0.0.1:16384" }
$mumu   = if ($env:MUMU_PLAYER)  { $env:MUMU_PLAYER }  else { "D:\Program Files\Netease\MuMu Player 12\shell\MuMuPlayer.exe" }
$dir    = if ($env:ZHIHU_DIR)    { $env:ZHIHU_DIR }    else { Split-Path -Parent $PSScriptRoot }
$count  = if ($env:ZHIHU_COUNT)  { [int]$env:ZHIHU_COUNT } else { 20 }
$logdir = Join-Path $dir "logs"
New-Item -ItemType Directory -Force -Path $logdir | Out-Null
$log = Join-Path $logdir ("run_" + (Get-Date -Format "yyyyMMdd_HHmm") + ".log")

function Log($m) {
    $line = "{0} {1}" -f (Get-Date -Format "HH:mm:ss"), $m
    Write-Output $line
    Add-Content -Path $log -Value $line -Encoding UTF8
}

# ---- 互斥锁：Grok Bot / 定时任务同时触发时只跑一个 ----
$lockFile = Join-Path $logdir ".running"
if (Test-Path $lockFile) {
    $age = (Get-Date) - (Get-Item $lockFile).LastWriteTime
    if ($age.TotalHours -lt 3) {
        Write-Output "已有采集在运行（锁文件不到 3 小时），本次跳过"
        exit 0
    }
    Remove-Item $lockFile -Force -ErrorAction SilentlyContinue
}
Set-Content -Path $lockFile -Value (Get-Date -Format "o") -Encoding UTF8

try {

Log "=== 每日知乎采集开始 ==="

# 1. MuMu 启动
if (-not (Get-Process MuMuPlayer -ErrorAction SilentlyContinue)) {
    Log "MuMu 未运行，启动中..."
    if (Test-Path $mumu) {
        Start-Process -FilePath $mumu
        Start-Sleep -Seconds 100
    } else {
        Log "找不到 MuMuPlayer.exe: $mumu"
        exit 1
    }
} else {
    Log "MuMu 已在运行"
}

# 2. adb 连接
$ok = $false
for ($i = 0; $i -lt 5; $i++) {
    & $adb connect $serial 2>&1 | Out-Null
    Start-Sleep -Seconds 4
    $state = (& $adb -s $serial get-state 2>&1) -join ""
    if ($state -match "device") { $ok = $true; break }
    Log "adb 未就绪，重试 $($i+1)"
}
if (-not $ok) {
    Log "adb 连接失败，退出"
    exit 1
}
Log "adb 就绪"

# 3. 打开知乎并回到推荐流
# 系统字号设成 2.0（给老年读者看），设完必须重启知乎才生效
& $adb -s $serial shell settings put system font_scale 2.0 2>&1 | Out-Null
Log "系统字号 font_scale=2.0"
& $adb -s $serial shell input keyevent KEYCODE_HOME 2>&1 | Out-Null
Start-Sleep -Seconds 1
& $adb -s $serial shell am force-stop com.zhihu.android 2>&1 | Out-Null
Start-Sleep -Seconds 1
& $adb -s $serial shell monkey -p com.zhihu.android -c android.intent.category.LAUNCHER 1 2>&1 | Out-Null
Start-Sleep -Seconds 12
& $adb -s $serial shell input tap 143 1836 2>&1 | Out-Null
Start-Sleep -Seconds 3
Log "知乎已打开"

# 4. 采集
Set-Location (Join-Path $dir "scripts")
$env:PYTHONIOENCODING = "utf-8"
$env:OPENBLAS_NUM_THREADS = "1"
$env:OMP_NUM_THREADS = "1"
if (-not $env:ZHIHU_OUT) { $env:ZHIHU_OUT = $dir }
$out = & python zhihu_daily.py $count 2>&1
$out | ForEach-Object { Log $_ }

# 5. 切成推特竖图 1080x1350（不切断图片，放不下整张移到下一页）
$day = Get-Date -Format "yyyy-MM-dd"
$outdir = Join-Path $dir $day
if (Test-Path $outdir) {
    Log "开始切片 1080x1350 ..."
    $tw = & python zhihu_twitter.py $outdir 2>&1
    $tw | ForEach-Object { Log $_ }
    # 切片后再生成一次清单，让「切片」列有数
    & python -c "import zhihu_daily as D; D.generate_index(r'$outdir')" 2>&1 | ForEach-Object { Log $_ }
    $longs = Get-ChildItem $outdir -Filter "*.png" | Where-Object { $_.Name -notmatch '^\d{4}-\d{2}-\d{2}-\d{2}-\d{2}\.png$' }
    $tiles = Get-ChildItem $outdir -Filter "*.png" | Where-Object { $_.Name -match '^\d{4}-\d{2}-\d{2}-\d{2}-\d{2}\.png$' }
    Log ("采集完成: " + $longs.Count + " 条长图, " + $tiles.Count + " 张推特图 -> " + $outdir)
} else {
    Log "没有生成任何长图"
}

} finally {
    Remove-Item $lockFile -Force -ErrorAction SilentlyContinue
}

Log "=== 结束 ==="
exit 0
