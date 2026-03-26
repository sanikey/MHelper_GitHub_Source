$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    throw "Python not found in PATH. Install Python 3.10+ first."
}

if (-not (Test-Path ".venv")) {
    python -m venv .venv
}

$venvPython = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"

& $venvPython -m pip install --upgrade pip
& $venvPython -m pip install -r requirements.txt pyinstaller

& $venvPython -m PyInstaller --noconfirm --clean --windowed --name "MHelper" --onedir main.py

Write-Host ""
Write-Host "Build complete: dist\MHelper\MHelper.exe"
Write-Host "Folder to distribute: dist\MHelper"
