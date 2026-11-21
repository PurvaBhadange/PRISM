# reset_audit_log.ps1
# Backs up existing SQLite audit log and creates a fresh database for demonstration

Write-Host "Resetting PRISM Analyst Audit Log for Fresh Demo..." -ForegroundColor Yellow

$dbPath = "$PSScriptRoot/data/decisions.db"
if (Test-Path $dbPath) {
    $timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $backupPath = "$PSScriptRoot/data/decisions_backup_$timestamp.db"
    Copy-Item $dbPath $backupPath -Force
    Write-Host "  Backed up existing audit log to: $backupPath" -ForegroundColor Cyan
    Remove-Item $dbPath -Force
}

# Re-initialize clean SQLite schema and print head hash
$pythonExe = if (Test-Path "$PSScriptRoot/.venv/Scripts/python.exe") { "$PSScriptRoot/.venv/Scripts/python.exe" } else { "python" }
$cleanRoot = $PSScriptRoot.Replace('\', '/')
$headHash = & $pythonExe -c "from backend.app.services.decision_service import DecisionService; s = DecisionService('$cleanRoot/data/decisions.db'); print(s.get_head_hash())"
Write-Host "  Created fresh, empty audit log database at: $dbPath" -ForegroundColor Green
Write-Host "  Audit Trail Genesis Head Hash: $headHash" -ForegroundColor Cyan
Write-Host "Audit log reset complete. Demo will start with a clean case management trail." -ForegroundColor Green
