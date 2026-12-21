<#
.SYNOPSIS
  One-shot setup for AI Handwriting Studio on Windows 10/11 x64.

.DESCRIPTION
  Creates .venv, installs Python dependencies, downloads the local GGUF model
  from ModelScope, downloads the llama.cpp CPU server, and builds the launcher.
  Everything is idempotent; existing files are skipped unless -Force is given.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\setup.ps1
  powershell -ExecutionPolicy Bypass -File .\setup.ps1 -SkipModel -SkipLlama
#>
[CmdletBinding()]
param(
    [switch]$SkipVenv,
    [switch]$SkipModel,
    [switch]$SkipLlama,
    [switch]$SkipLauncher,
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
try { [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12 } catch {}
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)

$root = $PSScriptRoot
$venvDir = Join-Path $root '.venv'
$venvPy = Join-Path $venvDir 'Scripts\python.exe'
$modelName = 'qwen2.5-1.5b-instruct-q4_k_m.gguf'
$modelPath = Join-Path $root "models\$modelName"
$llamaDir = Join-Path $root 'tools\llama'
$llamaServer = Join-Path $llamaDir 'llama-server.exe'
$llamaZip = Join-Path $root 'tools\llama-bin.zip'
$modelUrl = 'https://www.modelscope.cn/models/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/master/qwen2.5-1.5b-instruct-q4_k_m.gguf'
$llamaZipName = 'llama-b13517-bin-win-cpu-x64.zip'
$llamaUrls = @(
    "https://gh-proxy.org/https://github.com/ggml-org/llama.cpp/releases/download/b13517/$llamaZipName",
    "https://github.com/ggml-org/llama.cpp/releases/download/b13517/$llamaZipName"
)

foreach ($dir in @('models', 'tools', 'logs', 'outputs', 'data')) {
    New-Item -ItemType Directory -Force -Path (Join-Path $root $dir) | Out-Null
}

function Write-Step([string]$Text) { Write-Host "`n== $Text" -ForegroundColor Cyan }
function Write-Ok([string]$Text)   { Write-Host "   $Text" -ForegroundColor Green }
function Write-Warn([string]$Text) { Write-Host "   $Text" -ForegroundColor Yellow }

function Get-Curl {
    $cmd = Get-Command curl.exe -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    return $null
}

function Download-File([string]$Url, [string]$Dest, [int]$MinBytes = 1000) {
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Dest) | Out-Null
    $curl = Get-Curl
    if ($curl) {
        & $curl -sS -L --fail --retry 3 --retry-delay 2 --connect-timeout 20 --max-time 1200 -C - -o $Dest $Url
        if ($LASTEXITCODE -eq 0 -and (Test-Path -LiteralPath $Dest) -and ((Get-Item -LiteralPath $Dest).Length -ge $MinBytes)) { return $true }
        Write-Warn "curl download failed for $Url (exit $LASTEXITCODE)"
        return $false
    }
    try {
        Invoke-WebRequest -Uri $Url -OutFile $Dest -UseBasicParsing
        return ((Test-Path -LiteralPath $Dest) -and ((Get-Item -LiteralPath $Dest).Length -ge $MinBytes))
    } catch {
        Write-Warn "download failed: $($_.Exception.Message)"
        return $false
    }
}

Write-Host 'AI Handwriting Studio - setup' -ForegroundColor White
Write-Host "Project root: $root"

# ---------------------------------------------------------------- 1. Python env
Write-Step '1/4 Python environment'
if (-not (Test-Path $venvPy)) {
    if ($SkipVenv) { throw "No .venv found, and -SkipVenv was passed." }
    $pythonCmd = $null
    $pythonArgs = @()
    if (Get-Command py -ErrorAction SilentlyContinue) {
        & py -3.12 -c "import sys" 2>$null
        if ($LASTEXITCODE -eq 0) { $pythonCmd = 'py'; $pythonArgs = @('-3.12') }
    }
    if (-not $pythonCmd -and (Get-Command python -ErrorAction SilentlyContinue)) {
        $pythonCmd = 'python'
    }
    if (-not $pythonCmd) { throw 'Python 3.12 was not found. Install Python 3.12 x64 from https://www.python.org/downloads/ and enable "Add python.exe to PATH".' }

    Write-Host "Creating .venv with $pythonCmd $($pythonArgs -join ' ')"
    & $pythonCmd @pythonArgs -m venv $venvDir
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $venvPy)) { throw 'Failed to create .venv.' }
}

if (-not $SkipVenv) {
    $req = Join-Path $root 'requirements.txt'
    $mirrors = @('https://pypi.tuna.tsinghua.edu.cn/simple', 'https://mirrors.aliyun.com/pypi/simple', '')
    $installed = $false
    foreach ($mirror in $mirrors) {
        Write-Host 'Installing Python packages...'
        if ($mirror) {
            & $venvPy -m pip install --no-cache-dir --disable-pip-version-check --progress-bar off --no-input --timeout 30 --retries 2 --prefer-binary -i $mirror -r $req
        } else {
            & $venvPy -m pip install --no-cache-dir --disable-pip-version-check --progress-bar off --no-input --timeout 30 --retries 2 --prefer-binary -r $req
        }
        if ($LASTEXITCODE -eq 0) { $installed = $true; break }
        Write-Warn "pip failed with mirror '$mirror'; trying next source."
    }
    if (-not $installed) { throw 'pip install failed. Check network access, then run setup.ps1 again.' }
    Write-Ok 'Python packages installed.'
} else {
    Write-Ok 'Skipped (installing packages).'
}

# ---------------------------------------------------------------- 2. GGUF model
Write-Step '2/4 Local GGUF model (~1.1 GB)'
$needModel = $Force -or -not (Test-Path -LiteralPath $modelPath) -or ((Get-Item -LiteralPath $modelPath).Length -lt 1000000000)
if ($SkipModel) {
    Write-Ok 'Skipped (model download).'
} elseif (-not $needModel) {
    Write-Ok "Model already present: $modelName"
} else {
    Write-Host 'Downloading Qwen2.5-1.5B-Instruct Q4_K_M from ModelScope...'
    if (Test-Path -LiteralPath $modelPath) { Remove-Item -LiteralPath $modelPath -Force -ErrorAction SilentlyContinue }
    $ok = Download-File -Url $modelUrl -Dest $modelPath -MinBytes 1000000000
    if (-not $ok) { throw 'Model download failed. Re-run setup.ps1 (it resumes partial curl downloads) or download it manually into models\.' }
    Write-Ok ("Model ready: {0:N1} MB" -f ((Get-Item -LiteralPath $modelPath).Length / 1MB))
}

# ---------------------------------------------------------------- 3. llama.cpp
Write-Step '3/4 llama.cpp CPU server'
if ($SkipLlama) {
    Write-Ok 'Skipped (llama.cpp download).'
} elseif ((Test-Path -LiteralPath $llamaServer) -and -not $Force) {
    Write-Ok 'llama-server.exe already present.'
} else {
    $gotZip = $false
    foreach ($url in $llamaUrls) {
        Write-Host "Downloading llama.cpp server..."
        if (Download-File -Url $url -Dest $llamaZip -MinBytes 10000000) { $gotZip = $true; break }
    }
    if (-not $gotZip) { throw 'llama.cpp download failed. Check network access and retry setup.ps1.' }
    if (Test-Path -LiteralPath $llamaDir) { Remove-Item -LiteralPath $llamaDir -Recurse -Force }
    New-Item -ItemType Directory -Force -Path $llamaDir | Out-Null
    Expand-Archive -LiteralPath $llamaZip -DestinationPath $llamaDir -Force
    Remove-Item -LiteralPath $llamaZip -Force -ErrorAction SilentlyContinue
    if (-not (Test-Path -LiteralPath $llamaServer)) { throw 'llama-server.exe was not found after extracting the archive.' }
    Write-Ok 'llama.cpp CPU server ready.'
}

# ---------------------------------------------------------------- 4. launcher
Write-Step '4/4 Desktop launcher'
if ($SkipLauncher) {
    Write-Ok 'Skipped (launcher build).'
} else {
    $build = Join-Path $root 'launcher\build.ps1'
    if (Test-Path -LiteralPath $build) {
        & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $build
        if ($LASTEXITCODE -eq 0) { Write-Ok 'AI手写工坊.exe built.' }
        else { Write-Warn 'Launcher build skipped; use start.ps1 to launch.' }
    } else {
        Write-Warn 'Launcher source not found; use start.ps1 to launch.'
    }
}

Write-Host "`nSetup finished." -ForegroundColor Green
Write-Host 'Next: double-click AI手写工坊.exe, or run .\start.ps1'
Write-Host 'Then open the app window and follow the two steps on screen.'
