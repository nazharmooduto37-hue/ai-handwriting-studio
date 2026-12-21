# Start AI Handwriting Studio without needing the compiled launcher.
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$exe = Join-Path $root 'AI手写工坊.exe'
if (Test-Path -LiteralPath $exe) {
    Start-Process -FilePath $exe
    exit 0
}

$pyw = Join-Path $root '.venv\Scripts\pythonw.exe'
$app = Join-Path $root 'app\app.py'
if (-not (Test-Path -LiteralPath $pyw) -or -not (Test-Path -LiteralPath $app)) {
    Write-Host 'Environment is not ready. Run setup.ps1 first.' -ForegroundColor Yellow
    exit 1
}
Start-Process -FilePath $pyw -ArgumentList ('"' + $app + '"') -WorkingDirectory $root
