#Requires -Version 5.1
<#
.SYNOPSIS
    نصب offline وابستگی‌های DriveLinkUploader از پوشه vendor/

.DESCRIPTION
    بدون نیاز به اینترنت — فقط از wheel های موجود در vendor/ نصب می‌کند.

.EXAMPLE
    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    .\scripts\install_offline.ps1
#>
param(
    [switch]$NoVenvCheck
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$VendorDir = Join-Path $Root "vendor"
$Requirements = Join-Path $Root "requirements.txt"

if (-not (Test-Path $VendorDir)) {
    Write-Error "پوشه vendor/ یافت نشد. ابتدا download_vendor.ps1 را روی سیستم با VPN اجرا کنید."
}

$wheelCount = (Get-ChildItem -Path $VendorDir -Filter "*.whl" -ErrorAction SilentlyContinue).Count
if ($wheelCount -eq 0) {
    Write-Error "هیچ wheel در vendor/ نیست. ابتدا download_vendor.ps1 را اجرا و vendor/ را commit کنید."
}

if (-not $NoVenvCheck -and -not $env:VIRTUAL_ENV) {
    Write-Warning "venv فعال نیست. توصیه: python -m venv .venv && .\.venv\Scripts\Activate.ps1"
}

Write-Host "==> نصب offline از vendor/ ($wheelCount wheel)"
pip install `
    --no-index `
    --find-links=$VendorDir `
    -r $Requirements

Write-Host ""
Write-Host "نصب کامل شد."
Write-Host "مراحل بعدی:"
Write-Host "  1. credentials/client_secret.json را قرار دهید"
Write-Host "  2. python -m src.main auth"
Write-Host "  3. python -m src.main upload `"URL`""
