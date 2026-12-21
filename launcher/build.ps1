# Build the tiny Windows launcher (AI手写工坊.exe) with the built-in .NET Framework compiler.
# Usage: powershell -ExecutionPolicy Bypass -File .\launcher\build.ps1
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$src  = Join-Path $PSScriptRoot 'Launcher.cs'
$icon = Join-Path $PSScriptRoot 'icon\favicon.ico'
$out  = Join-Path $root 'AI手写工坊.exe'
$csc  = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'

if (-not (Test-Path $csc)) {
    Write-Host 'csc.exe (.NET Framework 4.x) was not found; use start.ps1 instead.'
    exit 1
}
if (-not (Test-Path $src)) { throw "Missing launcher source: $src" }

$argsList = @(
    '/nologo', '/target:winexe', '/platform:anycpu', '/optimize+', '/codepage:65001',
    ('/win32icon:' + $icon),
    ('/out:' + $out),
    '/r:System.Windows.Forms.dll', '/r:System.Drawing.dll',
    $src
)
& $csc @argsList
if ($LASTEXITCODE -ne 0 -or -not (Test-Path $out)) {
    Write-Host 'Launcher build failed; the app can still be started with start.ps1.'
    exit 1
}
Write-Host ("Launcher built: {0} ({1:N0} bytes)" -f $out, (Get-Item -LiteralPath $out).Length)
