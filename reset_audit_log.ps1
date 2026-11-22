# reset_audit_log.ps1
# Backs up existing SQLite audit log and creates a fresh database for demonstration,
# recreating both the compliance decisions ledger and the assistant_audit ledger.

Write-Host "Resetting PRISM Analyst Audit Logs for Fresh Demo..." -ForegroundColor Yellow

$dbPath = "$PSScriptRoot/data/decisions.db"
if (Test-Path $dbPath) {
    $timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $backupPath = "$PSScriptRoot/data/decisions_backup_$timestamp.db"
    Copy-Item $dbPath $backupPath -Force
    Write-Host "  Backed up existing audit log to: $backupPath" -ForegroundColor Cyan
    Remove-Item $dbPath -Force
}

# Re-initialize clean SQLite schema recreating both tables (decisions and assistant_audit)
$pythonExe = if (Test-Path "$PSScriptRoot/.venv/Scripts/python.exe") { "$PSScriptRoot/.venv/Scripts/python.exe" } else { "python" }
$cleanRoot = $PSScriptRoot.Replace('\', '/')
$hashes = & $pythonExe -c "from backend.app.services.decision_service import DecisionService; s = DecisionService('$cleanRoot/data/decisions.db'); print(f'{s.get_head_hash()}|{s.get_assistant_head_hash()}')"
$parts = $hashes.Split('|')
$headHash = $parts[0]
$assistantHeadHash = if ($parts.Length -gt 1) { $parts[1] } else { "0000000000000000000000000000000000000000000000000000000000000000" }

Write-Host "  Created fresh, empty audit log database with dual ledgers (decisions, assistant_audit) at: $dbPath" -ForegroundColor Green
Write-Host "  Decisions Ledger Genesis Head Hash:       $headHash" -ForegroundColor Cyan
Write-Host "  Assistant Audit Ledger Genesis Head Hash: $assistantHeadHash" -ForegroundColor Cyan
Write-Host "Audit log reset complete. Demo will start with clean case management and assistant audit trails." -ForegroundColor Green
