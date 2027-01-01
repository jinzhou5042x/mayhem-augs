# Builds dist\MayhemTiers.exe. Needs Python 3.12 (64-bit).
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
Set-Location $PSScriptRoot
if (-not (Test-Path .venv)) {
    py -3.12 -m venv .venv
    .venv\Scripts\python.exe -m pip install -q -r requirements.txt -r requirements-dev.txt
}
.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --log-level WARN MayhemTiers.spec
Remove-Item -Recurse -Force build          # intermediate files
Get-Item dist\MayhemTiers.exe | Select-Object Name, @{n = 'MB'; e = { [math]::Round($_.Length / 1MB, 1) } }
