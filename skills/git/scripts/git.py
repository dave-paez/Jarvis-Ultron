"""Git y GitHub: ver el estado de un proyecto, guardar cambios (commit) y subirlo (push).
Subir es PUBLICAR: el código revisa que no vayan contraseñas ni datos personales, y nada se sube sin
que el usuario vea qué va y diga que sí (como los mensajes de Teams)."""
import os
import re
import shutil
import subprocess
from pathlib import Path

from skills import preguntar, skill

INICIO = Path(os.path.expanduser("~"))
DONDE_BUSCAR = [INICIO / "Downloads", INICIO / "Desktop", INICIO / "Documents",
                INICIO / "OneDrive - CARGA S.A.S" / "Documentos", INICIO / "OneDrive - CARGA S.A.S" / "Escritorio"]

# Archivos que nunca deben subirse: datos personales de Jarvis, llaves, perfiles de navegador
PRIVADOS = re.compile(r"(^|/)(memoria\.json|conversacion\.json|\.directorio\.json|\.conversaciones\.json|"
                      r"\.recordatorios\.json|jarvis\.log.*|personalidad\.txt|.*\.danado-.*|\.env(\..*)?|"
                      r".*\.pem|.*\.key|.*\.pfx|id_rsa.*|id_ed25519.*|\.ventana/.*|\.perfil/.*|datos/.*|"
                      r"credentials.*|.*\.kdbx)$", re.I)
SECRETOS = re.compile(r"(password|contrase[nñ]a|passwd|secret|api[_-]?key|token)\s*[:=]\s*['\"][^'\"\s]{6,}|"
                      r"-----BEGIN [A-Z ]*PRIVATE KEY|ghp_[A-Za-z0-9]{30,}|github_pat_\w{30,}|AKIA[0-9A-Z]{16}",
                      re.I)

GITIGNORE = """# Datos privados (en Jarvis todo vive en datos/): NUNCA se suben
datos/
memoria.json
conversacion.json
*.log
*.danado-*
*.tmp
# Llaves y configuración con contraseñas
.env
*.pem
*.key
# Python
__pycache__/
*.pyc
"""

def _carpeta(carpeta):
    """Ruta completa, o el nombre de un proyecto que se busca en Descargas, Escritorio y Documentos."""
    ruta = Path(carpeta).expanduser()
    if ruta.is_dir():
        return ruta.resolve()
    for base in DONDE_BUSCAR:
        if (base / carpeta).is_dir():
            return (base / carpeta).resolve()
    raise FileNotFoundError(f"no encontré la carpeta '{carpeta}' (busqué en Descargas, Escritorio y Documentos). "
                            "Pídele al usuario la ruta completa.")

def _git(carpeta, *args, timeout=60):
    """Ejecuta git con argumentos como lista (sin shell: nada se puede colar como comando)."""
    entorno = dict(os.environ, GIT_TERMINAL_PROMPT="0")  # nunca se queda esperando una contraseña en consola
    r = subprocess.run(["git", *args], cwd=carpeta, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=timeout, env=entorno, creationflags=subprocess.CREATE_NO_WINDOW)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip()[:400])
    return r.stdout.strip()

def _es_repo(carpeta):
    try:
        return _git(carpeta, "rev-parse", "--is-inside-work-tree") == "true"
    except RuntimeError:
        return False

def _problemas(carpeta, archivos):
    """Archivos privados o con contraseñas/llaves entre los que se van a guardar o subir."""
    malos = []
    for nombre in archivos:
        if PRIVADOS.search(nombre.replace("\\", "/")):
            malos.append(f"{nombre} (datos privados)")
            continue
        ruta = carpeta / nombre
        try:
            if ruta.is_file() and ruta.stat().st_size < 1_000_000 and SECRETOS.search(
                    ruta.read_text(encoding="utf-8", errors="ignore")):
                malos.append(f"{nombre} (parece tener una contraseña o llave)")
        except OSError:
            pass
    return malos

@skill("Muestra el estado de un proyecto con Git: rama, si está conectado a GitHub, archivos cambiados "
       "y últimos commits. Úsala antes de guardar o subir cambios.",
       {"carpeta": {"type": "string", "description": "Ruta del proyecto o su nombre, ej: 'Jarvis'"}},
       aviso="Revisando el proyecto")
def estado_git(carpeta):
    carpeta = _carpeta(carpeta)
    if not _es_repo(carpeta):
        return f"{carpeta} todavía no usa Git. Se puede empezar con iniciar_git."
    rama = _git(carpeta, "branch", "--show-current") or "(sin rama)"
    remoto = _git(carpeta, "remote", "get-url", "origin") if "origin" in _git(carpeta, "remote") else ""
    cambios = _git(carpeta, "status", "--short").splitlines()
    try:
        commits = _git(carpeta, "log", "--oneline", "-3")
    except RuntimeError:
        commits = "(todavía no hay commits)"
    return (f"Proyecto: {carpeta}\nRama: {rama}\nGitHub: {remoto or 'no conectado'}\n"
            f"Archivos cambiados: {len(cambios)}\n" + "\n".join(cambios[:15]) +
            ("\n…" if len(cambios) > 15 else "") + f"\nÚltimos commits:\n{commits}")

@skill("Empieza a usar Git en una carpeta (git init) y crea un .gitignore que protege datos personales.",
       {"carpeta": {"type": "string", "description": "Ruta del proyecto o su nombre"}},
       aviso="Preparando Git", sensible=True)
def iniciar_git(carpeta):
    carpeta = _carpeta(carpeta)
    if _es_repo(carpeta):
        return f"{carpeta} ya usa Git."
    _git(carpeta, "init", "-b", "main")
    ignorar = carpeta / ".gitignore"
    if not ignorar.exists():
        ignorar.write_text(GITIGNORE, encoding="utf-8")
    return f"Git listo en {carpeta}, rama main, con un .gitignore que deja fuera los datos personales."

@skill("Guarda los cambios de un proyecto en Git (commit). Revisa que no vayan contraseñas ni datos privados.",
       {"carpeta": {"type": "string", "description": "Ruta del proyecto o su nombre"},
        "mensaje": {"type": "string", "description": "Qué se cambió, en una frase. Ej: 'Agrega recordatorios'"}},
       aviso="Guardando los cambios", sensible=True)
def guardar_cambios_git(carpeta, mensaje):
    carpeta = _carpeta(carpeta)
    if not _es_repo(carpeta):
        return f"{carpeta} todavía no usa Git: primero iniciar_git."
    _git(carpeta, "add", "-A")
    archivos = _git(carpeta, "diff", "--cached", "--name-only").splitlines()
    if not archivos:
        return "No hay cambios que guardar."
    if malos := _problemas(carpeta, archivos):
        _git(carpeta, "reset", "-q")  # se deshace el 'add': nada queda preparado
        return ("No guardé nada: estos archivos no deben ir en Git:\n- " + "\n- ".join(malos) +
                "\nAgréguelos al .gitignore o quite la contraseña del archivo.")
    _git(carpeta, "commit", "-q", "-m", mensaje.strip() or "Actualización")
    return f"Cambios guardados ({len(archivos)} archivos): «{mensaje.strip()}». Aún no están en GitHub."

def _es_direccion(texto):
    """Dirección de un repositorio: https://…, git@…:…, o una carpeta local (repositorios de prueba).
    Nunca algo que empiece con '-' (git lo tomaría como una opción)."""
    t = (texto or "").strip()
    if re.fullmatch(r"https://[\w.-]+/[\w.~/-]+?(\.git)?/?", t) or re.fullmatch(r"git@[\w.-]+:[\w.~/-]+(\.git)?", t):
        return True
    return bool(t) and not t.startswith("-") and Path(t).is_dir()

def _visibilidad(direccion):
    """'pública', 'privada o no existe' o '' (no se pudo saber). Solo para github.com, sin iniciar sesión:
    si la página del repositorio abre sin cuenta, es pública."""
    m = re.match(r"https://github\.com/([\w.-]+)/([\w.-]+?)(\.git)?/?$", direccion)
    if not m:
        return ""
    import urllib.error
    import urllib.request
    try:
        urllib.request.urlopen(urllib.request.Request(f"https://github.com/{m[1]}/{m[2]}", method="HEAD"), timeout=8)
        return "pública"
    except urllib.error.HTTPError as e:
        return "privada o no existe" if e.code == 404 else ""
    except OSError:
        return ""

def _por_guardar(carpeta, es_repo):
    """Archivos que se guardarían en el próximo commit, SIN tocar la carpeta (si aún no usa Git, se mira con
    un repositorio temporal aparte que respeta su .gitignore, o el que Jarvis le pondría)."""
    if es_repo:
        return [l[3:].strip('"') for l in _git(carpeta, "status", "--porcelain", "-uall").splitlines()
                if not l.startswith(" D") and not l.startswith("D ")]
    import tempfile
    with tempfile.TemporaryDirectory() as temporal:
        _git(carpeta, "--git-dir", str(Path(temporal) / "git"), "init", "-q")
        ignorar = Path(temporal) / "ignorar"
        ignorar.write_text(GITIGNORE if not (carpeta / ".gitignore").exists() else "", encoding="utf-8")
        salida = _git(carpeta, "--git-dir", str(Path(temporal) / "git"), "--work-tree", str(carpeta),
                      "ls-files", "--others", "--exclude-standard", f"--exclude-from={ignorar}")
    return salida.splitlines() + ([] if (carpeta / ".gitignore").exists() else [".gitignore"])

@skill("Sube una carpeta o proyecto a GitHub, todo en un paso: si hace falta empieza a usar Git, guarda los "
       "cambios pendientes, la conecta al repositorio y sube. Úsala para 'sube esta carpeta a este repositorio "
       "(dirección)'. Le muestra al usuario el plan y solo lo hace si dice que sí.",
       {"carpeta": {"type": "string", "description": "Ruta de la carpeta o nombre del proyecto"},
        "repositorio": {"type": "string", "description": "Opcional: dirección del repositorio, ej. "
                        "https://github.com/usuario/proyecto (si no se da, usa al que ya está conectado)"},
        "mensaje": {"type": "string", "description": "Opcional: qué se cambió, para guardar los cambios pendientes"}},
       opcionales=("repositorio", "mensaje"), aviso="Preparando la subida a GitHub", sensible=True)
def subir_a_github(carpeta, repositorio="", mensaje=""):
    carpeta = _carpeta(carpeta)
    repositorio = (repositorio or "").strip()
    es_repo = _es_repo(carpeta)
    origen = ""
    if es_repo and "origin" in _git(carpeta, "remote").split():
        origen = _git(carpeta, "remote", "get-url", "origin")
    if repositorio and not _es_direccion(repositorio):
        if not origen and shutil.which("gh"):  # un nombre (no una dirección): crear repositorio nuevo
            return _crear_con_gh(carpeta, repositorio)
        return (f"'{repositorio}' no es la dirección de un repositorio. Pídele al usuario la dirección completa, "
                "ej. https://github.com/usuario/proyecto (la copia con el botón verde 'Code' en GitHub).")
    destino = repositorio or origen
    if not destino:
        return ("La carpeta no está conectada a ningún repositorio. Pídele al usuario la dirección del repositorio "
                "en GitHub (ej. https://github.com/usuario/proyecto). Si aún no existe, que lo cree vacío en github.com.")

    archivos = _por_guardar(carpeta, es_repo)
    if malos := _problemas(carpeta, archivos):
        return ("No lo subo: hay archivos que no deben publicarse:\n- " + "\n- ".join(malos) +
                "\nQue los agregue al .gitignore (o quite la contraseña del archivo) y lo intentamos de nuevo.")
    rama = (_git(carpeta, "branch", "--show-current") if es_repo else "") or "main"
    mensaje = (mensaje or "").strip() or ("Primera versión" if not es_repo else "Actualización")
    if es_repo and not archivos and destino == origen:
        try:  # según la última subida, ¿hay commits que GitHub no tenga?
            if _git(carpeta, "rev-list", "--count", f"origin/{rama}..HEAD") == "0":
                return f"GitHub ya tiene todo lo de la rama {rama}. No hay nada nuevo que subir."
        except RuntimeError:
            pass  # la rama nunca se ha subido: se sigue

    pasos = []
    if not es_repo:
        pasos.append("Empezar a usar Git en la carpeta (con un .gitignore que deja fuera datos privados y llaves)")
    if archivos:
        pasos.append(f"Guardar {len(archivos)} archivo(s) con el mensaje «{mensaje}»")
    if destino != origen:
        pasos.append(f"Conectar la carpeta a {destino}" + (f" (antes: {origen})" if origen else ""))
    pasos.append(f"Subir la rama {rama}")
    visible = _visibilidad(destino)
    avisos = {"pública": "\n⚠ Ese repositorio es PÚBLICO: cualquier persona podrá ver estos archivos.",
              "privada o no existe": "\n🔒 El repositorio es privado (o aún no existe en GitHub: créelo vacío primero)."}
    muestra = ", ".join(archivos[:6]) + ("…" if len(archivos) > 6 else "")

    def subir():
        if not _es_repo(carpeta):
            _git(carpeta, "init", "-q", "-b", "main")
            if not (carpeta / ".gitignore").exists():
                (carpeta / ".gitignore").write_text(GITIGNORE, encoding="utf-8")
        if _git(carpeta, "status", "--porcelain"):
            _git(carpeta, "add", "-A")
            preparados = _git(carpeta, "diff", "--cached", "--name-only").splitlines()
            if malos := _problemas(carpeta, preparados):  # se revisa otra vez: pudo cambiar mientras respondía
                _git(carpeta, "reset", "-q")
                return "No subí nada: aparecieron archivos privados:\n- " + "\n- ".join(malos)
            _git(carpeta, "commit", "-q", "-m", mensaje)
        if "origin" in _git(carpeta, "remote").split():
            _git(carpeta, "remote", "set-url", "origin", destino)
        else:
            _git(carpeta, "remote", "add", "origin", destino)
        try:
            _git(carpeta, "push", "-u", "origin", rama, timeout=300)
        except RuntimeError as e:
            texto = str(e)
            if re.search(r"rejected|fetch first|non-fast-forward", texto, re.I):
                return ("No lo subí, señor: el repositorio en GitHub ya tiene archivos que esta carpeta no tiene "
                        "(por ejemplo un README creado en la página). Lo más simple es crear el repositorio VACÍO "
                        "(sin README ni licencia) y volver a intentarlo. Sus archivos quedaron guardados aquí.")
            if re.search(r"authentication|could not read username|403|denied", texto, re.I):
                return ("No lo subí: GitHub no aceptó la cuenta. Cuando aparezca la ventana de GitHub, inicie sesión "
                        "usted con una cuenta que tenga permiso en ese repositorio, y vuelva a intentarlo.")
            if re.search(r"not found|does not exist", texto, re.I):
                return f"No lo subí: no encontré el repositorio {destino}. Revise la dirección o créelo en GitHub."
            raise
        return f"Listo, señor: subí la carpeta {carpeta.name} a {destino} (rama {rama})."

    preguntar(f"Voy a subir {carpeta} a {destino}:\n" + "\n".join(f"{i}. {p}" for i, p in enumerate(pasos, 1)) +
              (f"\nArchivos: {muestra}" if archivos else "") + avisos.get(visible, "") +
              "\nLa primera vez, GitHub le pedirá iniciar sesión en una ventana: hágalo usted."
              "\n\n¿Lo subo, señor?", al_si=subir, al_no=lambda: "Entendido, señor. No subí nada.")
    return "Se le mostró al usuario el plan de la subida y se le preguntó si continuar."

def _crear_con_gh(carpeta, nombre):
    """Crear un repositorio PRIVADO nuevo con la herramienta 'gh' (si el usuario la instaló e inició sesión)."""
    nombre = re.sub(r"[^\w.-]", "-", nombre).strip("-")
    if not _es_repo(carpeta):
        return "Primero hay que guardar la carpeta en Git: usa subir_a_github con la dirección de un repositorio."
    archivos = _git(carpeta, "ls-files").splitlines()
    if malos := _problemas(carpeta, archivos):
        return "No lo subo: hay archivos que no deben publicarse:\n- " + "\n- ".join(malos)

    def crear():
        r = subprocess.run(["gh", "repo", "create", nombre, "--private", "--source", str(carpeta), "--push"],
                           capture_output=True, text=True, timeout=180, creationflags=subprocess.CREATE_NO_WINDOW)
        if r.returncode != 0:
            raise RuntimeError((r.stderr or r.stdout).strip()[:400])
        return f"Listo, señor: creé el repositorio PRIVADO «{nombre}» en GitHub y subí el proyecto."
    preguntar(f"Voy a crear en GitHub un repositorio PRIVADO llamado «{nombre}» y subir {len(archivos)} archivos de "
              f"{carpeta}.\n\n¿Lo subo, señor?", al_si=crear, al_no=lambda: "Entendido, señor. No subí nada.")
    return "Se le mostró al usuario qué se va a subir y se le preguntó si continuar."
