import difflib
import re
import unicodedata
from datetime import date

from skills import DATOS, guardar_json, leer_json, skill

ARCHIVO = DATOS / "memoria.json"

def cargar():
    # Dañado → se aparta y se sigue (antes Jarvis fallaba en CADA pregunta hasta arreglarlo a mano)
    return leer_json(ARCHIVO, [])

def _guardar(datos):
    guardar_json(ARCHIVO, datos)  # atómico: nunca queda a medio escribir

@skill("Guarda un dato sobre el usuario para recordarlo siempre (nombre, gustos, trabajo, fechas como "
       "cumpleaños). Úsala cuando diga 'recuerda…', 'acuérdate…', 'ten en cuenta…', 'toma nota…' o cuente "
       "algo personal. NO para 'recuérdame…' (eso es crear_recordatorio). Guarda UN solo dato por llamada.",
       {"dato": {"type": "string",
                 "description": "Un solo dato, frase corta en tercera persona. "
                                "Ej: 'Su color favorito es el verde'"}}, aviso="Guardando en memoria", sensible=True)
def recordar(dato):
    datos = cargar()
    if dato not in datos:
        datos.append(dato)
        _guardar(datos)
    if f := fechas(dato):
        mes, dia = f[0]
        return (f"Guardado en memoria: {dato}. Como tiene fecha ({dia} de {NOMBRE_MES[mes]}), Jarvis se lo "
                "recordará solo ese día cada año (díselo al usuario).")
    return f"Guardado en memoria: {dato}"

# ---------- fechas dentro de lo que se recuerda (cumpleaños, aniversarios…) ----------

MESES = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
         "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}
NOMBRE_MES = {n: m for m, n in MESES.items() if m != "setiembre"}

from skills import sin_tildes as _sin_tildes  # noqa: E402 (una sola versión en todo Jarvis)

def _mes(palabra):
    """'septiembre', 'sept', 'sptiembre' (mal escrito) → 9. None si no parece un mes."""
    if palabra in MESES:
        return MESES[palabra]
    if len(palabra) >= 3:
        if (pref := [m for m in MESES if m.startswith(palabra)]) and len(palabra) >= 3:
            return MESES[pref[0]]
        if parecido := difflib.get_close_matches(palabra, MESES, n=1, cutoff=0.8):
            return MESES[parecido[0]]
    return None

def fechas(dato):
    """Fechas (mes, día) que aparecen en un dato: '26 de septiembre', '26 sept', '26/09'."""
    texto = _sin_tildes(dato)
    halladas = []
    for dia, palabra in re.findall(r"\b(\d{1,2})\s+(?:de\s+)?([a-z]{3,})", texto):
        if mes := _mes(palabra):
            halladas.append((mes, int(dia)))
    for dia, mes in re.findall(r"\b(\d{1,2})[/-](\d{1,2})\b", texto):  # en Colombia: día/mes
        halladas.append((int(mes), int(dia)))
    validas = []
    for mes, dia in halladas:
        try:
            date(2024, mes, dia)  # 2024 es bisiesto: el 29 de febrero también vale
            validas.append((mes, dia))
        except ValueError:
            pass
    return list(dict.fromkeys(validas))

def _en_el_anio(mes, dia, anio):
    try:
        return date(anio, mes, dia)
    except ValueError:  # 29 de febrero en un año no bisiesto: se celebra el 28
        return date(anio, 2, 28)

def fechas_proximas(hoy=None, dias=7):
    """Datos de la memoria cuya fecha cae entre hoy y dentro de `dias`: [(fecha, faltan, dato)]."""
    hoy = hoy or date.today()
    proximas = []
    for dato in cargar():
        for mes, dia in fechas(dato):
            cuando = _en_el_anio(mes, dia, hoy.year)
            if cuando < hoy:
                cuando = _en_el_anio(mes, dia, hoy.year + 1)
            if (faltan := (cuando - hoy).days) <= dias:
                proximas.append((cuando, faltan, dato))
                break
    return sorted(proximas)

def aviso_de_fecha(dato):
    """Lo que dice Jarvis el día de una fecha guardada."""
    if re.search(r"\b(su|mi) cumpleanos\b", _sin_tildes(dato)):
        return "🎂 ¡Feliz cumpleaños, señor! Que tenga un excelente día."
    return f"📌 Señor, hoy es una fecha que tengo anotada: {dato.rstrip('.')}."

@skill("Borra de la memoria los datos que contengan el texto indicado. Úsala cuando "
       "el usuario pida olvidar algo o cuando un dato guardado ya no sea cierto.",
       {"texto": {"type": "string", "description": "Palabra o frase del dato a borrar"}}, aviso="Borrando de la memoria", sensible=True)
def olvidar(texto):
    if not _comparable(texto):  # "" está dentro de todo: un texto vacío borraba TODA la memoria
        return "No borré nada: falta decir qué dato olvidar."
    datos = cargar()
    borrar = [d for d in datos if _comparable(texto) in _comparable(d)]
    if borrar:
        _guardar([d for d in datos if d not in borrar])
        _borrados.extend(borrar)
        return "Borrado de la memoria: " + "; ".join(f"«{d}»" for d in borrar)
    # Varios datos pueden venir en una sola frase: si ya se borró junto con otro, decirlo bien
    if ya := [d for d in _borrados if _comparable(texto) in _comparable(d)]:
        return f"Ya estaba borrado: iba en el mismo dato «{ya[-1]}», que se olvidó hace un momento."
    return f"No hay nada sobre '{texto}' en la memoria."

_borrados = []  # lo olvidado en esta sesión, para no decir "no pude" cuando ya se borró

def _comparable(texto):
    """Sin tildes, mayúsculas ni espacios: 'video juegos' = 'Videojuegos'."""
    sin = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in sin if c.isalnum() and not unicodedata.combining(c))
