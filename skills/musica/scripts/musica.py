import difflib
import json
import os
import re
import subprocess
import threading
import time
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

import psutil
import truststore
import websocket

from skills import DATOS, skill

truststore.inject_into_ssl()  # red de la empresa (inspección SSL)

EDGE = [Path(os.environ.get("ProgramFiles(x86)", "")) / "Microsoft/Edge/Application/msedge.exe",
        Path(os.environ.get("ProgramFiles", "")) / "Microsoft/Edge/Application/msedge.exe"]
PERFIL = DATOS / "perfil-musica"  # perfil de Edge solo para la música: se cierra sin tocar nada más
PUERTO = 9223              # control remoto de esa ventana (solo desde este PC)
NAVEGADOR = {"User-Agent": "Mozilla/5.0", "Accept-Language": "es"}

def _descargar(url):
    peticion = urllib.request.Request(url, headers=NAVEGADOR)
    return urllib.request.urlopen(peticion, timeout=10).read().decode("utf-8")

VACIAS = {"de", "del", "la", "el", "los", "las", "y", "a", "en", "pon", "ponme", "reproduce",
          "cancion", "musica", "tema", "video", "oficial", "official", "the", "by"}

def _palabras(texto):
    texto = unicodedata.normalize("NFD", texto.lower())
    texto = "".join(c for c in texto if unicodedata.category(c) != "Mn")
    return [p for p in re.findall(r"[a-z0-9]+", texto) if p not in VACIAS]

def _parecido(busqueda, titulo):
    """0 a 1: cuánto se parece el resultado a lo pedido, tolerando errores ('blackend de metalica'
    ≈ 'Blackened · Metallica', pero no ≈ 'Fade to Black · Metallica')."""
    pedidas, tiene = _palabras(busqueda), _palabras(titulo)
    if not pedidas or not tiene:
        return 0
    return sum(max(difflib.SequenceMatcher(None, p, t).ratio() for t in tiene) for p in pedidas) / len(pedidas)

def _videos(nodo):
    """Recorre los datos de la página de resultados y saca cada video: (id, título, canal)."""
    if isinstance(nodo, dict):
        v = nodo.get("videoRenderer")
        if v and "videoId" in v:
            texto = lambda c: "".join(r.get("text", "") for r in v.get(c, {}).get("runs", []))
            yield v["videoId"], texto("title"), texto("ownerText")
        for hijo in nodo.values():
            yield from _videos(hijo)
    elif isinstance(nodo, list):
        for hijo in nodo:
            yield from _videos(hijo)

def _buscar(busqueda):
    """El video de YouTube que mejor coincide con la búsqueda → (id, título). Sin API ni cuenta.
    YouTube no siempre ordena igual (sobre todo con errores de escritura), así que entre los
    primeros resultados se elige el de título más parecido a lo pedido, no ciegamente el primero."""
    html = _descargar("https://www.youtube.com/results?search_query=" + urllib.parse.quote(busqueda))
    datos = re.search(r"var ytInitialData = (\{.*?\});</script>", html)
    candidatos = list(dict.fromkeys(_videos(json.loads(datos.group(1)))))[:8] if datos else []
    if candidatos:
        # el más parecido; a igual parecido, el que YouTube puso más arriba
        mejor = max(enumerate(candidatos),
                    key=lambda c: _parecido(busqueda, f"{c[1][1]} {c[1][2]}") - c[0] * 0.01)[1]
        return mejor[0], mejor[1]
    ids = re.findall(r'"videoId":"([\w-]{11})"', html)  # por si YouTube cambia el formato
    if not ids:
        raise LookupError(f"No encontré nada en YouTube para '{busqueda}'.")
    return ids[0], busqueda

def _procesos():
    """Las ventanas de Edge de la música (las del HUD y las del usuario no se tocan)."""
    for p in psutil.process_iter(["name", "cmdline"]):
        try:
            if p.info["name"] == "msedge.exe" and str(PERFIL) in " ".join(p.info["cmdline"] or []):
                yield p
        except psutil.Error:
            pass

def _cerrar():
    procesos = list(_procesos())
    for p in procesos:
        try:
            p.terminate()
        except psutil.Error:
            pass
    psutil.wait_procs(procesos, timeout=5)
    return bool(procesos)

def _cdp(*ordenes):
    """Envía órdenes (método, parámetros) a la página de YouTube de la ventana oculta.
    Devuelve el resultado de la última."""
    paginas = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PUERTO}/json", timeout=3))
    pagina = next(p for p in paginas if p["type"] == "page" and "youtube.com" in p["url"])
    ws = websocket.create_connection(pagina["webSocketDebuggerUrl"], suppress_origin=True, timeout=5)
    try:
        for i, (metodo, params) in enumerate(ordenes, 1):
            ws.send(json.dumps({"id": i, "method": metodo, "params": params}))
            while (r := json.loads(ws.recv())).get("id") != i:
                pass
        return r.get("result", {})
    finally:
        ws.close()

def _js(codigo):
    """Ejecuta JavaScript en la página de YouTube y devuelve el resultado."""
    r = _cdp(("Runtime.evaluate", {"expression": codigo, "returnByValue": True}))
    return r["result"].get("value")

# El reproductor de la página de YouTube (#movie_player) trae su propio control
ESTADO = """(() => { const p = document.getElementById('movie_player');
  if (!p || !p.getPlayerState) return null;
  return { titulo: p.getVideoData().title, pausado: p.getPlayerState() === 2,
           anuncio: p.classList.contains('ad-showing'), volumen: p.getVolume() }; })()"""

# Anuncios, parte 1: mientras suena uno, se silencia. Queda corriendo dentro de la página.
SILENCIAR_ANUNCIOS = """(() => { if (window.jarvisAnuncios) return;
  window.jarvisAnuncios = setInterval(() => {
    const p = document.getElementById('movie_player'), v = document.querySelector('video');
    if (!p || !v) return;
    if (p.classList.contains('ad-showing')) {
      if (!v.muted) { v.muted = true; window.jarvisSilencio = true; }
    } else if (window.jarvisSilencio) { v.muted = false; window.jarvisSilencio = false; }
  }, 400); })()"""

# Parte 2: cuando aparece el botón "Omitir", se pulsa (lo mismo que haría el usuario). Tiene que
# ser un clic real del mouse: YouTube ignora los clics hechos con código dentro de la página.
BOTON_OMITIR = """(() => { const b = document.querySelector(
    '.ytp-skip-ad-button, .ytp-ad-skip-button, .ytp-ad-skip-button-modern');
  const r = b?.getBoundingClientRect();
  return r && r.width && getComputedStyle(b).visibility !== 'hidden'
    ? [r.x + r.width / 2, r.y + r.height / 2] : null; })()"""

_vigilante = None

def _vigilar_anuncios():
    """Mientras haya música: silencia los anuncios y pulsa "Omitir" en cuanto se puede."""
    fallos = 0
    while fallos < 10:  # ~10 s sin poder hablarle a YouTube = ya no hay música (cambiar de canción no lo corta)
        try:
            _js(SILENCIAR_ANUNCIOS)  # por si la página se recargó
            if punto := _js(BOTON_OMITIR):
                x, y = punto
                clic = {"x": x, "y": y, "button": "left", "clickCount": 1}
                _cdp(("Input.dispatchMouseEvent", {"type": "mousePressed", **clic}),
                     ("Input.dispatchMouseEvent", {"type": "mouseReleased", **clic}))
            fallos = 0
        except Exception:
            fallos += 1  # todavía cargando, o se cerró
        time.sleep(1)

def ahora_sonando():
    """{'titulo', 'pausado', 'anuncio', 'volumen'} o None si no hay música."""
    if not any(_procesos()):
        return None
    try:
        return _js(ESTADO) or {"titulo": "Cargando…", "pausado": False}
    except Exception:
        return {"titulo": "Cargando…", "pausado": False}

@skill("Busca una canción, artista, género o playlist en YouTube y la pone a sonar "
       "(por internet, sin descargar). Luego siguen canciones parecidas.",
       {"busqueda": {"type": "string", "description": "Lo que pidió el usuario, ej: 'salsa para trabajar'"}},
       aviso="Poniendo música", datos_externos=True)
def poner_musica(busqueda):
    edge = next((e for e in EDGE if e.exists()), None)
    if not edge:
        return "Error: no encontré Microsoft Edge para reproducir la música."
    video, titulo = _buscar(busqueda)
    # La página normal de YouTube (no un reproductor incrustado): así suenan también los videos
    # oficiales, que YouTube bloquea fuera de su sitio. list=RD… = mix: luego siguen parecidas.
    return _reproducir(edge, f"https://www.youtube.com/watch?v={video}&list=RD{video}", titulo)

def _reproducir(edge, url, titulo):
    """Abre la ventana oculta de la música con esa dirección de YouTube y espera a que suene."""
    _cerrar()  # una sola música a la vez
    subprocess.Popen([str(edge), f"--user-data-dir={PERFIL}", f"--app={url}",
                      f"--remote-debugging-port={PUERTO}",
                      "--autoplay-policy=no-user-gesture-required",  # que suene sin hacer clic
                      "--window-position=-32000,-32000", "--window-size=520,360",  # fuera de la vista
                      # sin esto, Edge congela las ventanas que no se ven y el video no avanza
                      "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding",
                      "--disable-background-media-suspend",
                      "--disable-features=Translate,CalculateNativeWinOcclusion",
                      "--no-first-run", "--no-default-browser-check"])
    global _vigilante
    if not (_vigilante and _vigilante.is_alive()):  # uno solo, aunque se cambie de canción
        _vigilante = threading.Thread(target=_vigilar_anuncios, daemon=True)
        _vigilante.start()
    for _ in range(30):  # espera a que arranque para decir el título real
        time.sleep(0.5)
        estado = ahora_sonando()
        if estado and estado["titulo"] != "Cargando…":
            return f"Sonando: {estado['titulo']}"
    return f"Sonando: {titulo}"

ACCIONES = {
    "pausar": "p.pauseVideo()", "seguir": "p.playVideo()",
    "siguiente": "p.nextVideo()", "anterior": "p.previousVideo()",
    "subir_volumen": "p.unMute(), p.setVolume(Math.min(100, p.getVolume() + 10))",
    "bajar_volumen": "p.setVolume(Math.max(0, p.getVolume() - 10))",
    "silenciar": "p.isMuted() ? p.unMute() : p.mute()",
}
RESPUESTAS = {"pausar": "Pausada.", "seguir": "Sonando de nuevo.", "siguiente": "Siguiente canción.",
              "anterior": "Canción anterior.", "subir_volumen": "Volumen +10 %.",
              "bajar_volumen": "Volumen −10 %.", "silenciar": "Silencio activado o desactivado."}

@skill("Controla la música que está sonando: pausar, seguir, siguiente, anterior, "
       "subir_volumen, bajar_volumen, silenciar o detener (cierra el reproductor).",
       {"accion": {"type": "string", "enum": [*ACCIONES, "detener"]}}, aviso="Controlando la música")
def control_musica(accion):
    if accion == "detener":
        return "Música detenida." if _cerrar() else "No había música sonando."
    if not any(_procesos()):
        return "No hay música sonando. Usa poner_musica primero."
    _js(f"(() => {{ const p = document.getElementById('movie_player'); {ACCIONES[accion]}; }})()")
    return RESPUESTAS[accion]
