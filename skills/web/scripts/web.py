"""Búsqueda en internet y lectura de páginas, para preguntas GENERALES.

Lo que se busca sale del PC: el CÓDIGO revisa que la consulta no lleve datos de CARGA (placas, correos,
cédulas o cifras largas, nombres de compañeros del directorio) antes de enviarla. Se usa DuckDuckGo
(no guarda historial de búsquedas) y, si no responde, Bing."""
import html
import ipaddress
import json
import re
import socket
import urllib.parse
import urllib.request
from html.parser import HTMLParser

from skills import DATOS, sin_tildes, skill, usuario

NAVEGADOR = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                           "Chrome/130.0 Safari/537.36 Edg/130.0", "Accept-Language": "es-CO,es;q=0.9"}
_urls_vistas = set()  # direcciones que salieron en una búsqueda: las únicas (más las del usuario) que se leen

def descargar(url, datos=None, limite=2_000_000):
    """Texto de una dirección (máx. 2 MB), con cabeceras de navegador."""
    with urllib.request.urlopen(urllib.request.Request(url, data=datos, headers=NAVEGADOR), timeout=15) as r:
        tipo = r.headers.get("Content-Type", "")
        cuerpo = r.read(limite)
    codificacion = re.search(r"charset=([\w-]+)", tipo)
    return cuerpo.decode(codificacion[1] if codificacion else "utf-8", "replace"), tipo

# ---------- que no salgan datos de la empresa ----------

def _nombres_de_compañeros():
    try:
        nombres = json.loads((DATOS / "directorio.json").read_text(encoding="utf-8")).get("nombres", [])
    except (OSError, ValueError):
        return []
    pares = []
    for n in nombres:
        partes = [p for p in sin_tildes(n).split() if len(p) > 2]
        if len(partes) >= 2:
            pares.append((partes[0], partes[1]))  # primer nombre + siguiente palabra (apellido o 2.º nombre)
    return pares

def dato_privado(consulta):
    """Motivo si la consulta lleva algo que no debe salir del PC, o None."""
    t = sin_tildes(consulta)
    if re.search(r"\b[a-z]{3}\s?-?\d{3}\b", t):
        return "una placa de vehículo"
    if re.search(r"[\w.-]+@[\w.-]+\.\w+", t):
        return "un correo electrónico"
    if re.search(r"\d{6,}|\d{1,3}(\.\d{3}){2,}", t):
        return "un número largo (cédula, NIT, cuenta o cifra interna)"
    palabras = set(re.findall(r"[a-z]+", t))
    for nombre, apellido in _nombres_de_compañeros():
        if nombre in palabras and apellido in palabras:
            return "el nombre de un compañero de CARGA"
    return None

# ---------- buscar ----------

def _duckduckgo(consulta):
    pagina, _ = descargar("https://html.duckduckgo.com/html/", urllib.parse.urlencode({"q": consulta, "kl": "co-es"}).encode())
    resultados = []
    for bloque in re.findall(r'<div class="result results_links.*?(?=<div class="result results_links|$)', pagina, re.S):
        enlace = re.search(r'class="result__a" href="([^"]+)"[^>]*>(.*?)</a>', bloque, re.S)
        resumen = re.search(r'class="result__snippet"[^>]*>(.*?)</a>', bloque, re.S)
        if not enlace:
            continue
        url = enlace[1]
        if "uddg=" in url:  # DuckDuckGo envuelve la dirección real
            url = urllib.parse.unquote(re.search(r"uddg=([^&]+)", url)[1])
        if "duckduckgo.com/y.js" in url:  # anuncio
            continue
        resultados.append((_limpio(enlace[2]), url, _limpio(resumen[1]) if resumen else ""))
    return resultados

def _bing(consulta):
    pagina, _ = descargar("https://www.bing.com/search?" + urllib.parse.urlencode({"q": consulta, "setlang": "es", "cc": "CO"}))
    resultados = []
    for bloque in re.findall(r'<li class="b_algo".*?</li>', pagina, re.S):
        enlace = re.search(r'<h2[^>]*><a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', bloque, re.S)
        resumen = re.search(r"<p[^>]*>(.*?)</p>", bloque, re.S)
        if enlace and enlace[1].startswith("http"):
            resultados.append((_limpio(enlace[2]), html.unescape(enlace[1]), _limpio(resumen[1]) if resumen else ""))
    return resultados

def _limpio(fragmento):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", fragmento))).strip()

@skill("Busca en internet (DuckDuckGo) información GENERAL o actual: normas, precios públicos, noticias, cómo "
       "hacer algo. Nunca con datos de CARGA (placas, nombres de compañeros, cifras internas): el código lo "
       "bloquea. Devuelve títulos, páginas y un resumen de cada resultado.",
       {"consulta": {"type": "string", "description": "Qué buscar, corto, ej. 'resolución pico y placa Medellín 2026'"}},
       aviso="Buscando en internet", datos_externos=True)
def buscar_web(consulta):
    consulta = consulta.strip()
    if not consulta:
        return "Error: falta qué buscar."
    if motivo := dato_privado(consulta):
        return (f"No la busqué: la consulta lleva {motivo}, y lo que se busca sale del PC. Reformúlala sin datos "
                "de la empresa, o dile al usuario que eso solo se puede consultar en los archivos de CARGA.")
    resultados, motor = [], "DuckDuckGo"
    try:
        resultados = _duckduckgo(consulta)
    except OSError:
        pass
    if not resultados:
        motor = "Bing"
        resultados = _bing(consulta)
    if not resultados:
        return f"No encontré resultados para «{consulta}»."
    lineas = []
    for titulo, url, resumen in resultados[:6]:
        _urls_vistas.add(url)
        sitio = urllib.parse.urlparse(url).netloc.removeprefix("www.")
        lineas.append(f"- {titulo} ({sitio})\n  {resumen[:300]}\n  {url}")
    return f"Resultados de {motor} para «{consulta}»:\n" + "\n".join(lineas)

# ---------- leer una página ----------

class _Texto(HTMLParser):
    """El texto visible de una página: sin menús, scripts ni estilos."""
    SALTAR = {"script", "style", "noscript", "nav", "header", "footer", "aside", "form", "svg", "button"}

    def __init__(self):
        super().__init__()
        self.partes, self.saltando, self.titulo, self._en_titulo = [], 0, "", False

    def handle_starttag(self, tag, attrs):
        if tag in self.SALTAR:
            self.saltando += 1
        self._en_titulo = tag == "title"
        if tag in ("p", "br", "li", "h1", "h2", "h3", "tr", "div"):
            self.partes.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SALTAR and self.saltando:
            self.saltando -= 1
        self._en_titulo = False

    def handle_data(self, data):
        if self._en_titulo:
            self.titulo += data
        elif not self.saltando:
            self.partes.append(data)

def _direccion_publica(url):
    """Solo páginas públicas de internet: nada del propio PC ni de la red de la empresa."""
    partes = urllib.parse.urlparse(url)
    if partes.scheme not in ("http", "https") or not partes.hostname:
        return False
    try:
        ips = {info[4][0] for info in socket.getaddrinfo(partes.hostname, None)}
    except OSError:
        return False
    return all(ipaddress.ip_address(ip.split("%")[0]).is_global for ip in ips)

@skill("Lee el texto de una página web (de un resultado de buscar_web o una dirección que dio el usuario) para "
       "responder con más detalle.",
       {"url": {"type": "string", "description": "Dirección completa de la página (https://…)"}},
       aviso="Leyendo la página", datos_externos=True)
def leer_pagina(url):
    url = url.strip()
    if url not in _urls_vistas and url not in usuario["texto"]:
        # una página que nadie buscó ni pidió: podría ser un intento de sacar datos (…?d=información)
        return "Solo leo páginas que salieron en buscar_web o que el usuario escribió. Busca primero con buscar_web."
    if not _direccion_publica(url):
        return "No leo esa dirección: no es una página pública de internet."
    try:
        pagina, tipo = descargar(url)
    except OSError as e:
        return f"No pude abrir la página ({e})."
    if "html" not in tipo and "text" not in tipo:
        return f"Esa dirección no es una página de texto ({tipo or 'tipo desconocido'})."
    lector = _Texto()
    lector.feed(pagina)
    texto = re.sub(r"\n\s*\n+", "\n", re.sub(r"[ \t\xa0]+", " ", "".join(lector.partes))).strip()
    recorte = "\n…(recortado)" if len(texto) > 3500 else ""  # más largo llena el espacio del modelo
    return f"Página «{lector.titulo.strip()[:120]}» ({urllib.parse.urlparse(url).netloc}):\n{texto[:3500]}{recorte}"
