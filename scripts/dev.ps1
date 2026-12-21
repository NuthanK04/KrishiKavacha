<#
.SYNOPSIS
  Starts the API, the scheduler and the frontend in three new PowerShell windows.
  Close a window (or press Ctrl+C in it) to stop that process.
#>
$Root = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $Root "backend"
$Frontend = Join-Path $Root "frontend"
$Activate = Join-Path $Backend ".venv\Scripts\Activate.ps1"

Start-Process powershell -ArgumentList "-NoExit", "-Command",
    "Set-Location '$Backend'; . '$Activate'; uvicorn app.main:app --reload --port 8000"
Start-Process powershell -ArgumentList "-NoExit", "-Command",
    "Set-Location '$Backend'; . '$Activate'; python -m app.jobs.scheduler"
Start-Process powershell -ArgumentList "-NoExit", "-Command",
    "Set-Location '$Frontend'; npm run dev"

Write-Host "API:       http://127.0.0.1:8000/docs"
Write-Host "Frontend:  http://localhost:5173"
