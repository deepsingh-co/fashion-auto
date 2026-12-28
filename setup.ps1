# RePlace — 1-Command Windows Installer & Local Studio Launcher
# Repo: https://github.com/deepsingh-co/fashion-auto
# Usage: .\setup.ps1

$ErrorActionPreference = "Stop"
Write-Host ""
Write-Host "============================================================" -ForegroundColor Red
Write-Host "  RePlace — Local AI Video Studio & Skills Hub (v2.0)" -ForegroundColor White
Write-Host "  Everything can be replaced, but not RePlace." -ForegroundColor Yellow
Write-Host "============================================================" -ForegroundColor Red
Write-Host ""

# 1. Check Python 3.11+
$pythonCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pythonCmd) {
    Write-Host "[!] Python not found. Attempting install via winget..." -ForegroundColor Yellow
    winget install -e --id Python.Python.3.11 --accept-package-agreements --accept-source-agreements
    Write-Host "[OK] Python installed. Please restart PowerShell and re-run .\setup.ps1" -ForegroundColor Green
    exit 0
}
$pyVersion = & python --version
Write-Host "[OK] Found $pyVersion" -ForegroundColor Green

# 2. Check FFmpeg
$ffmpegCmd = Get-Command ffmpeg -ErrorAction SilentlyContinue
if (-not $ffmpegCmd) {
    Write-Host "[!] FFmpeg not found. Attempting install via winget..." -ForegroundColor Yellow
    try {
        winget install -e --id Gyan.FFmpeg --accept-package-agreements --accept-source-agreements
        Write-Host "[OK] FFmpeg installed." -ForegroundColor Green
    } catch {
        Write-Host "[WARN] Could not auto-install FFmpeg. Install manually from https://ffmpeg.org/download.html" -ForegroundColor Yellow
    }
} else {
    Write-Host "[OK] Found FFmpeg" -ForegroundColor Green
}

# 3. Create or reuse virtual environment
if (-not (Test-Path ".venv")) {
    Write-Host "[*] Creating local Python virtual environment (.venv)..." -ForegroundColor Cyan
    python -m venv .venv
}
$venvPython = ".\.venv\Scripts\python.exe"
$venvPip = ".\.venv\Scripts\pip.exe"

# 4. Install dependencies (official `mpt` package — NOT third-party MoneyPrinterTurbo)
Write-Host "[*] Installing RePlace & official mpt dependencies..." -ForegroundColor Cyan
& $venvPip install --upgrade pip --quiet
if (Test-Path "requirements.txt") {
    & $venvPip install -r requirements.txt
} else {
    & $venvPip install fastapi uvicorn httpx python-dotenv pydantic edge-tts mpt
}

# 5. Ensure local directories & .env exist
New-Item -ItemType Directory -Path "skills","videos","bgm\royalty-free","data" -Force | Out-Null
if (-not (Test-Path ".env") -and (Test-Path ".env.example")) {
    Copy-Item ".env.example" ".env"
    Write-Host "[OK] Created local .env from .env.example" -ForegroundColor Green
}

# 6. Launch RePlace Local Server & Open Browser
$url = "http://localhost:3000"
Write-Host ""
Write-Host "[*] Starting RePlace Local Studio at $url ..." -ForegroundColor Green
Start-Job -ScriptBlock {
    param($targetUrl)
    Start-Sleep -Seconds 2
    Start-Process $targetUrl
} -ArgumentList $url | Out-Null

& $venvPython -m uvicorn apps.api.main:app --host 127.0.0.1 --port 3000 --reload
