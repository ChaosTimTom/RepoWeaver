$ErrorActionPreference = "Stop"

Write-Host "Starting RepoWeaver..."

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $scriptDir\..

# Check if python is available
if (-not (Get-Command "python" -ErrorAction SilentlyContinue)) {
    Write-Error "Python is not installed or not in PATH."
    exit 1
}

Write-Host "Ensuring Python dependencies are installed..."
& python -m pip install --disable-pip-version-check -r backend/requirements.txt | Out-Null

# Start Backend
Write-Host "Starting Backend on port 19191..."
$backendProcess = Start-Process -FilePath "python" -ArgumentList "backend/main.py" -PassThru -NoNewWindow

# Wait for user to exit
Write-Host "RepoWeaver is running. Close this window to stop."
try {
    $backendProcess.WaitForExit()
} finally {
    if (-not $backendProcess.HasExited) {
        Stop-Process -Id $backendProcess.Id -Force
    }
}
