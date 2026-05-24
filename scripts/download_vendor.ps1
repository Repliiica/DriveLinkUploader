#Requires -Version 5.1
<#
.SYNOPSIS
    دانلود wheel های offline برای DriveLinkUploader

.DESCRIPTION
    این اسکریپت را فقط روی سیستمی با اینترنت بین‌الملل اجرا کنید.
    wheel ها در پوشه vendor/ ذخیره می‌شوند تا بعداً در git commit شوند.

.EXAMPLE
    .\scripts\download_vendor.ps1
    .\scripts\download_vendor.ps1 -PythonVersion 3.12
#>
param(
    [string]$PythonVersion = "3.11",
    [string]$Platform = "win_amd64"
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$VendorDir = Join-Path $Root "vendor"
$Requirements = Join-Path $Root "requirements.txt"

if (-not (Test-Path $Requirements)) {
    Write-Error "requirements.txt یافت نشد: $Requirements"
}

New-Item -ItemType Directory -Force -Path $VendorDir | Out-Null

Write-Host "==> دانلود wheel های binary برای $Platform / Python $PythonVersion"
pip download `
    -r $Requirements `
    -d $VendorDir `
    --platform $Platform `
    --python-version $PythonVersion `
    --only-binary=":all:"

Write-Host "==> دانلود wheel های pure-python و وابستگی‌های باقی‌مانده"
pip download -r $Requirements -d $VendorDir

Write-Host ""
Write-Host "تمام. wheel ها در vendor/ ذخیره شدند."
Write-Host "حالا می‌توانید commit کنید:"
Write-Host "  git add vendor/"
Write-Host "  git commit -m `"Add offline vendor wheels`""
