[CmdletBinding()]
param([string]$Wheelhouse = '', [string]$ExistingVenv = '')
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
Write-Host "BOM setup - application: $root" -ForegroundColor Cyan
Write-Host 'This installer does not replace or reset your database.' -ForegroundColor Yellow
if (!(Test-Path (Join-Path $root 'bom\tui.py'))) { throw 'Application files are missing. Extract the full ZIP first.' }
if ($ExistingVenv) {
    if ($Wheelhouse) { throw 'Use either -ExistingVenv or -Wheelhouse, not both.' }
    $python = Join-Path $ExistingVenv 'Scripts\python.exe'
    if (!(Test-Path $python -PathType Leaf)) { throw 'Existing virtual environment Python not found.' }
    Write-Host 'Checking the existing environment without downloading or modifying packages...' -ForegroundColor Cyan
} else {
    $py = Get-Command py -ErrorAction SilentlyContinue
    if (-not $py) { throw 'Python launcher not found. Install Python 3.12 or 3.13 for Windows first.' }
    $versionFlag = $null
    foreach ($flag in @('-3.13','-3.12','-3')) {
        & py $flag -c "import sys; sys.exit(0 if sys.version_info >= (3,12) else 1)" 2>$null
        if ($LASTEXITCODE -eq 0) { $versionFlag = $flag; break }
    }
    if (-not $versionFlag) { throw 'Python 3.12 or newer is required; Python 3.12 or 3.13 is recommended.' }
    & py $versionFlag --version
    $venv = Join-Path $root '.bom-venv'
    $python = Join-Path $venv 'Scripts\python.exe'
    if (!(Test-Path $python)) {
        Write-Host 'Creating an isolated Python environment...' -ForegroundColor Cyan
        & py $versionFlag -m venv $venv
        if ($LASTEXITCODE -ne 0) { throw 'Could not create virtual environment.' }
    }
    if ($Wheelhouse) {
        if (!(Test-Path $Wheelhouse -PathType Container)) { throw 'Wheelhouse directory does not exist.' }
        Write-Host 'Installing from local wheelhouse only...' -ForegroundColor Cyan
        & $python -m pip install --no-index --find-links $Wheelhouse -r (Join-Path $root 'requirements-runtime.txt')
    } else {
        Write-Host 'Installing dependencies from PyPI. This requires an internet connection.' -ForegroundColor Cyan
        & $python -m pip install --timeout 20 --retries 1 -r (Join-Path $root 'requirements-runtime.txt')
    }
    if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed. No BOM command was registered. Retry with -Wheelhouse <directory> containing compatible wheels.' }
}
& $python -c "import sys,textual,pandas,openpyxl; assert sys.version_info >= (3,12); assert (1,0) <= tuple(map(int,textual.__version__.split('.')[:2])) < (2,0); print('Runtime dependencies OK')"
if ($LASTEXITCODE -ne 0) { throw 'Dependency verification failed. No BOM command was registered.' }
$bin = Join-Path $env:LOCALAPPDATA 'BOM\bin'
New-Item -ItemType Directory -Force -Path $bin | Out-Null
$cmd = Join-Path $bin 'BOM.cmd'
if (Test-Path $cmd) {
    $existing = Get-Content $cmd -Raw
    if ($existing -notlike '*BOM-TUI-LAUNCHER*') { throw "Refusing to overwrite an existing command at $cmd" }
    Write-Host "Updating existing BOM launcher at $cmd" -ForegroundColor Yellow
}
# A private environment variable points the Python interpreter at the extracted app folder.
$lines = @('@echo off','rem BOM-TUI-LAUNCHER', ('pushd "{0}"' -f $root), ('set "PYTHONPATH={0};%PYTHONPATH%"' -f $root), ('"{0}" -m bom.tui %*' -f $python), 'set "BOM_EXIT=%ERRORLEVEL%"', 'popd', 'exit /b %BOM_EXIT%')
Set-Content -Path $cmd -Value $lines -Encoding Ascii
$userPath = [Environment]::GetEnvironmentVariable('Path','User')
if (-not $userPath) { $userPath = '' }
if (-not (($userPath -split ';') | Where-Object { $_.TrimEnd('\') -ieq $bin.TrimEnd('\') })) {
    $newPath = if ($userPath.TrimEnd(';')) { $userPath.TrimEnd(';') + ';' + $bin } else { $bin }
    [Environment]::SetEnvironmentVariable('Path',$newPath,'User')
}
Write-Host 'Installed. Open a NEW PowerShell window and enter BOM.' -ForegroundColor Green
Write-Host 'Keep this application folder in place. Existing databases are not replaced.'
