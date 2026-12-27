# Builds dist\E7SecretShop.exe on Windows. From the project folder, in PowerShell:
#
#     powershell -ExecutionPolicy Bypass -File scripts\build.ps1
#
# 1. Creates .venv-build (once), installs the app with PyInstaller, and prepares vendor\tesseract
#    (scripts\fetch_tesseract.py; needs 7-Zip).
# 2. Builds the self-test variant (same bundle, console, no admin manifest) and runs --self-test,
#    so a broken bundle fails here instead of after the UAC prompt.
# 3. Builds the real exe.
# 4. Moves it into dist\. Both exes are built in build\staging, because a running copy of the app locks
#    dist\E7SecretShop.exe (it keeps reading its code from it). If one is running, the script waits
#    for it to close, up to -WaitMinutes, and then finishes: there is nothing to rebuild.
# -Release makes a release build: no debug captures unless the config's save_debug turns them on.
param([string]$Python = "python", [switch]$Release, [int]$WaitMinutes = 30)

$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
if ($Release) { $env:E7SHOP_RELEASE = "1"; Write-Host "Release build" } else { Remove-Item Env:E7SHOP_RELEASE -ErrorAction SilentlyContinue }

function Invoke-Checked([string]$what, [scriptblock]$command) {
    & $command
    if ($LASTEXITCODE -ne 0) { throw "$what failed (exit code $LASTEXITCODE)" }
}

if (-not (Test-Path ".venv-build\Scripts\python.exe")) {
    Write-Host "Creating .venv-build"
    Invoke-Checked "Creating the build venv" { & $Python -m venv .venv-build }
}
$py = (Resolve-Path ".venv-build\Scripts\python.exe").Path
Invoke-Checked "Upgrading pip" { & $py -m pip install --quiet --upgrade pip }
Invoke-Checked "Installing dependencies" { & $py -m pip install --quiet -e ".[build]" }
# Tesseract to bundle. Up to date already when scripts/build-from-wsl.sh prepared it (stripped).
Invoke-Checked "Preparing Tesseract" { & $py scripts\fetch_tesseract.py }

$staging = "build\staging"
$staged = Join-Path $staging "E7SecretShop.exe"
$target = "dist\E7SecretShop.exe"

Write-Host "Building the self-test exe"
$env:E7SHOP_SELFTEST_BUILD = "1"
try {
    Invoke-Checked "The self-test build" { & $py -m PyInstaller --noconfirm --clean --log-level WARN --distpath $staging build.spec }
} finally {
    Remove-Item Env:E7SHOP_SELFTEST_BUILD
}

$report = Join-Path $env:TEMP "e7shop-selftest.txt"
Remove-Item $report -ErrorAction SilentlyContinue
& (Join-Path $staging "E7SecretShop-selftest.exe") --self-test $report
$code = $LASTEXITCODE
if (Test-Path $report) { Get-Content $report | ForEach-Object { Write-Host "  $_" } }
if ($code -ne 0) { throw "The self-test failed (exit code $code)" }
Remove-Item (Join-Path $staging "E7SecretShop-selftest.exe")

Write-Host "Building E7SecretShop.exe"
Invoke-Checked "The build" { & $py -m PyInstaller --noconfirm --log-level WARN --distpath $staging build.spec }

# Replacing the exe fails while a copy started from dist\ is running, so wait for it to be closed.
# A copy started from any other folder doesn't lock it.
New-Item -ItemType Directory -Force "dist" | Out-Null
$deadline = (Get-Date).AddMinutes($WaitMinutes)
$waiting = $false
while ($true) {
    try {
        Move-Item -Force $staged $target
        break
    } catch [System.IO.IOException], [System.UnauthorizedAccessException] {
        if ((Get-Date) -gt $deadline) {
            throw "E7SecretShop.exe was still running after $WaitMinutes minutes. The new exe is in $staged; close the app and build again"
        }
        if (-not $waiting) {
            Write-Host "WAITING: the build is ready, but E7 Secret Shop is running from dist\ and locks the exe."
            Write-Host "Close every E7 Secret Shop window and the build finishes by itself (waiting up to $WaitMinutes minutes)."
            $waiting = $true
        }
        Start-Sleep -Seconds 2
    }
}
if ($waiting) { Write-Host "The app was closed; the new exe is in place." }

$exe = Resolve-Path $target
Write-Host ("Built {0} ({1:N1} MB)" -f $exe, ((Get-Item $exe).Length / 1MB))
