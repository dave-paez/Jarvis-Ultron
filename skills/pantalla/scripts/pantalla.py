"""Leer lo que hay en pantalla: un error, una tabla, un correo abierto… El texto lo reconoce el OCR que
trae Windows (Windows.Media.Ocr), en el PC y sin internet.

Como el HUD de Jarvis ocupa toda la pantalla, una captura normal solo mostraría a Jarvis: por eso se lee
la VENTANA que el usuario estaba usando detrás (PrintWindow la dibuja aunque esté tapada)."""
import base64
import ctypes
import os
import subprocess
import tempfile
from ctypes import wintypes
from pathlib import Path

from skills import skill

# Ventanas que nunca son "la que el usuario estaba mirando"
IGNORAR_TITULOS = ("J.A.R.V.I.S.", "ULTRON", "Program Manager", "Configuración", "Microsoft Text Input Application",
                   "Experiencia de entrada de Windows")
IGNORAR_CLASES = ("Shell_TrayWnd", "Shell_SecondaryTrayWnd", "Progman", "WorkerW", "NotifyIconOverflowWindow")

OCR = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | ? { $_.Name -eq 'AsTask' -and
  $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Esperar($op, [Type]$tipo) { $t = $asTask.MakeGenericMethod($tipo).Invoke($null, @($op)); $t.Wait(-1) | Out-Null; $t.Result }
[Windows.Storage.StorageFile, Windows.Storage, ContentType=WindowsRuntime] > $null
[Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType=WindowsRuntime] > $null
[Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType=WindowsRuntime] > $null
[Windows.Globalization.Language, Windows.Globalization, ContentType=WindowsRuntime] > $null
$archivo = Esperar ([Windows.Storage.StorageFile]::GetFileFromPathAsync($env:JARVIS_IMAGEN)) ([Windows.Storage.StorageFile])
$flujo = Esperar ($archivo.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
$decodificador = Esperar ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($flujo)) ([Windows.Graphics.Imaging.BitmapDecoder])
$imagen = Esperar ($decodificador.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
$motor = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if (-not $motor) { $motor = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new('es-MX')) }
$resultado = Esperar ($motor.RecognizeAsync($imagen)) ([Windows.Media.Ocr.OcrResult])
$flujo.Dispose()
$resultado.Lines | % { $_.Text }
"""

def _reconocer(imagen):
    """Texto de una imagen PIL con el OCR de Windows (corre en PowerShell: es una API de Windows)."""
    lado = 2500  # el OCR de Windows no acepta imágenes muy grandes
    if max(imagen.size) > lado:
        escala = lado / max(imagen.size)
        imagen = imagen.resize((int(imagen.width * escala), int(imagen.height * escala)))
    with tempfile.TemporaryDirectory() as carpeta:
        ruta = Path(carpeta) / "pantalla.png"
        imagen.convert("RGB").save(ruta)
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand",
                            base64.b64encode(OCR.encode("utf-16-le")).decode()],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90,
                           env=dict(os.environ, JARVIS_IMAGEN=str(ruta)), creationflags=subprocess.CREATE_NO_WINDOW)
    if r.returncode != 0:
        raise RuntimeError(f"el OCR de Windows falló: {(r.stderr or '').strip()[:300]}")
    return r.stdout.strip()

def _oculta_por_windows(hwnd):
    """Ventanas 'fantasma' de aplicaciones de la Tienda (existen pero no se ven)."""
    oculta = wintypes.DWORD()
    ctypes.windll.dwmapi.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(oculta), ctypes.sizeof(oculta))  # 14 = CLOAKED
    return bool(oculta.value)

def ventanas():
    """Ventanas visibles, de la de más arriba a la de más abajo: [(hwnd, título)]."""
    import win32gui
    lista = []

    def ver(hwnd, _):
        titulo = win32gui.GetWindowText(hwnd).strip()
        if (not titulo or not win32gui.IsWindowVisible(hwnd) or win32gui.IsIconic(hwnd)
                or win32gui.GetClassName(hwnd) in IGNORAR_CLASES or any(i in titulo for i in IGNORAR_TITULOS)
                or _oculta_por_windows(hwnd)):
            return
        izq, arr, der, aba = win32gui.GetWindowRect(hwnd)
        if der - izq > 200 and aba - arr > 120:
            lista.append((hwnd, titulo))
    win32gui.EnumWindows(ver, None)
    return lista

def _capturar_ventana(hwnd):
    """La ventana tal como se ve, aunque Jarvis esté encima (PrintWindow con PW_RENDERFULLCONTENT)."""
    import win32gui
    import win32ui
    from PIL import Image
    anterior = ctypes.windll.user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))  # tamaño real en pantallas con zoom
    try:
        izq, arr, der, aba = win32gui.GetWindowRect(hwnd)
        ancho, alto = der - izq, aba - arr
        hdc = win32gui.GetWindowDC(hwnd)
        origen = win32ui.CreateDCFromHandle(hdc)
        memoria = origen.CreateCompatibleDC()
        mapa = win32ui.CreateBitmap()
        mapa.CreateCompatibleBitmap(origen, ancho, alto)
        memoria.SelectObject(mapa)
        try:
            ctypes.windll.user32.PrintWindow(hwnd, memoria.GetSafeHdc(), 2)
            info = mapa.GetInfo()
            return Image.frombuffer("RGB", (info["bmWidth"], info["bmHeight"]), mapa.GetBitmapBits(True),
                                    "raw", "BGRX", 0, 1)
        finally:
            win32gui.DeleteObject(mapa.GetHandle())
            memoria.DeleteDC()
            origen.DeleteDC()
            win32gui.ReleaseDC(hwnd, hdc)
    finally:
        ctypes.windll.user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(anterior))

@skill("Lee el texto que hay en pantalla (OCR de Windows, sin internet): por defecto la ventana que el usuario "
       "estaba usando detrás de Jarvis. Úsala para '¿qué dice este error?', 'lee la pantalla', 'qué dice esta "
       "ventana', 'resume lo que tengo abierto'.",
       {"titulo": {"type": "string", "description": "Opcional: parte del título de la ventana, ej. 'Excel', 'Outlook'"},
        "que": {"type": "string", "enum": ["ventana", "pantalla"],
                "description": "Opcional: 'ventana' (por defecto) o 'pantalla' (todo lo visible)"}},
       opcionales=("titulo", "que"), aviso="Leyendo la pantalla", datos_externos=True)
def leer_pantalla(titulo="", que="ventana"):
    if que == "pantalla":
        from PIL import ImageGrab
        imagen, nombre = ImageGrab.grab(all_screens=True), "la pantalla"
    else:
        lista = ventanas()
        if titulo:
            lista = [v for v in lista if titulo.lower() in v[1].lower()]
        if not lista:
            abiertas = ", ".join(t for _, t in ventanas()[:8]) or "ninguna"
            return f"No encontré esa ventana{f' («{titulo}»)' if titulo else ''}. Ventanas abiertas: {abiertas}."
        hwnd, nombre = lista[0]
        imagen, nombre = _capturar_ventana(hwnd), f"la ventana «{nombre}»"
    texto = _reconocer(imagen)
    if not texto:
        return f"No encontré texto en {nombre} (puede ser una imagen, un video o una ventana que no se deja capturar)."
    lineas = texto.splitlines()
    recorte = "\n…(recortado)" if len(texto) > 5000 else ""
    return f"Texto de {nombre} ({len(lineas)} líneas):\n{texto[:5000]}{recorte}"
