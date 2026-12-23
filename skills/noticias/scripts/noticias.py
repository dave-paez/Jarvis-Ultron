"""Noticias del sector transporte y logística en Colombia (Google Noticias por RSS, sin cuenta ni clave).
Solo se envían a internet los temas de búsqueda; nunca datos de CARGA."""
import html
import re
import threading
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from xml.etree import ElementTree

from skills import responder_directo, sin_tildes, skill
from skills.web.scripts.web import dato_privado, descargar

TEMAS_DEL_SECTOR = ["transporte de carga Colombia", "logística Colombia camiones", "precio ACPM Colombia",
                    "Ministerio de Transporte Colombia carga", "peajes vías Colombia"]
# Lo que más le pega a una empresa de transporte de carga: pesa al elegir las noticias importantes
CLAVE_SECTOR = re.compile(r"\b(paro|bloque\w*|acpm|diesel|combustible|gasolina|peaje\w*|cierre|restricci\w+|"
                          r"decreto|resoluci\w+|mintransporte|ministerio de transporte|camion\w*|"
                          r"atentado|ataque\w*|carga|flete\w*|via\w*)\b")
VACIAS = set("para como este esta estos estas sobre desde hasta entre donde cuando quien cual cuales tiene tienen "
             "segun sera seran sigue sin con por los las del una uno unos unas que mas muy todo toda asi hay fue "
             "colombia colombiano noviembre octubre diciembre enero 2025 2026 2027 confirma confirman anuncia".split())

def _rss(tema):
    url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": tema, "hl": "es-419", "gl": "CO", "ceid": "CO:es-419"})
    texto, _ = descargar(url)
    noticias = []
    for item in ElementTree.fromstring(texto).iter("item"):
        titulo = html.unescape(item.findtext("title") or "")
        fuente = item.findtext("source") or ""
        if fuente and titulo.endswith(f" - {fuente}"):  # Google agrega " - Fuente" al título
            titulo = titulo[: -len(fuente) - 3]
        try:
            fecha = parsedate_to_datetime(item.findtext("pubDate") or "")
        except (TypeError, ValueError):
            continue
        noticias.append({"titulo": titulo.strip(), "fuente": fuente, "fecha": fecha, "url": item.findtext("link") or ""})
    return noticias

def _palabras(titulo):
    # sin la 's' final: "ataques a peajes" y "ataque en el peaje" son la misma historia
    return {p.rstrip("s") for p in re.findall(r"[a-z0-9ñ]+", sin_tildes(titulo)) if len(p) >= 4 and p not in VACIAS}

def _historias(noticias):
    """Agrupa las notas que cuentan lo mismo (15 medios con 'no sube el ACPM' = 1 historia con 15 medios)."""
    historias = []
    for n in sorted(noticias, key=lambda n: n["fecha"], reverse=True):
        palabras = _palabras(n["titulo"])
        for h in historias:
            if any(len(palabras & otra) >= 3 or n["titulo"][:70].lower() == t[:70].lower()
                   for otra, t in h["firmas"]):
                h["notas"].append(n)
                h["firmas"].append((palabras, n["titulo"]))
                break
        else:
            historias.append({"notas": [n], "firmas": [(palabras, n["titulo"])]})
    for h in historias:
        principal = h["notas"][0]  # la más reciente de la historia
        h.update(titulo=principal["titulo"], fuente=principal["fuente"] or "sin fuente", fecha=principal["fecha"],
                 medios=len({n["fuente"] for n in h["notas"]}))
        del h["firmas"]
    return historias

_cache = {}
_candado = threading.Lock()

def _recoger(temas, dias):
    """Las historias de los últimos `dias` días. Los temas se piden a la vez (antes tomaba ~6 s, uno tras otro)."""
    clave = (tuple(temas), dias)
    with _candado:
        if clave in _cache and time.time() - _cache[clave][0] < 1800:  # 30 min: las noticias no cambian tanto
            return _cache[clave][1]
    desde = datetime.now(timezone.utc) - timedelta(days=dias)
    with ThreadPoolExecutor(max_workers=len(temas)) as hilos:
        resultados = list(hilos.map(_rss_o_nada, temas))
    if all(r is None for r in resultados):
        raise OSError("sin conexión con Google Noticias")
    notas = [n for lista in resultados if lista for n in lista if n["fecha"] >= desde]
    historias = _historias(notas)
    with _candado:
        _cache[clave] = (time.time(), historias)
    return historias

def _rss_o_nada(tema):
    try:
        return _rss(tema)
    except (OSError, ElementTree.ParseError):
        return None

def _linea(h):
    otros = f" y {h['medios'] - 1} medio{'s' if h['medios'] > 2 else ''} más" if h["medios"] > 1 else ""
    return f"- {h['fecha'].astimezone():%d/%m} · {h['fuente']}{otros}: {h['titulo']}"

def importantes(cuantas=3, dias=3):
    """Las historias del sector que más pesan: las que cubren más medios, las que tocan temas clave para una
    transportadora (ACPM, paros, peajes, restricciones…) y las más recientes. Para el resumen del día."""
    historias = _recoger(TEMAS_DEL_SECTOR, dias)
    ahora = datetime.now(timezone.utc)

    def peso(h):
        medios = 2 * min(h["medios"], 6)  # si muchos medios la cubren, es importante
        clave = 2 if CLAVE_SECTOR.search(sin_tildes(h["titulo"])) else 0
        edad = ahora - h["fecha"]
        reciente = 2 if edad < timedelta(hours=24) else 1 if edad < timedelta(hours=72) else 0
        return medios + clave + reciente
    return sorted(historias, key=peso, reverse=True)[:cuantas]

def resumen_importantes(cuantas=3):
    """Texto corto con las noticias importantes ('' si no hay o no hay internet)."""
    lista = importantes(cuantas)
    return "\n".join(_linea(h) for h in lista)

@skill("Noticias recientes del sector transporte y logística en Colombia (carga, camiones, ACPM, peajes, "
       "Ministerio de Transporte), o de un tema que pida el usuario. Úsala para '¿qué noticias hay del sector?', "
       "'novedades del transporte', 'noticias sobre peajes'.",
       {"tema": {"type": "string", "description": "Opcional: tema concreto, ej. 'paro camionero', 'peajes'"},
        "dias": {"type": "integer", "description": "Opcional: de cuántos días atrás (por defecto 7)"}},
       opcionales=("tema", "dias"), aviso="Revisando las noticias del sector", datos_externos=True)
def noticias_sector(tema="", dias=7):
    tema = (tema or "").strip()
    if tema and (motivo := dato_privado(tema)):
        return f"No lo busqué: el tema lleva {motivo}, y la búsqueda sale del PC."
    temas = [tema if "colombia" in sin_tildes(tema) else f"{tema} Colombia"] if tema else TEMAS_DEL_SECTOR
    dias = max(1, min(int(dias or 7), 30))
    try:
        historias = _recoger(temas, dias)
    except OSError:
        return "No pude consultar las noticias (sin conexión con Google Noticias)."
    if not historias:
        return f"No encontré noticias{f' sobre «{tema}»' if tema else ' del sector'} en los últimos {dias} días."
    historias = sorted(historias, key=lambda h: h["fecha"], reverse=True)
    texto = (f"Señor, estas son las noticias {f'sobre «{tema}»' if tema else 'del sector transporte'} de los "
             f"últimos {dias} días ({len(historias)} en total, las 8 más recientes):\n" +
             "\n".join(_linea(h) for h in historias[:8]) + "\n\n¿Quiere que le amplíe alguna?")
    # Se dice tal cual, sin que el modelo la reescriba: redactar 8 titulares le tomaba ~6 min en CPU
    responder_directo(texto)
    return texto
