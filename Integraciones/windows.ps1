# Ejecutar en Windows x64 con Python 3.13, Cargo y herramientas de C++.
$ErrorActionPreference = "Stop"
function Invoke-DentalCorePython {
    & $script:PythonExe @args
    if ($LASTEXITCODE -ne 0) { throw "Falló el paso de compilación o prueba" }
}
Push-Location (Split-Path $PSScriptRoot -Parent)
try {
    $Base = Join-Path $env:TEMP ("DentalCore-" + [guid]::NewGuid())
    python -m venv "$Base/venv"
    if ($LASTEXITCODE -ne 0) { throw "No se pudo crear el entorno" }
    $script:PythonExe = "$Base/venv/Scripts/python.exe"
    Invoke-DentalCorePython -m pip install --only-binary=:all: -r requisitos.txt mcp==1.30.0 pyinstaller==6.22.3
    Invoke-DentalCorePython -m PyInstaller Desktop/motor.spec --distpath "$Base/cad" --workpath "$Base/build"
    Invoke-DentalCorePython Integraciones/empaquetar.py "$Base/paquetes"
    Invoke-DentalCorePython Integraciones/prueba.py
    Invoke-DentalCorePython Integraciones/verificar_paquetes.py "$Base/paquetes" "$Base/cad"
    Write-Output "Paquetes verificados en $Base/paquetes"
    if ($env:GITHUB_OUTPUT) { Add-Content -Path $env:GITHUB_OUTPUT -Value "paquetes=$Base/paquetes" }
} finally {
    Pop-Location
}
