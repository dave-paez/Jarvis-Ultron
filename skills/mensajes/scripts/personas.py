"""Encontrar personas de CARGA en el directorio de Outlook (la lista global de direcciones): están
todos los empleados, aunque el usuario nunca les haya escrito. Lo usan redactar_mensaje y crear_cita."""
import json
import re
import time

from skills import DATOS

CACHE = DATOS / "directorio.json"  # nombres del directorio (leerlo de Outlook tarda ~30 s)
DIAS_CACHE = 7

from skills import sin_tildes as _normalizar  # noqa: E402 (una sola versión en todo Jarvis)

def _sesion():
    from skills.agenda.scripts.agenda import _outlook
    return _outlook().GetNamespace("MAPI")

def _directorio():
    """Todos los nombres del directorio, guardados en disco y renovados cada semana."""
    if CACHE.exists():
        datos = json.loads(CACHE.read_text(encoding="utf-8"))
        if time.time() - datos["fecha"] < DIAS_CACHE * 86400:
            return datos["nombres"]
    sesion = _sesion()
    listas = [sesion.GetGlobalAddressList]  # en línea; si Exchange no responde, la copia sin conexión
    listas += [lambda n=n: sesion.AddressLists.Item(n) for n in ("Offline Global Address List", "All Users")]
    for abrir in listas:
        try:
            lista = abrir().AddressEntries
            nombres = [lista.Item(i).Name for i in range(1, lista.Count + 1)]
            break
        except Exception as e:
            error = e
    else:
        raise RuntimeError(f"No pude leer el directorio de Outlook: {error}")
    CACHE.write_text(json.dumps({"fecha": time.time(), "nombres": nombres}, ensure_ascii=False),
                     encoding="utf-8")
    return nombres

class NoEncontrada(LookupError):
    """El mensaje sirve tal cual como respuesta para el modelo (pide más datos al usuario)."""

def _resolver(nombre):
    r = _sesion().CreateRecipient(nombre)
    if not r.Resolve():
        return None
    entrada = r.AddressEntry
    usuario = entrada.GetExchangeUser()
    return {"nombre": entrada.Name,
            "correo": usuario.PrimarySmtpAddress if usuario else entrada.Address,
            "cargo": (usuario.JobTitle or "") if usuario else ""}

# "a mí", "yo", "el señor Paez"… = el propio usuario (su cuenta de Outlook/Teams)
YO = {"yo", "mi", "mi mismo", "mi misma", "mismo", "misma", "conmigo", "usuario", "paez", "senor paez",
      "senor"}

def yo():
    """La cuenta del usuario: Dave Angel Paez Marquez <practicante.flota@carga.com.co>."""
    actual = _sesion().CurrentUser
    usuario = actual.AddressEntry.GetExchangeUser()
    return {"nombre": actual.Name, "correo": usuario.PrimarySmtpAddress if usuario else actual.Address,
            "cargo": (usuario.JobTitle or "") if usuario else "", "yo": True}

RELLENO = {"a", "para", "el", "la", "don", "dona", "senora"}  # "para el señor Paez", "don Andrés"

def _es_yo(nombre):
    palabras = re.findall(r"\w+", _normalizar(nombre))
    while len(palabras) > 1 and palabras[0] in RELLENO | {"mi"}:  # "a mí mismo" → "mismo"
        palabras = palabras[1:]
    return " ".join(palabras) in YO

def buscar(nombre):
    """Como _buscar, pero marca con 'yo': True si la persona encontrada es el propio usuario."""
    persona = _buscar(nombre)
    if not persona.get("yo") and persona["correo"]:
        persona["yo"] = persona["correo"].lower() == yo()["correo"].lower()
    return persona

def _buscar(nombre):
    """'Andrés Gómez', 'andres', 'ana.perez@carga.com.co' → {'nombre', 'correo', 'cargo'}.
    'yo', 'a mí mismo' o 'el señor Paez' → el propio usuario (con 'yo': True).
    Si hay varios parecidos o ninguno, lanza NoEncontrada con las opciones."""
    nombre = nombre.strip()
    if _es_yo(nombre):
        return yo()
    if "@" in nombre:  # correo completo: sirve también para gente de fuera de CARGA
        return _resolver(nombre) or {"nombre": nombre, "correo": nombre, "cargo": ""}
    # "señor Gómez", "don Andrés": el tratamiento no es parte del nombre
    palabras = [p for p in re.findall(r"\w+", _normalizar(nombre)) if p not in RELLENO | {"senor"}]         or _normalizar(nombre).split()
    # todas las palabras dichas deben ser comienzo de alguna palabra del nombre: "andres gom" ≈ "Andrés Gómez"
    parecidos = [n for n in _directorio()
                 if all(any(w.startswith(p) for w in re.findall(r"\w+", _normalizar(n))) for p in palabras)]
    if len(parecidos) == 1:
        return _resolver(parecidos[0]) or {"nombre": parecidos[0], "correo": "", "cargo": ""}
    if not parecidos:
        if persona := _resolver(nombre):  # por si está en contactos personales y no en el directorio
            return persona
        raise NoEncontrada(f"No encontré a '{nombre}' en el directorio de CARGA. "
                           "Pídele al usuario el nombre completo o el correo.")
    opciones = ", ".join(parecidos[:8]) + (f" y {len(parecidos) - 8} más" if len(parecidos) > 8 else "")
    raise NoEncontrada(f"Hay {len(parecidos)} personas que coinciden con '{nombre}': {opciones}. "
                       "Pregúntale al usuario a cuál se refiere (con apellido).")
