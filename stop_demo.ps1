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
        cmd.exe /c "taskkill /PID $pid_val /T /F 2>nul" | Out-Null
        Stop-Process -Id $pid_val -Force -ErrorAction SilentlyContinue
    }
    Remove-Item $backendPidFile -Force -ErrorAction SilentlyContinue
}

$frontendPidFile = "$PSScriptRoot/.prism_frontend.pid"
if (Test-Path $frontendPidFile) {
    $pid_val = Get-Content $frontendPidFile -ErrorAction SilentlyContinue
    if ($pid_val) {
        cmd.exe /c "taskkill /PID $pid_val /T /F 2>nul" | Out-Null
        Stop-Process -Id $pid_val -Force -ErrorAction SilentlyContinue
    }
    Remove-Item $frontendPidFile -Force -ErrorAction SilentlyContinue
}

# Terminate any stray process trees bound to ports 8000 and 5173
$ports = @(8000, 5173)
foreach ($p in $ports) {
    try {
        $conns = Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue
        foreach ($c in $conns) {
            $ownerPid = $c.OwningProcess
            if ($ownerPid -and $ownerPid -ne 0 -and $ownerPid -ne $PID) {
                cmd.exe /c "taskkill /PID $ownerPid /T /F 2>nul" | Out-Null
                Stop-Process -Id $ownerPid -Force -ErrorAction SilentlyContinue
            }
        }
    } catch {}
    try {
        $netstatLines = cmd.exe /c "netstat -ano | findstr :$p"
        foreach ($line in ($netstatLines -split "`r?`n")) {
            if ($line -match 'LISTENING\s+(\d+)') {
                $ownerPid = [int]$matches[1]
                if ($ownerPid -gt 0 -and $ownerPid -ne $PID) {
                    cmd.exe /c "taskkill /PID $ownerPid /T /F 2>nul" | Out-Null
                    Stop-Process -Id $ownerPid -Force -ErrorAction SilentlyContinue
                }
            }
        }
    } catch {}
}

# Wait and verify ports are strictly free; fail loudly if not released
foreach ($p in $ports) {
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    $stillBound = $true
    while ($sw.Elapsed.TotalSeconds -lt 8) {
        $activeConns = Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue
        if (-not $activeConns) {
            $stillBound = $false
            break
        }
        Start-Sleep -Milliseconds 300
    }
    if ($stillBound) {
        $culprits = Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue
        $pids = ($culprits | ForEach-Object {
            $owner = $_.OwningProcess
            $name = try { (Get-Process -Id $owner -ErrorAction Stop).ProcessName } catch { "unknown" }
            "PID $owner ($name)"
        }) -join ", "
        throw "CRITICAL: Port $p failed to free and is still in use by: $pids. Stop this process manually."
    }
}

if (-not $Quiet) {
    Write-Host "All PRISM backend (8000) and frontend (5173) ports are confirmed free." -ForegroundColor Green
}
