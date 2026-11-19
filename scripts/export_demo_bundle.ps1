# scripts/export_demo_bundle.ps1
# Exports the minimal, required git-ignored datasets and operational model artifacts
# into a portable zip archive for offline demo deployment on other machines.
# Excludes legacy 30-feature champion and experimental GNN checkpoints.

param(
    [string]$OutputPath = "$PSScriptRoot/../prism_demo_bundle.zip"
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
$Root = (Resolve-Path "$PSScriptRoot/..").Path

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "  PRISM Demonstration Bundle Exporter" -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

# Exactly required git-ignored files for operational surveillance demo
$RequiredFiles = @(
    "data/processed/ibm_aml/transactions.parquet",
    "data/processed/pipeline_outputs_v2/prism_alerts.json",
    "data/processed/pipeline_outputs_v2/prism_incidents.json",
    "data/processed/pipeline_outputs_v2/pipeline_summary.json",
    "data/models/OPERATIONAL_MODEL.json",
    "data/models/prism_xgb_notype_seed0.pkl",
    "data/models/prism_xgb_notype_metrics.json",
    "data/models/graphsage_v2_best_model.pt",
    "data/models/graphsage_v2_metrics.json",
    "data/models/graphsage_v2_scaler.json"
)

Write-Host "`nInspecting required demo bundle files..." -ForegroundColor Yellow
$missing = @()
$totalBytes = 0

foreach ($rel in $RequiredFiles) {
    $fullPath = Join-Path $Root $rel
    if (Test-Path $fullPath) {
        $item = Get-Item $fullPath
        $totalBytes += $item.Length
        $sizeStr = if ($item.Length -gt 1MB) { "{0:N2} MB" -f ($item.Length / 1MB) } else { "{0:N1} KB" -f ($item.Length / 1KB) }
        Write-Host "  [OK] $rel ($sizeStr)" -ForegroundColor Green
    } else {
        Write-Host "  [MISSING] $rel" -ForegroundColor Red
        $missing += $rel
    }
}

if ($missing.Count -gt 0) {
    Write-Error "Cannot build demo bundle: $($missing.Count) required file(s) are missing."
    exit 1
}

$destZip = (Resolve-Path -Path (Split-Path -Parent $OutputPath) -ErrorAction SilentlyContinue)
$destZipPath = [System.IO.Path]::GetFullPath($OutputPath)

Write-Host "`nPackaging into: $destZipPath..." -ForegroundColor Yellow
if (Test-Path $destZipPath) {
    Remove-Item $destZipPath -Force
}

# Create temp staging folder with relative folder hierarchy
$tempStaging = Join-Path ([System.IO.Path]::GetTempPath()) ("prism_bundle_" + [System.Guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $tempStaging | Out-Null

try {
    foreach ($rel in $RequiredFiles) {
        $sourceFile = Join-Path $Root $rel
        $destFile = Join-Path $tempStaging $rel
        $destDir = Split-Path -Parent $destFile
        if (-not (Test-Path $destDir)) {
            New-Item -ItemType Directory -Path $destDir -Force | Out-Null
        }
        Copy-Item -Path $sourceFile -Destination $destFile -Force
    }

    # Compress archive using .NET ZipFile to avoid PowerShell console buffer Write-Progress errors
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [System.IO.Compression.ZipFile]::CreateFromDirectory($tempStaging, $destZipPath)
    $zipItem = Get-Item $destZipPath
    $zipSizeMb = $zipItem.Length / 1MB

    Write-Host "`n==========================================================" -ForegroundColor Green
    Write-Host "  DEMO BUNDLE SUCCESSFULLY CREATED" -ForegroundColor Green
    Write-Host "==========================================================" -ForegroundColor Green
    Write-Host "  Destination:  $destZipPath" -ForegroundColor White
    Write-Host ("  Compressed:   {0:N2} MB" -f $zipSizeMb) -ForegroundColor White
    Write-Host ("  Uncompressed: {0:N2} MB" -f ($totalBytes / 1MB)) -ForegroundColor White
    Write-Host "  Files:        $($RequiredFiles.Count) files" -ForegroundColor White
    Write-Host "==========================================================" -ForegroundColor Green
} finally {
    if (Test-Path $tempStaging) {
        Remove-Item -Recurse -Force $tempStaging -ErrorAction SilentlyContinue
    }
}
