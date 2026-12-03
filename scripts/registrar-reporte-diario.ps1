<#
.SYNOPSIS
  Registra (o quita) una tarea programada de Windows que genera el reporte diario a las 07:00.

.DESCRIPTION
  Modo por defecto: ejecuta `python -m app.cli daily-report` (rápido, sin coste, sin red).
  Con -ConClaude: además pide a Claude Code (modo no interactivo) que ejecute la skill
  `reporte-diario`, que añade análisis y recomendaciones al reporte.

  Si el equipo está apagado a las 07:00, la tarea se ejecuta al encenderlo (StartWhenAvailable).

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\registrar-reporte-diario.ps1
  powershell -ExecutionPolicy Bypass -File scripts\registrar-reporte-diario.ps1 -Hora 07:30 -ConClaude
  powershell -ExecutionPolicy Bypass -File scripts\registrar-reporte-diario.ps1 -Quitar
#>
param(
    [string]$Hora = '07:00',
    [switch]$ConClaude,
    [switch]$Quitar
)
$ErrorActionPreference = 'Stop'
$TaskName = 'CentroDeMando - Reporte diario'
$Root = Split-Path -Parent $PSScriptRoot

if ($Quitar) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
    Write-Host "Tarea '$TaskName' eliminada."
    return
}

$py = Join-Path $Root 'backend\.venv\Scripts\python.exe'
if (-not (Test-Path $py)) { throw "No existe backend\.venv. Ejecuta primero scripts\setup.ps1" }

$runner = Join-Path $PSScriptRoot 'ejecutar-reporte-diario.ps1'
$argList = "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$runner`""
if ($ConClaude) { $argList += ' -ConClaude' }

$action   = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument $argList -WorkingDirectory $Root
$trigger  = New-ScheduledTaskTrigger -Daily -At $Hora
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -DontStopIfGoingOnBatteries -AllowStartIfOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 20)

Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Settings $settings `
    -Description 'Genera data\reports\AAAA-MM-DD.md con el estado de tareas' -Force | Out-Null

Write-Host "Registrada '$TaskName' todos los días a las $Hora." -ForegroundColor Green
Write-Host "Probar ahora:  Start-ScheduledTask -TaskName '$TaskName'"
