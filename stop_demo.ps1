# stop_demo.ps1
# PRISM Clean Shutdown Automation Script

param(
    [switch]$Quiet
)

if (-not $Quiet) {
    Write-Host "Stopping PRISM demonstration services..." -ForegroundColor Yellow
}

$backendPidFile = "$PSScriptRoot/.prism_backend.pid"
if (Test-Path $backendPidFile) {
    $pid_val = Get-Content $backendPidFile -ErrorAction SilentlyContinue
    if ($pid_val) {
        Stop-Process -Id $pid_val -Force -ErrorAction SilentlyContinue
    }
    Remove-Item $backendPidFile -Force -ErrorAction SilentlyContinue
}

$frontendPidFile = "$PSScriptRoot/.prism_frontend.pid"
if (Test-Path $frontendPidFile) {
    $pid_val = Get-Content $frontendPidFile -ErrorAction SilentlyContinue
    if ($pid_val) {
        Stop-Process -Id $pid_val -Force -ErrorAction SilentlyContinue
    }
    Remove-Item $frontendPidFile -Force -ErrorAction SilentlyContinue
}

# Terminate any stray processes bound to ports 8000 and 5173
$ports = @(8000, 5173)
foreach ($p in $ports) {
    try {
        $conns = Get-NetTCPConnection -LocalPort $p -ErrorAction SilentlyContinue
        foreach ($c in $conns) {
            if ($c.OwningProcess -and $c.OwningProcess -ne 0) {
                Stop-Process -Id $c.OwningProcess -Force -ErrorAction SilentlyContinue
            }
        }
    } catch {}
    try {
        $netstatLines = cmd.exe /c "netstat -ano | findstr :$p"
        foreach ($line in ($netstatLines -split "`r?`n")) {
            if ($line -match 'LISTENING\s+(\d+)') {
                $ownerPid = [int]$matches[1]
                if ($ownerPid -gt 0) {
                    Stop-Process -Id $ownerPid -Force -ErrorAction SilentlyContinue
                }
            }
        }
    } catch {}
}

# Wait for sockets to be released by Windows kernel
foreach ($p in $ports) {
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    while ($sw.Elapsed.TotalSeconds -lt 4) {
        $conns = Get-NetTCPConnection -LocalPort $p -ErrorAction SilentlyContinue
        if (-not $conns) { break }
        Start-Sleep -Milliseconds 250
    }
}

if (-not $Quiet) {
    Write-Host "All PRISM backend and frontend processes have been cleanly stopped." -ForegroundColor Green
}
