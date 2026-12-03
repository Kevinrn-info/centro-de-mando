<#
.SYNOPSIS
  Arranca backend (127.0.0.1:8000) y frontend (127.0.0.1:5173) en ventanas separadas y abre el navegador.
#>
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $Root 'backend\.venv\Scripts\python.exe'
if (-not (Test-Path $py)) { throw "No existe backend\.venv. Ejecuta primero scripts\setup.ps1" }

Start-Process powershell -WorkingDirectory (Join-Path $Root 'backend') -ArgumentList @(
    '-NoProfile', '-ExecutionPolicy', 'Bypass', '-NoExit', '-Command',
    "`$host.UI.RawUI.WindowTitle='CDM backend'; & '$py' -m uvicorn app.main:create_app --factory --reload --host 127.0.0.1 --port 8000 --timeout-graceful-shutdown 3"
)
Start-Process powershell -WorkingDirectory (Join-Path $Root 'frontend') -ArgumentList @(
    '-NoProfile', '-ExecutionPolicy', 'Bypass', '-NoExit', '-Command', "`$host.UI.RawUI.WindowTitle='CDM frontend'; npm.cmd run dev"
)
Start-Sleep -Seconds 4
Start-Process 'http://127.0.0.1:5173'
Write-Host "Centro de Mando en http://127.0.0.1:5173  (API: http://127.0.0.1:8000/api/docs)" -ForegroundColor Cyan
