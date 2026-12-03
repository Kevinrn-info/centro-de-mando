<#
.SYNOPSIS
  Prepara el entorno local: venv de Python, dependencias npm, archivo .env y hooks de Git.
.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
#>
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

function Test-Tool($name) { [bool](Get-Command $name -ErrorAction SilentlyContinue) }

Write-Host "== Centro de Mando: configuración inicial ==" -ForegroundColor Cyan
foreach ($t in 'python', 'node', 'npm', 'git') {
    if (-not (Test-Tool $t)) { throw "Falta '$t' en el PATH." }
}
if (-not (Test-Tool 'docker')) {
    Write-Warning "Docker no está instalado. Funciona en modo local sin Docker; instala Docker Desktop para 'docker compose up'."
}

# 1) Backend: entorno virtual aislado
$venv = Join-Path $Root 'backend\.venv'
if (-not (Test-Path $venv)) {
    Write-Host "-> Creando entorno virtual en backend\.venv"
    python -m venv $venv
} else {
    # Un venv copiado o sincronizado desde otra carpeta (OneDrive, otro equipo) conserva rutas
    # absolutas ajenas en pyvenv.cfg y sus lanzadores (pip.exe...) apuntan al sitio original.
    $cfg = Join-Path $venv 'pyvenv.cfg'
    $created = $null
    if (Test-Path $cfg) {
        $line = Get-Content $cfg | Where-Object { $_ -match '^\s*command\s*=' } | Select-Object -First 1
        if ($line -match '-m\s+venv\s+(?:--\S+\s+)*(?:"([^"]+)"|(\S.*?))\s*$') {
            $created = if ($Matches[1]) { $Matches[1] } else { $Matches[2] }
        }
    }
    $here = [IO.Path]::GetFullPath($venv).TrimEnd('\')
    if ($created -and ([IO.Path]::GetFullPath($created).TrimEnd('\') -ne $here)) {
        throw ("backend\.venv se creó en otra ruta ($created) y no funcionará aquí. " +
               "Bórralo (Remove-Item -Recurse -Force backend\.venv) y vuelve a ejecutar setup.ps1.")
    }
}
$py = Join-Path $venv 'Scripts\python.exe'
& $py -m pip install --upgrade pip --quiet
& $py -m pip install -r backend\requirements-dev.txt --quiet
Write-Host "-> Dependencias de Python instaladas" -ForegroundColor Green

# 2) Frontend: instalación reproducible desde package-lock.json
Push-Location frontend
if (Test-Path package-lock.json) { npm ci } else { npm install }
Pop-Location
Write-Host "-> Dependencias de npm instaladas" -ForegroundColor Green

# 3) Configuración local
if (-not (Test-Path .env)) {
    Copy-Item .env.example .env
    Write-Host "-> Creado .env a partir de .env.example (no se sube a Git)"
}

# 4) Git
if (-not (Test-Path .git)) { git init -b main | Out-Null }
if (Test-Tool 'pre-commit') { pre-commit install } else {
    Write-Host "   (Opcional) pip install pre-commit; pre-commit install  -> detecta secretos antes de cada commit"
}

Write-Host "`nListo. Arranca con:  powershell -ExecutionPolicy Bypass -File scripts\dev.ps1" -ForegroundColor Cyan
