# Finder installer for Windows. Downloads Python, the libraries, Ollama and the AI models.
# Safe to run again: finished steps are skipped.
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$Runtime = Join-Path $Root 'runtime'
$Py = Join-Path $Runtime 'python\python.exe'
$PyUrl = 'https://github.com/astral-sh/python-build-standalone/releases/download/20261211/cpython-3.12.16%2B20261211-x86_64-pc-windows-msvc-install_only.tar.gz'
$PySha = 'f9dad5bbd14035202bf9598e2032ac15d3036b6ab3e1acaaa13d3f9986168b82'
$MaxRoot = 100
$env:PYTHONNOUSERSITE = '1'
$env:PYTHONUTF8 = '1'

try {
  Write-Host '== Finder installer =='
  Write-Host "Folder: $Root"
  if ($Root.Length -gt $MaxRoot) { throw "The folder path is too long for Windows. Move the folder to a short path such as C:\Finder." }
  if ($env:PROCESSOR_ARCHITECTURE -ne 'AMD64') { throw 'This installer needs a 64-bit Intel or AMD computer.' }
  New-Item -ItemType Directory -Force $Runtime | Out-Null

  if (-not (Test-Path $Py)) {
    Write-Host '- Downloading Python...'
    $tar = Join-Path $Runtime 'python.tar.gz'
    & curl.exe -fL --retry 3 --progress-bar -o $tar $PyUrl
    if ($LASTEXITCODE) { throw 'Could not download Python.' }
    if ((Get-FileHash $tar -Algorithm SHA256).Hash -ne $PySha) { Remove-Item $tar; throw 'The Python download is damaged.' }
    & "$env:SystemRoot\System32\tar.exe" -xzf $tar -C $Runtime
    if ($LASTEXITCODE) { throw 'Could not unpack Python.' }
    Remove-Item $tar
  }

  Write-Host '- Installing the libraries...'
  & $Py -m pip install -q --disable-pip-version-check --no-warn-script-location -r "$PSScriptRoot\requirements-windows.txt"
  if ($LASTEXITCODE) { throw 'Could not install the libraries.' }
  & $Py "$PSScriptRoot\setup_app.py"
  if ($LASTEXITCODE) { throw 'See the message above.' }

  Write-Host ''
  Write-Host 'Installed. Next: double-click "Start Finder (Windows).bat".' -ForegroundColor Green
  Write-Host 'Or open a new terminal window and type: finder index'
} catch {
  Write-Host ''
  Write-Host "Setup stopped: $_" -ForegroundColor Red
  Write-Host 'Fix the problem and run the installer again; finished steps are kept.'
  exit 1
}
