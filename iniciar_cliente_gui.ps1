$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    Write-Error "No se encontró el entorno virtual en $python"
}
$env:PYTHONPATH = $root
Set-Location $root
& $python -m gui_client.app
