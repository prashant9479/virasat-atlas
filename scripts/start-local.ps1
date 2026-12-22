param([ValidateRange(1024,65535)][int]$Port = 8001)
$ErrorActionPreference = 'Stop'
$projectDirectory = Split-Path -Parent $PSScriptRoot
$pythonExecutable = Join-Path $projectDirectory '.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $pythonExecutable)) {
    throw 'Create .venv and install requirements.txt first. See README.md.'
}
Push-Location -LiteralPath $projectDirectory
try {
    Write-Host "Virasat Atlas: http://127.0.0.1:$Port/index.html"
    Write-Host "Preserve: http://127.0.0.1:$Port/preserve.html"
    Write-Host 'Press Ctrl+C to stop. Existing data is retained.'
    & $pythonExecutable -B -m uvicorn app.main:app --host 127.0.0.1 --port $Port
} finally {
    Pop-Location
}
