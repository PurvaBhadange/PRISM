# scripts/prepare_demo.ps1
# PRISM Clean Demonstration Preparation Automation Script
# Performs stop_demo -> reset_audit_log -> start_demo -> verify 0 rows -> print /api/summary metrics

$ErrorActionPreference = "Stop"

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "  PRISM Financial Crime Platform - Demo Preparation Script" -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

$root = Resolve-Path "$PSScriptRoot/.."
$rootClean = $root.ToString().Replace('\', '/')
$pythonExe = if (Test-Path "$root/.venv/Scripts/python.exe") { "$root/.venv/Scripts/python.exe" } else { "python" }

# 1. Stop any running demo instances
Write-Host "`n[1/5] Stopping any running PRISM services..." -ForegroundColor Yellow
if (Test-Path "$root/stop_demo.ps1") {
    & "$root/stop_demo.ps1" -Quiet
}

# 2. Reset analyst audit log to 0 rows
Write-Host "`n[2/5] Resetting analyst decision audit log..." -ForegroundColor Yellow
& "$root/reset_audit_log.ps1"

# 3. Start demo workstation
Write-Host "`n[3/5] Starting PRISM demo workstation services..." -ForegroundColor Yellow
& "$root/start_demo.ps1"

# 4. Verify audit log row count is strictly 0
Write-Host "`n[4/5] Verifying fresh audit log row count..." -ForegroundColor Yellow
$rowCountOutput = & $pythonExe -c "import sqlite3; conn = sqlite3.connect('$rootClean/data/decisions.db'); c = conn.cursor(); c.execute('SELECT COUNT(*) FROM decisions'); print(c.fetchone()[0])"
$rowCount = [int]($rowCountOutput.Trim())
if ($rowCount -ne 0) {
    Write-Error "Audit log verification failed: expected 0 rows, found $rowCount rows."
    exit 1
}
Write-Host "  Audit Log Status: Clean (0 decisions recorded)" -ForegroundColor Green

# 5. Read macro metrics from live /api/summary and verify frontend
Write-Host "`n[5/5] Querying live /api/summary surveillance metrics and verifying UI..." -ForegroundColor Yellow
try {
    $feCheck = Invoke-WebRequest -Uri "http://localhost:5173" -UseBasicParsing -TimeoutSec 5 -ErrorAction Stop
    if ($feCheck.StatusCode -ne 200) {
        throw "Frontend on http://localhost:5173 returned status $($feCheck.StatusCode) instead of 200."
    }

    $summary = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/summary" -TimeoutSec 10 -ErrorAction Stop
    $totalAlerts = $summary.total_alerts
    $tier1Alerts = $summary.tier_summary.tier1
    $totalIncidents = $summary.total_incidents
    $model = $summary.selected_model
    $threshold = $summary.optimal_f2_threshold

    Write-Host "`n==========================================================" -ForegroundColor Green
    Write-Host "  PRISM DEMO READY FOR LIVE INVESTIGATION" -ForegroundColor Green
    Write-Host "==========================================================" -ForegroundColor Green
    Write-Host "  Operational Model:      $model" -ForegroundColor White
    Write-Host "  Optimal F2 Threshold:   $threshold" -ForegroundColor White
    Write-Host "  Total Alerts Emitted:   $("{0:N0}" -f $totalAlerts)" -ForegroundColor White
    Write-Host "  Tier 1 Priority Alerts: $("{0:N0}" -f $tier1Alerts)" -ForegroundColor White
    Write-Host "  Clustered Incidents:    $("{0:N0}" -f $totalIncidents)" -ForegroundColor White
    Write-Host "  Audit Log Decisions:    $rowCount" -ForegroundColor White
    Write-Host "  Web Investigation UI:   http://localhost:5173" -ForegroundColor Cyan
    Write-Host "  REST Intelligence API:  http://127.0.0.1:8000" -ForegroundColor Cyan
    Write-Host "==========================================================" -ForegroundColor Green
} catch {
    Write-Error "Failed to fetch /api/summary from running backend: $_"
    exit 1
}
