"""Clima en tiempo real: sensores de lluvia de SIATA + condiciones y pronóstico de Open-Meteo."""
import json
import math
import time
import urllib.parse
import urllib.request
from datetime import datetime
from email.utils import parsedate_to_datetime
from skills import DATOS, skill

SIATA_LLUVIA = "https://siata.gov.co/data/siata_app/Pluviometrica.json"
OPEN_METEO = "https://api.open-meteo.com/v1/forecast"
GEOCODIFICAR = "https://geocoding-api.open-meteo.com/v1/search"
UBICACION = DATOS / "ubicacion.json"
MEDELLIN = {"nombre": "Medellín (centro)", "lat": 6.2442, "lon": -75.5812}

CIELO = {0: "despejado", 1: "mayormente despejado", 2: "parcialmente nublado", 3: "nublado",
         45: "con niebla", 48: "con niebla", 51: "con llovizna ligera", 53: "con llovizna",
         55: "con llovizna intensa", 56: "con llovizna helada", 57: "con llovizna helada",
         61: "con lluvia ligera", 63: "con lluvia", 65: "con lluvia fuerte", 66: "con lluvia helada",
         67: "con lluvia helada", 80: "con chubascos ligeros", 81: "con chubascos",
         82: "con chubascos fuertes", 95: "con tormenta", 96: "con tormenta y granizo",
         99: "con tormenta y granizo"}
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]

LUGAR = {"type": "string", "description": "Opcional: barrio, comuna o municipio (ej: Envigado, "
                                          "Laureles). Si no se da, se usa la ubicación guardada."}

# ---------- descargas (con caché corta) ----------

_cache = {}

def _descargar(url, segundos=120):
    """Descarga JSON. Devuelve (datos, fecha de actualización del servidor o None)."""
    if url in _cache and time.time() - _cache[url][0] < segundos:
        return _cache[url][1:]
    req = urllib.request.Request(url, headers={"User-Agent": "Jarvis-asistente-personal"})
    with urllib.request.urlopen(req, timeout=20) as r:
        datos = json.loads(r.read().decode("utf-8"))
        modificado = r.headers.get("Last-Modified")
    actualizado = parsedate_to_datetime(modificado).astimezone().replace(tzinfo=None) if modificado else None
    _cache[url] = (time.time(), datos, actualizado)
    return datos, actualizado

from skills import sin_tildes as _normalizar  # noqa: E402 (una sola versión en todo Jarvis)

def _distancia_km(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a["lat"], a["lon"], b["lat"], b["lon"]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))

def _sensores():
    datos, actualizado = _descargar(SIATA_LLUVIA)
    sensores = [{"nombre": s["nombre"], "barrio": s.get("barrio", ""), "comuna": s.get("comuna", ""),
                 "ciudad": s.get("ciudad", ""), "lat": s["latitud"], "lon": s["longitud"],
                 "mm": s["valor"]} for s in datos["estaciones"]]
    return sensores, actualizado

# ---------- ubicación ----------

def ubicar(lugar=None):
    """Lugar nombrado → coordenadas (sensores SIATA o buscador de Open-Meteo); sin lugar → la guardada."""
    if not lugar:
        if UBICACION.exists():
            return json.loads(UBICACION.read_text(encoding="utf-8"))
        return MEDELLIN
    buscado = _normalizar(lugar).strip()
    sensores, _ = _sensores()
    desde_sensor = lambda s: {"nombre": f"{lugar.strip().title()} ({s['ciudad']})",
                              "lat": s["lat"], "lon": s["lon"]}
    # 1) un municipio del Valle de Aburrá (Envigado, Bello...): el centro de sus sensores
    del_municipio = [s for s in sensores if buscado == _normalizar(s["ciudad"])]
    if del_municipio:
        return {"nombre": del_municipio[0]["ciudad"],
                "lat": sum(s["lat"] for s in del_municipio) / len(del_municipio),
                "lon": sum(s["lon"] for s in del_municipio) / len(del_municipio)}
    # 2) una ciudad grande de Colombia (Bogotá, Cali...): antes que un barrio con el mismo nombre
    url = f"{GEOCODIFICAR}?{urllib.parse.urlencode({'name': lugar, 'count': 1, 'language': 'es', 'countryCode': 'CO'})}"
    hallado = (_descargar(url, 86400)[0].get("results") or [None])[0]
    sitio_geo = hallado and {"nombre": f"{hallado['name']} ({hallado.get('admin1', '')})",
                             "lat": hallado["latitude"], "lon": hallado["longitude"]}
    if hallado and (hallado.get("population") or 0) >= 100_000:
        return sitio_geo
    # 3) un barrio, comuna o sensor del Valle de Aburrá (Laureles, Belén...)
    for campo in ("barrio", "comuna", "nombre"):
        for s in sensores:
            if buscado in _normalizar(s[campo]):
                return desde_sensor(s)
    # 4) cualquier otro lugar que conozca el buscador
    if sitio_geo:
        return sitio_geo
    raise ValueError(f"No encontré el lugar '{lugar}'. Prueba con un barrio o municipio.")

# ---------- datos (los usan las herramientas y el HUD) ----------

def datos_ahora(lugar=None):
    sitio = ubicar(lugar)
    q = urllib.parse.urlencode({
        "latitude": sitio["lat"], "longitude": sitio["lon"], "timezone": "America/Bogota",
        "current": "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,"
                   "wind_speed_10m,precipitation,uv_index",
        "hourly": "temperature_2m,precipitation_probability,weather_code", "forecast_hours": 12})
    om, _ = _descargar(f"{OPEN_METEO}?{q}", 300)
    actual = om["current"]
    resultado = {
        "lugar": sitio["nombre"], "temperatura": round(actual["temperature_2m"]),
        "sensacion": round(actual["apparent_temperature"]), "humedad": actual["relative_humidity_2m"],
        "viento": round(actual["wind_speed_10m"]), "uv": actual.get("uv_index"),
        "cielo": CIELO.get(actual["weather_code"], "variable"), "codigo": actual["weather_code"],
        "proximas_horas": [{"hora": h[11:16], "temp": round(t), "prob_lluvia": p, "codigo": c}
                           for h, t, p, c in zip(om["hourly"]["time"], om["hourly"]["temperature_2m"],
                                                 om["hourly"]["precipitation_probability"],
                                                 om["hourly"]["weather_code"])][::3],
        "sensor": None,
    }
    try:  # lluvia real medida por SIATA (solo Valle de Aburrá)
        sensores, actualizado = _sensores()
        con_dato = [dict(s, km=_distancia_km(sitio, s)) for s in sensores if s["mm"] != -999]
        cercano = min(con_dato, key=lambda s: s["km"])
        if cercano["km"] < 15:
            mojados = [s for s in con_dato if s["km"] <= 5 and s["mm"] > 0]
            resultado["sensor"] = {
                "nombre": cercano["nombre"], "barrio": cercano["barrio"], "ciudad": cercano["ciudad"],
                "km": round(cercano["km"], 1), "mm": cercano["mm"],
                "lloviendo_cerca": len(mojados), "max_mm_cerca": max((s["mm"] for s in mojados), default=0),
                "hace_min": round((datetime.now() - actualizado).total_seconds() / 60) if actualizado else None}
    except Exception:
        pass  # sin SIATA seguimos con Open-Meteo
    return resultado

def datos_pronostico(lugar=None, dias=3):
    sitio = ubicar(lugar)
    q = urllib.parse.urlencode({
        "latitude": sitio["lat"], "longitude": sitio["lon"], "timezone": "America/Bogota",
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max,"
                 "precipitation_sum,weather_code,uv_index_max",
        "forecast_days": max(2, min(int(dias), 7))})  # mínimo 2: hoy y mañana
    d = _descargar(f"{OPEN_METEO}?{q}", 900)[0]["daily"]
    nombre_dia = lambda i, f: (["Hoy", "Mañana"][i] + " " if i < 2 else "") + \
        DIAS[datetime.strptime(f, "%Y-%m-%d").weekday()]
    return {"lugar": sitio["nombre"], "dias": [
        {"fecha": f, "dia": nombre_dia(i, f), "max": round(mx),
         "min": round(mn), "prob_lluvia": p, "mm": mm, "cielo": CIELO.get(c, "variable"), "uv": uv}
        for i, (f, mx, mn, p, mm, c, uv) in enumerate(zip(
            d["time"], d["temperature_2m_max"], d["temperature_2m_min"], d["precipitation_probability_max"],
            d["precipitation_sum"], d["weather_code"], d["uv_index_max"]))]}

# ---------- herramientas ----------

@skill("Clima AHORA en tiempo real: temperatura, sensación, cielo, humedad, viento y la lluvia "
       "medida por el sensor SIATA más cercano. Úsala para '¿cómo está el clima?', '¿está lloviendo?'.",
       {"lugar": LUGAR}, opcionales=("lugar",), aviso="Consultando los sensores del clima", datos_externos=True)
def clima_ahora(lugar=None):
    d = datos_ahora(lugar)
    texto = (f"Clima en {d['lugar']}: {d['temperatura']} °C (sensación {d['sensacion']} °C), "
             f"cielo {d['cielo']}, humedad {d['humedad']} %, viento {d['viento']} km/h"
             + (f", índice UV {d['uv']:.0f}" if d["uv"] is not None else "") + ".\n")
    s = d["sensor"]
    if s:
        texto += (f"Sensor SIATA más cercano: {s['nombre']} ({s['barrio']}, {s['ciudad']}), a {s['km']} km: "
                  f"{'LLUEVE, ' + str(s['mm']) + ' mm' if s['mm'] > 0 else 'sin lluvia'}"
                  + (f" (dato de hace {s['hace_min']} min)" if s["hace_min"] is not None else "") + ". "
                  f"Sensores con lluvia a menos de 5 km: {s['lloviendo_cerca']}.\n")
    else:
        texto += "No hay sensor SIATA cerca de este lugar: la lluvia es la del modelo.\n"
    texto += "Próximas horas: " + "; ".join(
        f"{h['hora']} {h['temp']} °C, {h['prob_lluvia']} % de lluvia" for h in d["proximas_horas"])
    return texto

@skill("Pronóstico por días: máxima, mínima, probabilidad de lluvia y cielo. Úsala para "
       "'¿va a llover mañana?', 'pronóstico de la semana'.",
       {"lugar": LUGAR, "dias": {"type": "integer", "description": "Días a pronosticar contando hoy "
                                                                    "(2 a 7, por defecto 3)"}},
       opcionales=("lugar", "dias"), aviso="Consultando el pronóstico", datos_externos=True)
def pronostico(lugar=None, dias=3):
    d = datos_pronostico(lugar, dias)
    return f"Pronóstico para {d['lugar']}:\n" + "\n".join(
        f"- {x['dia']} {x['fecha'][8:]}/{x['fecha'][5:7]}: {x['min']}-{x['max']} °C, {x['cielo']}, "
        f"{x['prob_lluvia']} % de probabilidad de lluvia ({x['mm']} mm)"
        + (f", UV máx {x['uv']:.0f}" if x["uv"] is not None else "")
        for x in d["dias"])

@skill("Guarda dónde está ubicado el usuario (barrio o municipio) para usarlo por defecto en el clima.",
       {"lugar": {"type": "string", "description": "Barrio, comuna o municipio"}},
       aviso="Guardando su ubicación", sensible=True)
def fijar_ubicacion(lugar):
    sitio = ubicar(lugar)
    UBICACION.write_text(json.dumps(sitio, ensure_ascii=False, indent=2), encoding="utf-8")
    return f"Ubicación guardada: {sitio['nombre']} ({sitio['lat']:.4f}, {sitio['lon']:.4f})."
