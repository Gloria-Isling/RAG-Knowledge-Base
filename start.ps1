# 第一次打开终端也可以运行：先进入本脚本目录，再用 uv 准备环境。
param([switch]$Full)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONUTF8 = '1'
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    throw '请先安装 uv：https://docs.astral.sh/uv/getting-started/installation/'
}
$syncArgs = @('sync', '--locked')
if ($Full) { $syncArgs += @('--extra', 'dense') }
& uv @syncArgs
if ($LASTEXITCODE -ne 0) { throw '环境安装失败，请检查上方日志。' }
& uv run --no-sync python import_corpus.py --verify-only
if ($LASTEXITCODE -ne 0) { throw '内置资料验证失败。' }
# 跳过首次启动的邮箱询问；手动打开下面的地址即可使用页面。
$demoPort = if ($env:STREAMLIT_SERVER_PORT) { $env:STREAMLIT_SERVER_PORT } else { '8501' }
Write-Host "启动后请打开 http://127.0.0.1:$demoPort ，保持这个终端开启。"
& uv run --no-sync streamlit run app.py --server.address 127.0.0.1 --server.headless true --browser.gatherUsageStats false
if ($LASTEXITCODE -ne 0) { throw '页面启动失败，请检查上方日志。' }
