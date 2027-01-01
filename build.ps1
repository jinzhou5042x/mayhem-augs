# Builds dist\MayhemAugs.exe. Needs Python 3.12 (64-bit).
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Test-Path .venv)) {
    py -3.12 -m venv .venv
    .venv\Scripts\python.exe -m pip install -q -r requirements.txt -r requirements-dev.txt
}
.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --log-level WARN --distpath build MayhemAugs.spec
if ($LASTEXITCODE) { throw 'The build failed.' }

$exe = "$PSScriptRoot\dist\MayhemAugs.exe"
$running = Get-Process MayhemAugs -ErrorAction SilentlyContinue | Where-Object Path -eq $exe
if ($running) {
    Write-Host 'The build is ready. Close Mayhem Augs to put it in place.'
    $running | Wait-Process
}
New-Item -ItemType Directory -Force dist | Out-Null
Move-Item -Force build\MayhemAugs.exe $exe
Remove-Item -Recurse -Force build          # intermediate files

# Windows remembers icons by path, so a desktop shortcut gets its icon under a name that changes with the picture.
$link = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Mayhem Augs.lnk'
if (Test-Path $link) {
    $icon = "dist\icon-$((Get-FileHash assets\icon.ico).Hash.Substring(0, 8)).ico"
    Copy-Item assets\icon.ico $icon
    $shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut($link)
    $shortcut.TargetPath = $exe
    $shortcut.IconLocation = "$PSScriptRoot\$icon,0"
    $shortcut.Save()
    Get-ChildItem dist\icon-*.ico | Where-Object Name -ne (Split-Path $icon -Leaf) | Remove-Item
}
Get-Item dist\MayhemAugs.exe | Select-Object Name, @{n = 'MB'; e = { [math]::Round($_.Length / 1MB, 1) } }
