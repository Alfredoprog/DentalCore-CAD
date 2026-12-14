# Convierte el MSI de DentalCore CAD en MSIX x64 sin ejecutar el instalador.
$ErrorActionPreference = "Stop"
$base = Join-Path $env:RUNNER_TEMP "store"
$extraido = Join-Path $base "extraido"
$contenido = Join-Path $base "contenido"
New-Item -ItemType Directory -Force -Path $extraido,$contenido | Out-Null
$msi = @(Get-ChildItem "$env:RUNNER_TEMP/instaladores" -Recurse -Filter '*_x64_es-ES.msi')
if ($msi.Count -ne 1) { throw "Se esperaba un único MSI" }
$proceso = Start-Process msiexec.exe -ArgumentList "/a `"$($msi[0].FullName)`" /qn TARGETDIR=`"$extraido`" /L*v `"$base/msi.log`"" -Wait -PassThru
if ($proceso.ExitCode) { throw "Extracción MSI: $($proceso.ExitCode)" }
$app = @(Get-ChildItem $extraido -Recurse -Filter dentalcore-cad.exe)
if ($app.Count -ne 1) { throw "No se encontró el ejecutable" }
Copy-Item "$($app[0].DirectoryName)/*" $contenido -Recurse
if (!(Test-Path "$contenido/motor/motor.exe")) { throw "Falta el Motor" }
New-Item -ItemType Directory "$contenido/Assets" -Force | Out-Null
foreach ($icono in 'StoreLogo','Square150x150Logo','Square44x44Logo') {
    Copy-Item "Desktop/src-tauri/icons/$icono.png" "$contenido/Assets/"
}
[xml]$xml = Get-Content "$PSScriptRoot/AppxManifest.xml" -Raw -Encoding utf8
$nombre = "DentalCore-CAD-PRUEBA-x64"
if ($env:STORE_NAME -or $env:STORE_PUBLISHER -or $env:STORE_DISPLAY) {
    if (!$env:STORE_NAME -or !$env:STORE_PUBLISHER -or !$env:STORE_DISPLAY) { throw "Identidad incompleta" }
    $xml.Package.Identity.Name = $env:STORE_NAME
    $xml.Package.Identity.Publisher = $env:STORE_PUBLISHER
    $xml.Package.Properties.PublisherDisplayName = $env:STORE_DISPLAY
    $nombre = "DentalCore-CAD-Store-x64"
}
if ($env:STORE_VERSION) { $xml.Package.Identity.Version = $env:STORE_VERSION }
$xml.Save("$contenido/AppxManifest.xml")
$sdk = Get-ChildItem "${env:ProgramFiles(x86)}/Windows Kits/10/bin/*/x64/makeappx.exe" | Sort-Object FullName -Descending | Select-Object -First 1
if (!$sdk) { throw "Falta Windows SDK" }
$salida = "$base/$nombre.msix"
& $sdk.FullName pack /d $contenido /p $salida /o
if ($LASTEXITCODE) { throw "Falló MakeAppx pack" }
& $sdk.FullName unpack /p $salida /d "$base/verificacion" /o
if ($LASTEXITCODE) { throw "Falló MakeAppx unpack" }
foreach ($archivo in 'motor/motor.exe','dentalcore-cad.exe') {
    if ((Get-FileHash "$contenido/$archivo").Hash -ne (Get-FileHash "$base/verificacion/$archivo").Hash) { throw "Diferencia en $archivo" }
}
$respuesta = '{"id":1,"op":"capacidades","args":{}}' | & "$base/verificacion/motor/motor.exe" --salida "$base/caso"
if ($LASTEXITCODE -or !(($respuesta | ConvertFrom-Json).ok)) { throw "El Motor no respondió" }
Write-Host "Motor verificado en el paquete extraído"
Get-FileHash $salida
