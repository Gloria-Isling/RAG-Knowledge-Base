# 第一次打开终端也可以运行：先进入本脚本目录，再用 uv 准备环境。
param([switch]$Full)
$ErrorActionPreference = 'Stop'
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
& uv run --no-sync streamlit run app.py --server.address 127.0.0.1 --browser.gatherUsageStats false
