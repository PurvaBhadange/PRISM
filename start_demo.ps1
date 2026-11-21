# start_demo.ps1
# PRISM Demonstration Workstation Startup Automation Script

$ErrorActionPreference = "Stop"

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "  PRISM Financial Crime Intelligence Platform Demo Starter" -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

# Resolve Python binary (prefer project .venv if present)
$pythonExe = if (Test-Path "$PSScriptRoot/.venv/Scripts/python.exe") { "$PSScriptRoot/.venv/Scripts/python.exe" } else { "python" }

# 1. Check Python and Node
if (-not (Get-Command $pythonExe -ErrorAction SilentlyContinue) -and -not (Test-Path $pythonExe)) {
    Write-Error "Python is not installed or not in system PATH."
    exit 1
}
if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
    Write-Error "Node.js is not installed or not in system PATH."
    exit 1
}

# 2. Check Prerequisites
Write-Host "`n[1/4] Checking demonstration prerequisites..." -ForegroundColor Yellow
& $pythonExe scripts/check_demo_prereqs.py
if ($LASTEXITCODE -ne 0) {
    Write-Error "Prerequisites check failed. Please resolve missing files."
    exit 1
}

# 3. Clean any existing processes
Write-Host "`n[2/4] Ensuring clean port status..." -ForegroundColor Yellow
& "$PSScriptRoot/stop_demo.ps1" -Quiet

# 4. Start Backend
Write-Host "`n[3/4] Starting PRISM FastAPI backend on port 8000..." -ForegroundColor Yellow
$backendProcess = Start-Process -FilePath $pythonExe -ArgumentList "-m uvicorn backend.app.main:app --port 8000" -WorkingDirectory $PSScriptRoot -RedirectStandardOutput "$PSScriptRoot/backend.log" -RedirectStandardError "$PSScriptRoot/backend_err.log" -PassThru -WindowStyle Hidden
$backendProcess.Id | Out-File -FilePath "$PSScriptRoot/.prism_backend.pid" -Encoding ascii

# Poll /health with 60s timeout
$ready = $false
$sw = [System.Diagnostics.Stopwatch]::StartNew()
while ($sw.Elapsed.TotalSeconds -lt 60) {
    try {
        $res = Invoke-RestMethod -Uri "http://127.0.0.1:8000/health" -TimeoutSec 1 -ErrorAction Stop
        if ($res.status -in @("ok", "healthy")) {
            $ready = $true
            break
        }
    } catch {
        Start-Sleep -Milliseconds 800
    }
}

if (-not $ready) {
    Write-Host "Backend failed to become healthy within 60 seconds." -ForegroundColor Red
    if (Test-Path "$PSScriptRoot/backend_err.log") {
        Write-Host "`n--- backend_err.log tail ---" -ForegroundColor Red
        Get-Content "$PSScriptRoot/backend_err.log" -Tail 20 -ErrorAction SilentlyContinue | ForEach-Object { Write-Host $_ }
    }
    if (Test-Path "$PSScriptRoot/backend.log") {
        Write-Host "`n--- backend.log tail ---" -ForegroundColor Red
        Get-Content "$PSScriptRoot/backend.log" -Tail 20 -ErrorAction SilentlyContinue | ForEach-Object { Write-Host $_ }
    }
    & "$PSScriptRoot/stop_demo.ps1" -Quiet
    exit 1
}
Write-Host "  Backend is healthy and ready on http://127.0.0.1:8000" -ForegroundColor Green

# 5. Start Frontend
Write-Host "`n[4/4] Starting PRISM React frontend on port 5173..." -ForegroundColor Yellow
$frontendProcess = Start-Process -FilePath "cmd.exe" -ArgumentList "/c npm.cmd run dev -- --port 5173" -WorkingDirectory "$PSScriptRoot/frontend" -RedirectStandardOutput "$PSScriptRoot/frontend.log" -RedirectStandardError "$PSScriptRoot/frontend_err.log" -PassThru -WindowStyle Hidden
$frontendProcess.Id | Out-File -FilePath "$PSScriptRoot/.prism_frontend.pid" -Encoding ascii

# Poll http://localhost:5173 with 60s timeout
$feReady = $false
$swFe = [System.Diagnostics.Stopwatch]::StartNew()
while ($swFe.Elapsed.TotalSeconds -lt 60) {
    try {
        $res = Invoke-WebRequest -Uri "http://localhost:5173" -UseBasicParsing -TimeoutSec 2 -ErrorAction Stop
        if ($res.StatusCode -eq 200) {
            $feReady = $true
            break
        }
    } catch {
        Start-Sleep -Milliseconds 800
    }
}

if (-not $feReady) {
    Write-Host "Frontend failed to become healthy within 60 seconds." -ForegroundColor Red
    if (Test-Path "$PSScriptRoot/frontend_err.log") {
        Write-Host "`n--- frontend_err.log tail ---" -ForegroundColor Red
        Get-Content "$PSScriptRoot/frontend_err.log" -Tail 20 -ErrorAction SilentlyContinue | ForEach-Object { Write-Host $_ }
    }
    if (Test-Path "$PSScriptRoot/frontend.log") {
        Write-Host "`n--- frontend.log tail ---" -ForegroundColor Red
        Get-Content "$PSScriptRoot/frontend.log" -Tail 20 -ErrorAction SilentlyContinue | ForEach-Object { Write-Host $_ }
    }
    & "$PSScriptRoot/stop_demo.ps1" -Quiet
    exit 1
}
Write-Host "  Frontend is healthy and ready on http://localhost:5173" -ForegroundColor Green

Write-Host "`n==========================================================" -ForegroundColor Green
Write-Host "  PRISM DEMO SYSTEM IS OPERATIONAL" -ForegroundColor Green
Write-Host "==========================================================" -ForegroundColor Green
Write-Host "  Surveillance Workstation UI:  http://localhost:5173" -ForegroundColor White
Write-Host "  Intelligence REST API:        http://127.0.0.1:8000" -ForegroundColor White
Write-Host "  Interactive OpenAPI Docs:     http://127.0.0.1:8000/docs" -ForegroundColor White
Write-Host "`n  To stop all services, run:    ./stop_demo.ps1" -ForegroundColor Yellow
Write-Host "==========================================================" -ForegroundColor Green
