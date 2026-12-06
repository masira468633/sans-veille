# Reconstruit dist\SansVeille.exe (Windows, sans console).
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

python tools\make_icon.py
if ($LASTEXITCODE -ne 0) { throw "Échec de la génération de l'icône." }

python -m PyInstaller --noconfirm --clean --onefile --windowed `
    --name SansVeille --icon icon.ico app.py
if ($LASTEXITCODE -ne 0) { throw "Échec de PyInstaller." }

Write-Host ""
Write-Host "Exécutable prêt : dist\SansVeille.exe"
