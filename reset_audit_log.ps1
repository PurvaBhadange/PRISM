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

# Re-initialize clean SQLite schema
python -c "from backend.app.services.decision_service import DecisionService; DecisionService('data/decisions.db')"
Write-Host "  Created fresh, empty audit log database at: $dbPath" -ForegroundColor Green
Write-Host "Audit log reset complete. Demo will start with a clean case management trail." -ForegroundColor Green
