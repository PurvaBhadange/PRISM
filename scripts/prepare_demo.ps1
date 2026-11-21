# scripts/prepare_demo.ps1
# PRISM Clean Demonstration Preparation Automation Script
# Performs stop_demo -> reset_audit_log -> provision demo users -> start_demo -> verify 0 rows -> print /api/summary metrics

param(
    [switch]$ResetPasswords
)

$ErrorActionPreference = "Stop"

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "  PRISM Financial Crime Platform - Demo Preparation Script" -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

$root = Resolve-Path "$PSScriptRoot/.."
$rootClean = $root.ToString().Replace('\', '/')
$pythonExe = if (Test-Path "$root/.venv/Scripts/python.exe") { "$root/.venv/Scripts/python.exe" } else { "python" }

# 1. Stop any running demo instances and verify ports are clean
Write-Host "`n[1/6] Stopping any running PRISM services..." -ForegroundColor Yellow
if (Test-Path "$root/stop_demo.ps1") {
    & "$root/stop_demo.ps1" -Quiet
}

# Verify ports 8000 and 5173 are free before proceeding; name owning process if not
$portsToCheck = @(8000, 5173)
foreach ($p in $portsToCheck) {
    $activeConns = Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue
    if ($activeConns) {
        $ownerPid = $activeConns[0].OwningProcess
        $pname = try { (Get-Process -Id $ownerPid -ErrorAction Stop).ProcessName } catch { "unknown" }
        throw "Pre-start check failed: Port $p is already in use by process '$pname' (PID $ownerPid). Stop it first or run stop_demo.ps1."
    }
}
Write-Host "  Verified ports 8000 and 5173 are completely free." -ForegroundColor Green

# 2. Reset analyst audit log to 0 rows
Write-Host "`n[2/6] Resetting analyst decision audit log..." -ForegroundColor Yellow
& "$root/reset_audit_log.ps1"

# 3. Provision demo users idempotently (do not overwrite unless -ResetPasswords is passed)
Write-Host "`n[3/6] Provisioning demo credentials (admin_demo, analyst_demo, viewer_demo)..." -ForegroundColor Yellow
$demoUsers = @(
    @{ Username = "admin_demo"; Role = "admin" },
    @{ Username = "analyst_demo"; Role = "analyst" },
    @{ Username = "viewer_demo"; Role = "viewer" }
)

foreach ($u in $demoUsers) {
    $uname = $u.Username
    $urole = $u.Role
    $userExists = & $pythonExe -c "import sqlite3; conn = sqlite3.connect('$rootClean/data/auth.db'); c = conn.cursor(); c.execute('SELECT 1 FROM users WHERE username = ?', ('$uname',)); print(1 if c.fetchone() else 0)"
    if ($ResetPasswords -or ($userExists.Trim() -ne "1")) {
        $pOut = & $pythonExe "$root/scripts/create_user.py" $uname --role $urole --random --upsert
        Write-Host $pOut
    } else {
        Write-Host "  User '$uname' already provisioned ($urole role, credentials preserved)." -ForegroundColor Green
    }
}

# 4. Start demo workstation
Write-Host "`n[4/6] Starting PRISM demo workstation services..." -ForegroundColor Yellow
& "$root/start_demo.ps1"

# 5. Verify audit log row count is strictly 0
Write-Host "`n[5/6] Verifying fresh audit log row count..." -ForegroundColor Yellow
$rowCountOutput = & $pythonExe -c "import sqlite3; conn = sqlite3.connect('$rootClean/data/decisions.db'); c = conn.cursor(); c.execute('SELECT COUNT(*) FROM decisions'); print(c.fetchone()[0])"
$rowCount = [int]($rowCountOutput.Trim())
if ($rowCount -ne 0) {
    Write-Error "Audit log verification failed: expected 0 rows, found $rowCount rows."
    exit 1
}
Write-Host "  Audit Log Status: Clean (0 decisions recorded)" -ForegroundColor Green

# 6. Read macro metrics from live /api/summary and verify frontend
Write-Host "`n[6/6] Querying live /api/summary surveillance metrics and verifying UI..." -ForegroundColor Yellow
try {
    $feCheck = Invoke-WebRequest -Uri "http://localhost:5173" -UseBasicParsing -TimeoutSec 5 -ErrorAction Stop
    if ($feCheck.StatusCode -ne 200) {
        throw "Frontend on http://localhost:5173 returned status $($feCheck.StatusCode) instead of 200."
    }

    $summaryJson = & $pythonExe -c @"
import json, urllib.request, os
from backend.app.services.auth_service import AuthService
auth = AuthService()
with auth._get_connection() as conn:
    c = conn.cursor()
    c.execute('SELECT id FROM users WHERE username = ?', ('viewer_demo',))
    row = c.fetchone()
    uid = row['id'] if row else 1
raw_tok, _ = auth.create_session(uid)
try:
    req = urllib.request.Request('http://127.0.0.1:8000/api/summary')
    req.add_header('Cookie', f'prism_session={raw_tok}')
    with urllib.request.urlopen(req) as resp:
        print(resp.read().decode())
finally:
    with auth._get_connection() as conn:
        c = conn.cursor()
        c.execute('DELETE FROM sessions WHERE user_id = ?', (uid,))
        conn.commit()
"@
    $summary = $summaryJson | ConvertFrom-Json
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
