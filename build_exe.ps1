# Build AngelsOnlineRebind.exe: one file, windowed (no console), no prerequisites.
# Output: dist\AngelsOnlineRebind.exe
$ErrorActionPreference = "Stop"

if (-not (Test-Path ".\.venv\Scripts\python.exe")) {
    python -m venv .venv
}
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt

.\.venv\Scripts\python.exe -m PyInstaller `
    --onefile `
    --windowed `
    --name AngelsOnlineRebind `
    --icon angel.ico `
    --version-file version_info.txt `
    --add-data "angel.ico;." `
    main.py

Write-Host "Built dist\AngelsOnlineRebind.exe"
