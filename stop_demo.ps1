# stop_demo.ps1
# PRISM Clean Shutdown Automation Script

param(
    [switch]$Quiet
)

if (-not $Quiet) {
    Write-Host "Stopping PRISM demonstration services..." -ForegroundColor Yellow
}

function Kill-ProcessTree([int]$targetPid) {
    if ($targetPid -and $targetPid -ne 0 -and $targetPid -ne $PID) {
        $proc = Get-Process -Id $targetPid -ErrorAction SilentlyContinue
        if ($proc) {
            try {
                $p = Start-Process -FilePath "taskkill.exe" -ArgumentList "/PID", "$targetPid", "/T", "/F" -NoNewWindow -PassThru -ErrorAction SilentlyContinue
                if ($p) {
                    $p.WaitForExit(3000) | Out-Null
                }
            } catch {}
            try {
                Stop-Process -Id $targetPid -Force -ErrorAction SilentlyContinue
            } catch {}
        }
    }
}

$backendPidFile = "$PSScriptRoot/.prism_backend.pid"
if (Test-Path $backendPidFile) {
    $pid_val = Get-Content $backendPidFile -ErrorAction SilentlyContinue
    if ($pid_val) {
        Kill-ProcessTree ([int]$pid_val)
    }
    Remove-Item $backendPidFile -Force -ErrorAction SilentlyContinue
}

$frontendPidFile = "$PSScriptRoot/.prism_frontend.pid"
if (Test-Path $frontendPidFile) {
    $pid_val = Get-Content $frontendPidFile -ErrorAction SilentlyContinue
    if ($pid_val) {
        Kill-ProcessTree ([int]$pid_val)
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
            Kill-ProcessTree $ownerPid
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
