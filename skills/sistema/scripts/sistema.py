"""Controlar el PC: abrir programas, archivos y páginas, leer y escribir archivos de texto y ejecutar
comandos. Son las herramientas más poderosas de Jarvis, así que el CÓDIGO (no solo el prompt) pone
los límites: el modelo puede equivocarse o ser engañado por texto escondido en un Excel o un chat."""
import os
import re
import subprocess
from pathlib import Path

from skills import skill

def _confirmar_consola(accion):
    return input(f"⚠️  Jarvis quiere: {accion}\n¿Permitir? (s/n): ").lower() == "s"

confirmar_con = _confirmar_consola  # la app de escritorio lo cambia por una ventana de diálogo

def confirmar(accion):
    return confirmar_con(accion)

INICIO = Path(os.environ.get("APPDATA", "")) / "Microsoft/Windows/Start Menu/Programs/Startup"
JARVIS = Path(__file__).parents[3]
# Archivos que se ejecutan al abrirlos: escribirlos o abrirlos sin permiso = ejecutar código
EJECUTABLES = {".bat", ".cmd", ".ps1", ".psm1", ".vbs", ".vbe", ".js", ".jse", ".wsf", ".wsh", ".hta",
               ".exe", ".com", ".scr", ".msi", ".lnk", ".url", ".reg", ".py", ".pyw", ".dll", ".cpl", ".jar"}
# Programas que Jarvis abre sin preguntar (nombre de ejecutable que entiende Windows)
APPS = {"calc", "notepad", "chrome", "msedge", "excel", "winword", "powerpnt", "outlook", "explorer",
        "mspaint", "teams", "ms-teams", "onenote", "snippingtool", "taskmgr", "control", "ms-settings:"}
# Rutas que nunca se leen: contraseñas, cookies y llaves de otros programas
PROHIBIDAS = (".ssh", "login data", "cookies", "web data", "credentials", "\\appdata\\local\\microsoft\\credentials",
              ".perfil", ".ventana", "perfil-hud", "perfil-musica", "ntuser.dat", ".aws", ".git-credentials")

def _sospechoso(comando):
    """Señales de un comando que descarga o esconde código: se resaltan al pedir permiso."""
    return re.search(r"\b(iex|invoke-expression|iwr|invoke-webrequest|irm|invoke-restmethod|downloadstring|"
                     r"start-process|-enc|-encodedcommand|frombase64string|curl|wget|bitsadmin)\b",
                     comando, re.I)

@skill("Ejecuta un comando de PowerShell y devuelve su salida. Siempre le pide permiso al usuario.",
       {"comando": {"type": "string", "description": "Comando de PowerShell"}}, aviso="Ejecutando un comando", datos_externos=True)
def ejecutar_comando(comando):
    if len(comando) > 500 or "\n" in comando:
        return "No lo ejecuto: el comando es muy largo o tiene varias líneas. Pídele al usuario que lo revise."
    alerta = "  ⚠ OJO: descarga o ejecuta código" if _sospechoso(comando) else ""
    if not confirmar(f"ejecutar en PowerShell → {comando}{alerta}"):
        return "El usuario rechazó el comando."
    r = subprocess.run(["powershell", "-NoProfile", "-Command", comando],
                       capture_output=True, text=True, timeout=60)
    return (r.stdout + r.stderr)[:6000] or "(el comando no devolvió nada)"

def _prohibida(ruta):
    texto = str(ruta).lower()
    return any(p in texto for p in PROHIBIDAS)

@skill("Lee el contenido de un archivo de texto.",
       {"ruta": {"type": "string"}}, aviso="Leyendo un archivo", sensible=True, datos_externos=True)
def leer_archivo(ruta):
    ruta = Path(ruta).expanduser()
    if _prohibida(ruta):
        return "No lo leo: ese archivo guarda contraseñas, cookies o llaves de otros programas."
    if not ruta.is_file():
        return f"Error: no existe el archivo {ruta}."
    if ruta.stat().st_size > 2_000_000:
        return "Error: el archivo pesa más de 2 MB; no es un archivo de texto que pueda leer completo."
    return ruta.read_text(encoding="utf-8", errors="replace")[:10000]

@skill("Crea o sobrescribe un archivo de texto con el contenido dado. Siempre le pide permiso al usuario.",
       {"ruta": {"type": "string"}, "contenido": {"type": "string"}}, aviso="Escribiendo un archivo",
       sensible=True)
def escribir_archivo(ruta, contenido):
    ruta = Path(ruta).expanduser().resolve()
    if ruta.suffix.lower() in EJECUTABLES:
        return f"No lo escribo: los archivos {ruta.suffix} se ejecutan al abrirlos. Solo escribo texto."
    if INICIO.resolve() in ruta.parents or JARVIS.resolve() in ruta.parents:
        return "No escribo en el Inicio de Windows ni dentro de la carpeta de Jarvis."
    vista = contenido[:200].replace("\n", " ⏎ ") + ("…" if len(contenido) > 200 else "")
    accion = "sobrescribir" if ruta.exists() else "crear"
    if not confirmar(f"{accion} {ruta} con: «{vista}»"):
        return "El usuario no dio permiso para escribir el archivo."
    ruta.write_text(contenido, encoding="utf-8")
    return f"Archivo guardado en {ruta}"

@skill("Abre una aplicación, archivo o página web en Windows. Usa el nombre del "
       "ejecutable en inglés (calc, notepad, chrome, msedge, excel, winword, explorer, "
       "mspaint), una ruta de archivo o una URL.",
       {"nombre": {"type": "string", "description": "Ejecutable, ruta o URL"}}, aviso="Abriendo una aplicación",
       sensible=True)
def abrir_app(nombre):
    nombre = nombre.strip().strip("'\"")
    # el modelo a veces antepone el programa ("explorer.exe C:\…\x.pbix", "start x"): se abre el archivo
    nombre = re.sub(r"^(explorer(\.exe)?|start|open|abrir)\s+", "", nombre, flags=re.I).strip("'\"")
    conocida = nombre.lower() in APPS or re.fullmatch(r"https://[^\s'\"]+", nombre, re.I)
    archivo = Path(nombre).expanduser()
    if not conocida:
        if archivo.suffix.lower() in EJECUTABLES or not archivo.exists():
            if not confirmar(f"abrir → {nombre}  (no es una app conocida ni una página https)"):
                return "El usuario no dio permiso para abrirlo."
    try:
        os.startfile(nombre)  # sin PowerShell: el nombre va como dato, no se puede colar un comando
    except OSError as e:
        return f"Error: no se pudo abrir '{nombre}'. {e}"
    return f"Abierto: {nombre}"
