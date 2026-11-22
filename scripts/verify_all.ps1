# scripts/verify_all.ps1
# PRISM End-to-End One-Command Demonstration & Release Verification Script
# Executes in strict order:
# 1. Reset analyst audit log (Timeout: 60s)
# 2. Verify audit log row count is 0 (Timeout: 30s)
# 3. Run full pytest test suite (60+ tests, Timeout: 600s)
# 4. Verify audit log row count remains 0 (Isolation check, Timeout: 30s)
# 5. Frontend lint (npm run lint, Timeout: 300s)
# 6. Frontend build (npm run build, Timeout: 300s)
# 7. End-to-end platform smoke test (Health wait: 60s, Test timeout: 180s)
# 8. Browser End-to-End Gate Test (Chrome DevTools Protocol, Timeout: 180s)
# 9. SHA-256 check of 7 preserved baseline artifacts (Timeout: 60s)
# Fully non-interactive, real-time file flushing, detached processes, strict timeouts.

param(
    [string]$OutputFile = "$PSScriptRoot/../docs/verification_output.txt"
)

$ErrorActionPreference = "Stop"
$OutputEncoding = [Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$root = Resolve-Path "$PSScriptRoot/.."
$OutputFile = [System.IO.Path]::GetFullPath($OutputFile)
$outputDir = [System.IO.Path]::GetDirectoryName($OutputFile)
if (-not (Test-Path $outputDir)) {
    New-Item -ItemType Directory -Path $outputDir -Force | Out-Null
}

$pythonExe = if (Test-Path "$root/.venv/Scripts/python.exe") { "$root/.venv/Scripts/python.exe" } else { "python" }
$rootClean = $root.ToString().Replace('\', '/')

$writer = [System.IO.StreamWriter]::new($OutputFile, $false, [System.Text.Encoding]::UTF8)
$writer.AutoFlush = $true

function Log-Output {
    param([string]$text)
    $ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss.fff K"
    $line = "[$ts] $text"
    Write-Host $line
    $writer.WriteLine($line)
    $writer.Flush()
}

function Invoke-ProcessWithTimeout {
    param(
        [string]$FilePath,
        [string]$ArgumentList,
        [string]$WorkingDirectory = $root,
        [int]$TimeoutSeconds = 300,
        [string]$StepDescription = "Command"
    )

    $pinfo = New-Object System.Diagnostics.ProcessStartInfo
    $pinfo.FileName = $FilePath
    $pinfo.Arguments = $ArgumentList
    $pinfo.WorkingDirectory = $WorkingDirectory
    $pinfo.UseShellExecute = $false
    $pinfo.RedirectStandardOutput = $true
    $pinfo.RedirectStandardError = $true
    $pinfo.CreateNoWindow = $true

    $proc = [System.Diagnostics.Process]::Start($pinfo)
    $outTask = $proc.StandardOutput.ReadToEndAsync()
    $errTask = $proc.StandardError.ReadToEndAsync()

    $exited = $proc.WaitForExit($TimeoutSeconds * 1000)
    if (-not $exited) {
        try { $proc.Kill() } catch {}
        throw "STEP TIMED OUT: '$StepDescription' exceeded maximum allowed duration of ${TimeoutSeconds}s."
    }
    $proc.WaitForExit()
    [System.Threading.Tasks.Task]::WaitAll(@($outTask, $errTask))

    $stdoutText = $outTask.Result
    $stderrText = $errTask.Result

    if ($stdoutText) {
        $lines = $stdoutText -split "`r?`n"
        foreach ($line in $lines) { if ($line) { Log-Output $line } }
    }
    if ($stderrText) {
        $lines = $stderrText -split "`r?`n"
        foreach ($line in $lines) { if ($line) { Log-Output $line } }
    }

    if ($proc.ExitCode -ne 0) {
        throw "STEP FAILED: '$StepDescription' exited with non-zero exit code $($proc.ExitCode)."
    }
}

function Run-Step {
    param(
        [string]$StepName,
        [int]$TimeoutSeconds,
        [scriptblock]$Action
    )
    $startTime = Get-Date -Format "yyyy-MM-dd HH:mm:ss.fff K"
    Log-Output "========================================================================"
    Log-Output "START STEP: $StepName at $startTime (Timeout: ${TimeoutSeconds}s)"
    Log-Output "========================================================================"

    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    try {
        & $Action
        $sw.Stop()
        $endTime = Get-Date -Format "yyyy-MM-dd HH:mm:ss.fff K"
        Log-Output ">>> RESULT: SUCCESS ($StepName) in $([math]::Round($sw.Elapsed.TotalSeconds, 2))s | Finished at $endTime"
    } catch {
        $sw.Stop()
        $endTime = Get-Date -Format "yyyy-MM-dd HH:mm:ss.fff K"
        Log-Output ">>> RESULT: FAILED ($StepName) in $([math]::Round($sw.Elapsed.TotalSeconds, 2))s | Failed at $($endTime): $_"
        $writer.Flush()
        $writer.Close()
        $writer.Dispose()
        exit 1
    }
}

Log-Output "PRISM VERIFICATION RUNNER INITIALIZED (NON-INTERACTIVE)"
Log-Output "Project Root: $root"
Log-Output "Python Binary: $pythonExe"

$initialAuthHash = if (Test-Path "$root/data/auth.db") {
    (Get-FileHash "$root/data/auth.db" -Algorithm SHA256).Hash.ToLower()
} else { "" }
Log-Output "Initial data/auth.db SHA-256 Hash: $initialAuthHash"

# STEP 1: Reset audit log (Timeout: 60s)
Run-Step "1. Reset Analyst Audit Log" 60 {
    Invoke-ProcessWithTimeout `
        -FilePath "powershell.exe" `
        -ArgumentList "-ExecutionPolicy Bypass -NoProfile -File `"$root/reset_audit_log.ps1`"" `
        -WorkingDirectory $root `
        -TimeoutSeconds 60 `
        -StepDescription "reset_audit_log.ps1"
}

# STEP 2: Verify audit log row count is 0 (Timeout: 30s)
Run-Step "2. Verify Initial Audit Log Row Count is 0" 30 {
    $script = "import sqlite3; conn = sqlite3.connect('$rootClean/data/decisions.db'); c = conn.cursor(); c.execute('SELECT COUNT(*) FROM decisions'); print(c.fetchone()[0])"
    $pinfo = New-Object System.Diagnostics.ProcessStartInfo
    $pinfo.FileName = $pythonExe
    $pinfo.Arguments = "-c `"$script`""
    $pinfo.WorkingDirectory = $root
    $pinfo.UseShellExecute = $false
    $pinfo.RedirectStandardOutput = $true
    $pinfo.RedirectStandardError = $true
    $pinfo.CreateNoWindow = $true

    $proc = [System.Diagnostics.Process]::Start($pinfo)
    $outTask = $proc.StandardOutput.ReadToEndAsync()
    $errTask = $proc.StandardError.ReadToEndAsync()

    $exited = $proc.WaitForExit(30000)
    if (-not $exited) {
        try { $proc.Kill() } catch {}
        throw "Row count check timed out after 30s."
    }
    $proc.WaitForExit()
    [System.Threading.Tasks.Task]::WaitAll(@($outTask, $errTask))

    $cntStr = $outTask.Result.Trim()
    $cnt = [int]$cntStr
    Log-Output "data/decisions.db row count: $cnt"
    if ($cnt -ne 0) { throw "Expected 0 rows in fresh database, found $cnt" }
}

# STEP 3: Full pytest test suite (Timeout: 600s)
Run-Step "3. Run Full Pytest Test Suite (60+ tests)" 600 {
    Invoke-ProcessWithTimeout `
        -FilePath $pythonExe `
        -ArgumentList "-m pytest `"$root/tests`" --verbose" `
        -WorkingDirectory $root `
        -TimeoutSeconds 600 `
        -StepDescription "pytest full test suite"
}

# STEP 4: Verify audit log row count remains 0 after full pytest (Timeout: 30s)
Run-Step "4. Verify Audit Log Row Count Remains 0 After Full Pytest (Database Isolation)" 30 {
    $script = "import sqlite3; conn = sqlite3.connect('$rootClean/data/decisions.db'); c = conn.cursor(); c.execute('SELECT COUNT(*) FROM decisions'); print(c.fetchone()[0])"
    $pinfo = New-Object System.Diagnostics.ProcessStartInfo
    $pinfo.FileName = $pythonExe
    $pinfo.Arguments = "-c `"$script`""
    $pinfo.WorkingDirectory = $root
    $pinfo.UseShellExecute = $false
    $pinfo.RedirectStandardOutput = $true
    $pinfo.RedirectStandardError = $true
    $pinfo.CreateNoWindow = $true

    $proc = [System.Diagnostics.Process]::Start($pinfo)
    $outTask = $proc.StandardOutput.ReadToEndAsync()
    $errTask = $proc.StandardError.ReadToEndAsync()

    $exited = $proc.WaitForExit(30000)
    if (-not $exited) {
        try { $proc.Kill() } catch {}
        throw "Row count check timed out after 30s."
    }
    $proc.WaitForExit()
    [System.Threading.Tasks.Task]::WaitAll(@($outTask, $errTask))

    $cntStr = $outTask.Result.Trim()
    $cnt = [int]$cntStr
    Log-Output "data/decisions.db row count after full test suite: $cnt"
    if ($cnt -ne 0) { throw "Test isolation violation: decisions.db changed to $cnt rows during pytest!" }

    $authHashAfterPytest = (Get-FileHash "$root/data/auth.db" -Algorithm SHA256).Hash.ToLower()
    if ($authHashAfterPytest -ne $initialAuthHash) {
        throw "Test isolation violation: real data/auth.db changed during pytest! Before: $initialAuthHash, After: $authHashAfterPytest"
    }
    Log-Output "data/auth.db hash verified unchanged after full test suite: $authHashAfterPytest"
}

# STEP 5: Lint Frontend (Timeout: 300s)
Run-Step "5. Frontend Lint (npm run lint)" 300 {
    Invoke-ProcessWithTimeout `
        -FilePath "cmd.exe" `
        -ArgumentList "/c npm run lint" `
        -WorkingDirectory "$root/frontend" `
        -TimeoutSeconds 300 `
        -StepDescription "npm run lint"
}

# STEP 6: Build Frontend (Timeout: 300s)
Run-Step "6. Frontend Production Build (npm run build)" 300 {
    Invoke-ProcessWithTimeout `
        -FilePath "cmd.exe" `
        -ArgumentList "/c npm run build" `
        -WorkingDirectory "$root/frontend" `
        -TimeoutSeconds 300 `
        -StepDescription "npm run build"
}

# STEP 7: Smoke Test (Isolated detached backend on port 8019, Timeout: 300s)
Run-Step "7. End-to-End Platform Smoke Test (smoke_demo.py on isolated port 8019)" 300 {
    $backendPort = 8019
    $backendProcess = $null

    # Create isolated temporary directory for smoke test databases
    $smokeTempDir = Join-Path ([System.IO.Path]::GetTempPath()) ("prism_smoke_" + [System.Guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Path $smokeTempDir -Force | Out-Null
    $smokeAuthDb = Join-Path $smokeTempDir "smoke_auth.db"
    $smokeDecDb = Join-Path $smokeTempDir "smoke_decisions.db"

    # Pre-copy real auth.db so demo users exist, without modifying real auth.db
    if (Test-Path "$root/data/auth.db") {
        Copy-Item -Path "$root/data/auth.db" -Destination $smokeAuthDb -Force
    }

    $prevAuthEnv = $env:PRISM_AUTH_DB_PATH
    $prevDbEnv = $env:PRISM_DB_PATH
    $prevApiUrl = $env:PRISM_API_URL

    $env:PRISM_AUTH_DB_PATH = $smokeAuthDb
    $env:PRISM_DB_PATH = $smokeDecDb
    $env:PRISM_API_URL = "http://127.0.0.1:$backendPort"

    try {
        Log-Output "Launching isolated background backend instance on port $backendPort..."
        $backendProcess = Start-Process -FilePath $pythonExe `
            -ArgumentList "-m uvicorn backend.app.main:app --port $backendPort --host 127.0.0.1" `
            -WorkingDirectory $root `
            -RedirectStandardOutput "$root/smoke_backend.log" `
            -RedirectStandardError "$root/smoke_backend_err.log" `
            -PassThru -WindowStyle Hidden

        # Wait up to 120 seconds for health
        $swHealth = [System.Diagnostics.Stopwatch]::StartNew()
        $healthy = $false
        while ($swHealth.Elapsed.TotalSeconds -lt 120) {
            try {
                $res = Invoke-RestMethod -Uri "http://127.0.0.1:$backendPort/health" -TimeoutSec 1 -ErrorAction Stop
                if ($res.status -in @("ok", "healthy")) {
                    $healthy = $true
                    Log-Output "Isolated backend started and healthy on port $backendPort in $([math]::Round($swHealth.Elapsed.TotalSeconds, 2))s."
                    break
                }
            } catch {
                Start-Sleep -Milliseconds 800
            }
        }
        if (-not $healthy) {
            Log-Output "CRITICAL: Backend failed to become healthy on port $backendPort within 120s!"
            if (Test-Path "$root/smoke_backend.log") {
                Log-Output "--- Last 40 lines of smoke_backend.log ---"
                Get-Content "$root/smoke_backend.log" -Tail 40 | ForEach-Object { Log-Output $_ }
            }
            if (Test-Path "$root/smoke_backend_err.log") {
                Log-Output "--- Last 40 lines of smoke_backend_err.log ---"
                Get-Content "$root/smoke_backend_err.log" -Tail 40 | ForEach-Object { Log-Output $_ }
            }
            throw "Backend failed to become healthy within 120 seconds on port $backendPort."
        }

        # Run smoke_demo.py targeting port 8019
        Invoke-ProcessWithTimeout `
            -FilePath $pythonExe `
            -ArgumentList "`"$root/scripts/smoke_demo.py`"" `
            -WorkingDirectory $root `
            -TimeoutSeconds 180 `
            -StepDescription "smoke_demo.py"

    } finally {
        if ($backendProcess) {
            Log-Output "Terminating isolated background backend process tree (PID $($backendProcess.Id))..."
            try {
                $tk = Start-Process -FilePath "taskkill.exe" -ArgumentList "/PID $($backendProcess.Id) /T /F" -WindowStyle Hidden -PassThru
                if (-not $tk.WaitForExit(5000)) {
                    try { $tk.Kill() } catch {}
                }
            } catch {}
            try { Stop-Process -Id $backendProcess.Id -Force -ErrorAction SilentlyContinue } catch {}
        }
        # Restore environment variables
        $env:PRISM_AUTH_DB_PATH = $prevAuthEnv
        $env:PRISM_DB_PATH = $prevDbEnv
        $env:PRISM_API_URL = $prevApiUrl

        # Clean up temporary smoke directory
        try {
            Remove-Item -Path $smokeTempDir -Recurse -Force -ErrorAction SilentlyContinue
        } catch {}
    }

    # Verify real data/auth.db and data/decisions.db are untouched
    $authHash = (Get-FileHash "$root/data/auth.db" -Algorithm SHA256).Hash.ToLower()
    if ($authHash -ne $initialAuthHash) {
        throw "Real data/auth.db was modified during smoke test! Before: $initialAuthHash, After: $authHash"
    }
    Log-Output "Verified: real data/auth.db SHA-256 hash strictly preserved ($authHash)."
}

# STEP 8: Browser End-to-End Gate Test (Chrome DevTools Protocol, Timeout: 180s)
Run-Step "8. Browser End-to-End Gate Test (test_browser_e2e.py)" 180 {
    Invoke-ProcessWithTimeout `
        -FilePath $pythonExe `
        -ArgumentList "`"$root/scripts/test_browser_e2e.py`"" `
        -WorkingDirectory $root `
        -TimeoutSeconds 180 `
        -StepDescription "test_browser_e2e.py"

    # Verify real data/auth.db and data/decisions.db are untouched
    $authHash = (Get-FileHash "$root/data/auth.db" -Algorithm SHA256).Hash.ToLower()
    if ($authHash -ne $initialAuthHash) {
        throw "Real data/auth.db was modified during browser E2E test! Before: $initialAuthHash, After: $authHash"
    }
    Log-Output "Verified: real data/auth.db SHA-256 hash strictly preserved after browser E2E test ($authHash)."
}

# STEP 9: Verify 7 artifact SHA-256 hashes (Timeout: 60s)
Run-Step "9. Verify SHA-256 Hashes of 7 Preserved Baseline Artifacts" 60 {
    Invoke-ProcessWithTimeout `
        -FilePath $pythonExe `
        -ArgumentList "`"$root/scripts/check_artifacts.py`" `"$root`"" `
        -WorkingDirectory $root `
        -TimeoutSeconds 60 `
        -StepDescription "check_artifacts.py"
}

Log-Output "========================================================================"
Log-Output "ALL 9 VERIFICATION GATES PASSED PERFECTLY - ZERO ERRORS"
Log-Output "Full log saved to: $OutputFile"
Log-Output "========================================================================"

$writer.Flush()
$writer.Close()
$writer.Dispose()
exit 0
