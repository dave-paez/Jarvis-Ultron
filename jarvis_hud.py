"""Jarvis HUD: interfaz de pantalla completa (HTML en una ventana de Edge) + servidor local.
Ábrelo con el acceso directo del Escritorio o con:  pythonw jarvis_hud.py"""
import ctypes
import json
import os
import secrets
import subprocess
import sys
import threading
import time
import webbrowser
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

CARPETA = Path(__file__).parent.resolve()
os.chdir(CARPETA)

import ollama  # noqa: E402
import psutil  # noqa: E402
from nucleo import brain  # noqa: E402
from nucleo import identidad  # noqa: E402
from nucleo.saludos import responder_llamado  # noqa: E402
from nucleo.ventana import Ventana  # noqa: E402
from skills import PAQUETES, SKILLS, segundo_plano  # noqa: E402
from skills.agenda.scripts import agenda  # noqa: E402
from skills.clima.scripts import clima  # noqa: E402
from skills.excel.scripts.excel import CARPETAS  # noqa: E402
from skills.memoria.scripts.memoria import cargar as cargar_memoria  # noqa: E402
from skills.musica.scripts import musica  # noqa: E402
from skills.recordatorios.scripts import recordatorios  # noqa: E402
from skills.sistema.scripts import sistema  # noqa: E402

PUERTO = 8765
TOKEN = secrets.token_urlsafe(16)  # clave secreta de esta sesión: sin ella la API no responde
HOSTS = {f"127.0.0.1:{PUERTO}", f"localhost:{PUERTO}"}
PERFIL = CARPETA / "datos" / "perfil-hud"
hud = Ventana(PERFIL, PUERTO)  # pantalla completa ↔ chat mini al cambiar de ventana
EDGE = [Path(os.environ.get("ProgramFiles(x86)", "")) / "Microsoft/Edge/Application/msedge.exe",
        Path(os.environ.get("ProgramFiles", "")) / "Microsoft/Edge/Application/msedge.exe"]

# ---------- estado compartido entre el chat y la pantalla ----------

candado = threading.Lock()
estado = {"ocupado": False, "aviso": "", "mensajes": [], "confirmacion": None, "listo": False}

def _mensaje(tipo, texto):
    if tipo != "usted":
        texto = identidad.adaptar(texto)  # "señor" → "humano" con Ultron (nunca lo que va entre comillas)
    with candado:
        estado["mensajes"].append({"tipo": tipo, "texto": texto, "hora": f"{datetime.now():%H:%M}"})

def _aviso(texto):
    """brain avisa '🔧 Usando skill: nombre {...}': lo mostramos como paso dentro del chat."""
    nombre = texto.split("skill: ")[-1].split(" ")[0]
    amigable = SKILLS[nombre]["aviso"] if nombre in SKILLS else "Trabajando"
    if nombre == "fijar_ubicacion":
        cache.pop("clima", None)  # el panel de clima pedirá la nueva ubicación al terminar
    with candado:
        estado["aviso"] = amigable
    _mensaje("herramienta", amigable)

def _confirmar(accion):
    """Lo llama una skill (desde el hilo de Jarvis): la pantalla muestra Sí/No y esperamos."""
    pedido = {"id": secrets.token_hex(4), "accion": accion, "ok": False, "listo": threading.Event()}
    with candado:
        estado["confirmacion"] = pedido
    pedido["listo"].wait(timeout=300)
    with candado:
        estado["confirmacion"] = None
    return pedido["ok"]

brain.aviso = _aviso
sistema.confirmar_con = _confirmar

def _pensar(texto):
    try:
        _mensaje("jarvis", brain.pensar(texto))
    except Exception as e:
        _mensaje("error", f"Algo falló, señor: {e}")
    finally:
        with candado:
            estado["ocupado"], estado["aviso"] = False, ""

def _precalentar():
    try:
        brain.precalentar()
    except Exception as e:
        _mensaje("error", f"No pude conectar con Ollama. ¿Está abierto? ({e})")
    with candado:
        estado["listo"] = True
    try:  # la lista de reportes de Power BI recorre OneDrive: mejor ahora que en la primera pregunta
        from skills.powerbi.scripts import archivos
        archivos.reportes()
    except Exception:
        pass

# ---------- datos de los paneles (con caché: Outlook y buscar archivos son lentos) ----------

cache = {}

def _cacheado(clave, segundos, funcion):
    ahora = time.time()
    if clave not in cache or ahora - cache[clave][0] > segundos:
        cache[clave] = (ahora, funcion())
    return cache[clave][1]

def _agenda():
    hoy = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    try:
        eventos = agenda._eventos(hoy, hoy + timedelta(days=7))
    except Exception as e:
        return {"error": str(e), "eventos": []}
    cruzan = {id(e) for par in agenda._cruces(eventos) for e in par[:2]}
    return {"error": None, "eventos": [{
        "fecha": f"{e['inicio']:%Y-%m-%d}", "inicio": f"{e['inicio']:%H:%M}", "fin": f"{e['fin']:%H:%M}",
        "duracion": agenda._duracion(e["inicio"], e["fin"]), "asunto": e["asunto"],
        "teams": e["teams"], "organizador": e["organizador"], "todo_el_dia": e["todo_el_dia"],
        "pendiente": e.get("estado") == "sin responder",
        "cruce": id(e) in cruzan} for e in eventos]}

def _excel_recientes():
    hallados = {f for c in CARPETAS if c.exists() for patron in ("*.xlsx", "*.xls", "*.csv")
                for f in c.rglob(patron) if f.is_file() and not f.name.startswith("~$")}
    recientes = sorted(hallados, key=lambda f: f.stat().st_mtime, reverse=True)[:6]
    return [{"nombre": f.name, "ruta": str(f),
             "fecha": f"{datetime.fromtimestamp(f.stat().st_mtime):%d/%m %H:%M}"} for f in recientes]

def _modelo_cargado():
    try:
        return any(m.model.startswith(brain.MODEL) for m in ollama.ps().models)
    except Exception:
        return False

def _panel():
    return {
        "cpu": psutil.cpu_percent(interval=None), "ram": psutil.virtual_memory().percent,
        "modelo": brain.MODEL, "modelo_cargado": _cacheado("modelo", 10, _modelo_cargado),
        # recorrer todos los procesos del PC compite con el modelo por el procesador: cada 15 s basta
        "outlook": _cacheado("outlook", 15, lambda: any(p.info["name"] and p.info["name"].lower() == "outlook.exe"
                                                        for p in psutil.process_iter(["name"]))),
        "memoria": cargar_memoria(),
        "musica": _cacheado("musica", 8, musica.ahora_sonando),
        "skills": [{"nombre": p["nombre"], "descripcion": p["descripcion"],
                    "herramientas": p["herramientas"]} for p in PAQUETES.values()],
        "excel": _cacheado("excel", 300, _excel_recientes),
    }

# ---------- servidor ----------

class Manejador(BaseHTTPRequestHandler):
    def log_message(self, *args):  # sin registros en consola
        pass

    def _responder(self, codigo, datos, tipo="application/json; charset=utf-8"):
        cuerpo = datos if isinstance(datos, bytes) else json.dumps(datos, ensure_ascii=False).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(cuerpo)

    def _permitido(self, api):
        if self.headers.get("Host") not in HOSTS:  # evita que otra web se haga pasar por localhost
            return False
        return not api or secrets.compare_digest(self.headers.get("X-Token", ""), TOKEN)

    def do_GET(self):
        ruta = self.path.split("?")[0]
        if not self._permitido(ruta.startswith("/api/")):
            return self._responder(403, {"error": "prohibido"})
        if ruta == "/":
            pagina = identidad.pagina((CARPETA / "web" / "index.html").read_text(encoding="utf-8"))
            return self._responder(200, pagina.encode("utf-8"),
                                   "text/html; charset=utf-8")
        if ruta == "/favicon.ico":  # ícono de la ventana en la barra de tareas (el reactor ARC)
            # gris para los dos asistentes (el color lo pone la pantalla); si aún no existe, el cian de antes
            icono = next(i for i in (CARPETA / "recursos" / "asistente.ico", CARPETA / "recursos" / "jarvis.ico") if i.exists())
            return self._responder(200, icono.read_bytes(), "image/x-icon")
        if ruta == "/api/progreso":
            with candado:
                pedido = estado["confirmacion"]
                datos = {"ocupado": estado["ocupado"], "aviso": estado["aviso"],
                         "listo": estado["listo"], "mensajes": estado["mensajes"],
                         "confirmacion": pedido and {"id": pedido["id"], "accion": pedido["accion"]},
                         # "modo Ultron" / "modo Jarvis": la página lo nota aquí y hace la transición
                         "asistente": {k: identidad.perfil()[k] for k in ("nombre", "corto", "subtitulo")}}
                estado["mensajes"] = []
            return self._responder(200, datos)
        if ruta == "/api/panel":
            return self._responder(200, _panel())
        if ruta == "/api/clima":
            def _clima():
                try:
                    return clima.datos_ahora()
                except Exception as e:
                    return {"error": str(e)}
            return self._responder(200, _cacheado("clima", 300, _clima))  # cada 5 min
        if ruta == "/api/agenda":
            if "refrescar" in self.path:
                cache.pop("agenda", None)
            return self._responder(200, _cacheado("agenda", 60, _agenda))
        self._responder(404, {"error": "no existe"})

    def do_POST(self):
        if not self._permitido(True):
            return self._responder(403, {"error": "prohibido"})
        largo = int(self.headers.get("Content-Length", 0))
        datos = json.loads(self.rfile.read(largo) or b"{}")
        if self.path == "/api/chat":
            texto = str(datos.get("texto", "")).strip()
            with candado:
                if estado["ocupado"] or not texto:
                    return self._responder(409, {"error": "ocupado"})
                estado["ocupado"] = True
            if llamado := responder_llamado(texto):  # "¿estás despierto?" → al instante
                _mensaje("jarvis", llamado)
                with candado:
                    estado["ocupado"] = False
            else:
                threading.Thread(target=_pensar, args=(texto,), daemon=True).start()
            return self._responder(200, {"ok": True})
        if self.path == "/api/confirmar":
            with candado:
                pedido = estado["confirmacion"]
            if pedido and pedido["id"] == datos.get("id"):
                pedido["ok"] = bool(datos.get("ok"))
                pedido["listo"].set()
            return self._responder(200, {"ok": True})
        if self.path == "/api/musica":  # botones ⏮ ⏸ ⏭ ⏹ del panel de música
            accion = datos.get("accion")
            if accion in (*musica.ACCIONES, "detener"):
                musica.control_musica(accion)
                time.sleep(0.4)  # que el reproductor alcance a cambiar antes de leer su estado
            return self._responder(200, {"musica": musica.ahora_sonando()})
        if self.path == "/api/ventana":  # "mini" al irse a otra ventana; "completa" con el botón ⤢
            modo = datos.get("modo")
            if modo == "mini" and segundo_plano.ocupado():
                # Jarvis está leyendo Teams u Outlook: esa ventana se puso al frente, pero no fue el usuario
                # quien cambió de ventana. Jarvis vuelve al frente solo al terminar.
                return self._responder(200, {"ok": False, "error": "trabajando en segundo plano"})
            try:
                if modo == "mini":
                    hud.achicar()
                elif modo == "completa":
                    hud.agrandar()
            except Exception as e:  # Edge no respondió: el HUD sigue como estaba, nada más
                return self._responder(200, {"ok": False, "error": str(e)})
            return self._responder(200, {"ok": True})
        if self.path == "/api/salir":
            self._responder(200, {"ok": True})
            threading.Thread(target=cerrar, daemon=True).start()
            return None
        self._responder(404, {"error": "no existe"})

# ---------- arranque ----------

servidor = None
ventana = None

def cerrar():
    time.sleep(0.3)
    musica._cerrar()  # la música suena en una ventana oculta: se apaga con Jarvis
    if ventana and ventana.poll() is None:
        ventana.terminate()
    servidor.shutdown()

def main():
    global servidor, ventana
    try:
        servidor = ThreadingHTTPServer(("127.0.0.1", PUERTO), Manejador)
    except OSError:
        nombre = identidad.perfil()["nombre"]
        ctypes.windll.user32.MessageBoxW(0, f"{nombre} ya está abierto.", nombre, 0x40)
        return
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    threading.Thread(target=_precalentar, daemon=True).start()
    recordatorios.iniciar(lambda texto: _mensaje("jarvis", texto))  # "⏰ Señor, le recuerdo…" en el chat
    agenda.iniciar_aviso_invitaciones(lambda texto: _mensaje("jarvis", texto))  # "📨 Le llegaron invitaciones…"
    agenda.mantener_outlook()  # Outlook abierto y conectado: si no, se cierra solo y Jarvis lee un calendario viejo

    url = f"http://127.0.0.1:{PUERTO}/#{TOKEN}"  # la clave va tras '#': no viaja en las peticiones
    edge = next((p for p in EDGE if p.exists()), None)
    if edge:
        hud.preparar()
        ventana = subprocess.Popen([str(edge), f"--app={url}", "--start-fullscreen", f"--user-data-dir={PERFIL}",
                                    *hud.argumentos(), "--no-first-run", "--disable-features=Translate"])
        ventana.wait()  # cuando se cierra la ventana, se apaga Jarvis
        musica._cerrar()
        servidor.shutdown()
    else:
        webbrowser.open(url)
        threading.Event().wait()

if __name__ == "__main__":
    if sys.stdout:
        sys.stdout.reconfigure(encoding="utf-8")
    main()
