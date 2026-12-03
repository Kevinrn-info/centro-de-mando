<#
.SYNOPSIS
  Lo ejecuta la tarea programada de las 07:00. También puedes lanzarlo a mano.
  Deja un registro en logs\reporte-diario.log
#>
param([switch]$ConClaude)
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$log = Join-Path $Root 'logs\reporte-diario.log'
New-Item -ItemType Directory -Force -Path (Split-Path $log) | Out-Null

function Write-Log($msg) { "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $msg" | Out-File -Append -Encoding utf8 $log }

try {
    Push-Location (Join-Path $Root 'backend')
    $out = & .\.venv\Scripts\python.exe -m app.cli daily-report 2>&1
    Write-Log "OK $out"
    Pop-Location

    if ($ConClaude) {
        if (-not (Get-Command claude -ErrorAction SilentlyContinue)) { throw "No se encontró 'claude' en el PATH" }
        Push-Location $Root
        # Permisos acotados: solo leer y editar archivos del proyecto.
        $res = & claude -p "Ejecuta la skill reporte-diario para hoy y completa la sección de análisis." `
            --allowedTools "Read,Write,Edit,Glob,Grep" 2>&1
        Write-Log "Claude: $($res | Select-Object -Last 3)"
        Pop-Location
    }
} catch {
    Write-Log "ERROR $_"
    exit 1
}
