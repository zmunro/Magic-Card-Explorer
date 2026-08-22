# Build the Windows download: a self-contained app wrapped in a per-user installer.
#
#   powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1
#
# Output: dist\Magic-Card-Explorer-<version>-Windows-Setup.exe
#
# Needs uv and Inno Setup 6 on PATH (the release workflow installs both).
# The installer is not code-signed, because a Windows signing certificate is a
# paid, identity-verified product; SmartScreen will therefore warn once. See
# README.md for what the person installing it should expect.

$ErrorActionPreference = "Stop"

$Repo = Split-Path -Parent $PSScriptRoot
Set-Location $Repo

$Version = if ($env:APP_VERSION) { $env:APP_VERSION } else { (Get-Content VERSION).Trim() }

function Say($msg) { Write-Host "==> $msg" -ForegroundColor Magenta }

Say "Rendering icons"
uv run packaging/make_icons.py
if ($LASTEXITCODE -ne 0) { throw "icon generation failed" }

Say "Freezing the app with PyInstaller (version $Version)"
Remove-Item -Recurse -Force dist\MagicCardExplorer -ErrorAction SilentlyContinue
$env:APP_VERSION = $Version
uv run --with pyinstaller --with pyside6-essentials --with requests `
  pyinstaller packaging/magic_card.spec --noconfirm --distpath dist --workpath build
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }

$Exe = "dist\MagicCardExplorer\MagicCardExplorer.exe"
if (-not (Test-Path $Exe)) { throw "PyInstaller produced no .exe" }

Say "Smoke-testing the frozen app"
# Proves the bundle carries its own Python, Qt, TLS certificates and image
# codecs rather than borrowing anything from the build machine.
& $Exe --selftest
if ($LASTEXITCODE -ne 0) { throw "selftest failed - refusing to package a broken build" }

Say "Building the installer"
$ISCC = @(
  "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
  "${env:ProgramFiles}\Inno Setup 6\ISCC.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1

if (-not $ISCC) {
  $ISCC = (Get-Command ISCC.exe -ErrorAction SilentlyContinue).Source
}
if (-not $ISCC) { throw "Inno Setup 6 not found (install it, or add ISCC.exe to PATH)" }

& $ISCC "/DAppVersion=$Version" packaging\installer.iss
if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed" }

$Setup = "dist\Magic-Card-Explorer-Windows-Setup.exe"
if (-not (Test-Path $Setup)) { throw "installer was not produced" }

$Size = [math]::Round((Get-Item $Setup).Length / 1MB, 1)
Say "Done: $Setup ($Size MB)"
