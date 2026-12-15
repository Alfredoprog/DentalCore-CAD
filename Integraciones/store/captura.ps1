# Capturar solo la ventana de la aplicación en un runner limpio.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
Add-Type @'
using System;
using System.Runtime.InteropServices;
public static class VentanaCAD {
    [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr hwnd, IntPtr dc, uint flags);
    [DllImport("user32.dll")] public static extern bool MoveWindow(IntPtr hwnd, int x, int y, int w, int h, bool repaint);
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr hwnd, out Rect r);
    public struct Rect { public int x,y,right,bottom; }
}
'@
$base = Join-Path $env:RUNNER_TEMP 'store/verificacion'
$app = Start-Process "$base/dentalcore-cad.exe" -WorkingDirectory $base -PassThru
try {
    foreach ($i in 1..60) {
        $app.Refresh()
        if ($app.HasExited) { throw "Salida anticipada del CAD" }
        $hwnd = $app.MainWindowHandle
        if ($hwnd -ne [IntPtr]::Zero) { break }
        Start-Sleep -Milliseconds 500
    }
    if (!$hwnd -or ![VentanaCAD]::MoveWindow($hwnd,0,0,1600,900,$true)) { throw "Ventana no disponible" }
    Start-Sleep -Seconds 14
    $rect = New-Object VentanaCAD+Rect
    if (![VentanaCAD]::GetWindowRect($hwnd,[ref]$rect)) { throw "Sin dimensiones" }
    $bitmap = [Drawing.Bitmap]::new(($rect.right-$rect.x),($rect.bottom-$rect.y),[Drawing.Imaging.PixelFormat]::Format24bppRgb)
    try {
        $g = [Drawing.Graphics]::FromImage($bitmap)
        $dc = $g.GetHdc()
        try {
            if (![VentanaCAD]::PrintWindow($hwnd,$dc,2)) { throw "No se pudo capturar la ventana" }
        } finally { $g.ReleaseHdc($dc); $g.Dispose() }
        $bitmap.Save("$env:RUNNER_TEMP/store/Inicio.png",[Drawing.Imaging.ImageFormat]::Png)
    } finally { $bitmap.Dispose() }
} finally { if (!$app.HasExited) { $app.Kill($true) } }
