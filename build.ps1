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

# Windows remembers icons by path, so a desktop shortcut gets its icon under a name that changes with the picture.
$link = Join-Path ([Environment]::GetFolderPath('Desktop')) 'MayhemTiers.lnk'
if (Test-Path $link) {
    $icon = "dist\icon-$((Get-FileHash assets\icon.ico).Hash.Substring(0, 8)).ico"
    Copy-Item assets\icon.ico $icon
    $shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut($link)
    $shortcut.TargetPath = "$PSScriptRoot\dist\MayhemTiers.exe"
    $shortcut.IconLocation = "$PSScriptRoot\$icon,0"
    $shortcut.Save()
    Get-ChildItem dist\icon-*.ico | Where-Object Name -ne (Split-Path $icon -Leaf) | Remove-Item
}
Get-Item dist\MayhemTiers.exe | Select-Object Name, @{n = 'MB'; e = { [math]::Round($_.Length / 1MB, 1) } }
