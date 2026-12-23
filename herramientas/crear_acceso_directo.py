"""Crea el ícono gris (asistente.ico) y el acceso directo único "Asistente" en el Escritorio.
Sirve para Jarvis y Ultron: el color lo toma la pantalla al abrir. Ejecútalo una vez:
    python herramientas/crear_acceso_directo.py"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
import win32com.client

CARPETA = Path(__file__).parents[1].resolve()  # la carpeta de Jarvis

# Un solo ícono, gris: el acceso directo no prefiere a ninguno. El color (cian o rojo) lo toma la pantalla al abrir.
COLORES = {"asistente.ico": ((150, 155, 165), (205, 210, 218), (238, 240, 244))}

def dibujar_icono(nombre="asistente.ico"):
    """Reactor: anillos con brillo sobre fondo oscuro."""
    color, claro, centro = COLORES[nombre]
    t = 256
    img = Image.new("RGBA", (t, t), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((8, 8, t - 8, t - 8), fill=(10, 15, 26, 255), outline=(28, 42, 64, 255), width=6)
    brillo = Image.new("RGBA", (t, t), (0, 0, 0, 0))
    g = ImageDraw.Draw(brillo)
    g.ellipse((60, 60, t - 60, t - 60), fill=(*color, 160))
    img.alpha_composite(brillo.filter(ImageFilter.GaussianBlur(28)))
    d = ImageDraw.Draw(img)
    d.ellipse((40, 40, t - 40, t - 40), outline=(*color, 255), width=10)
    for i in range(10):  # segmentos del anillo exterior
        d.arc((58, 58, t - 58, t - 58), i * 36 + 4, i * 36 + 28, fill=(*claro, 255), width=14)
    d.ellipse((96, 96, t - 96, t - 96), fill=(*centro, 255), outline=(*color, 255), width=6)
    destino = CARPETA / "recursos" / nombre
    img.save(destino, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    return destino

def crear_acceso():
    shell = win32com.client.Dispatch("WScript.Shell")
    escritorio = Path(shell.SpecialFolders("Desktop"))
    for viejo in ("Jarvis.lnk", "Ultron.lnk"):  # antes había uno por asistente
        (escritorio / viejo).unlink(missing_ok=True)
    pythonw = Path(sys.executable).with_name("pythonw.exe")  # pythonw: sin ventana negra de consola
    acceso = shell.CreateShortcut(str(escritorio / "Asistente.lnk"))
    acceso.TargetPath = str(pythonw)
    acceso.Arguments = f'"{CARPETA / "jarvis_hud.py"}"'  # HUD de pantalla completa (app.py = ventana simple)
    acceso.WorkingDirectory = str(CARPETA)
    acceso.IconLocation = str(CARPETA / "recursos" / "asistente.ico")
    acceso.Description = "Asistente personal (J.A.R.V.I.S. o ULTRON: «modo Jarvis» / «modo Ultron»)"
    acceso.Save()
    return escritorio / "Asistente.lnk"

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for nombre in COLORES:
        print("Ícono creado:", dibujar_icono(nombre))
    print("Acceso directo creado:", crear_acceso())
