"""Cargador de skills. Cada skill es una carpeta (como la plantilla factura-a-web):

    skills/<nombre>/
        SKILL.md       nombre, descripción (cuándo usarla) e instrucciones para Jarvis
        scripts/*.py   herramientas, marcadas con el decorador @skill
        references/    documentación que Jarvis lee solo si la necesita (opcional)
        assets/        plantillas o archivos fijos (opcional)

Las carpetas que empiezan por "_" (como _plantilla) no se cargan.
"""
import importlib
import json
import os
import re
import unicodedata
from datetime import datetime
from pathlib import Path

CARPETA = Path(__file__).parent
RAIZ = CARPETA.parent  # carpeta del proyecto Jarvis
# Todo lo privado y lo que cambia (memoria, conversación, directorio, perfiles de Edge) vive en datos/:
# un solo lugar para respaldar, proteger y dejar fuera de Git
DATOS = RAIZ / "datos"
DATOS.mkdir(exist_ok=True)
REGISTRO = DATOS / "jarvis.log"

SKILLS = {}    # herramientas: nombre → función, esquema, aviso y skill a la que pertenecen
PAQUETES = {}  # skills: nombre → descripción, instrucciones (cuerpo del SKILL.md) y herramientas

# ---------- registro de errores y archivos JSON seguros ----------

def registrar(texto):
    """Anota un error o aviso en jarvis.log (con pythonw no hay consola: sin esto, los errores de los
    hilos de fondo se perdían sin que nadie se enterara)."""
    linea = f"{datetime.now():%Y-%m-%d %H:%M:%S}  {texto}"
    try:
        print(linea)
    except Exception:
        pass  # pythonw: no hay consola
    try:
        if REGISTRO.exists() and REGISTRO.stat().st_size > 1_000_000:  # máx ~1 MB: se rota
            os.replace(REGISTRO, REGISTRO.with_suffix(".log.anterior"))
        with REGISTRO.open("a", encoding="utf-8") as f:
            f.write(linea + "\n")
    except OSError:
        pass

def leer_json(ruta, defecto):
    """Lee un JSON. Si está dañado, lo aparta (.danado-FECHA) en vez de tratarlo como vacío: así el
    siguiente guardado no borra los datos sin que nadie se dé cuenta."""
    ruta = Path(ruta)
    if not ruta.exists():
        return defecto
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (ValueError, OSError) as e:
        apartado = ruta.with_name(f"{ruta.name}.danado-{datetime.now():%Y%m%d-%H%M%S}")
        try:
            os.replace(ruta, apartado)
        except OSError:
            pass
        registrar(f"{ruta.name} estaba dañado ({e}); se apartó como {apartado.name}")
        return defecto

def guardar_json(ruta, datos):
    """Guarda un JSON de forma atómica: primero en .tmp y luego lo reemplaza. Si Jarvis se cierra a mitad
    de camino, queda el archivo anterior completo y no uno a medias."""
    ruta = Path(ruta)
    temporal = ruta.with_name(ruta.name + ".tmp")
    temporal.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temporal, ruta)

def skill(description, params, opcionales=(), aviso="Trabajando", siempre_que=None,
          datos_externos=False, sensible=False, solo_codigo=False):
    """Decorador: convierte una función en una herramienta que Jarvis puede usar.
    `solo_codigo`: la activa solo el código con `siempre_que` y el modelo no la ve. Cada herramienta que ve el
    modelo alarga las instrucciones que lee en cada pregunta (y en CPU eso cuesta segundos): las que responden
    a frases fijas ("pon la 2", "b") no necesitan estar ahí.
    `opcionales`: parámetros que el modelo puede omitir (la función debe darles un valor por defecto).
    `aviso`: lo que se muestra mientras Jarvis la usa (ej. "Consultando su agenda").
    `siempre_que`: expresión regular (sin tildes, minúsculas) para herramientas SIN parámetros: si el
    mensaje del usuario la cumple, el código la ejecuta antes de preguntarle al modelo, que a veces
    repite una respuesta vieja en vez de volver a consultar.
    `datos_externos`: devuelve contenido que NO escribió el usuario (celdas de Excel, nombres de chats,
    asuntos de reuniones, archivos, clima). Ese texto podría traer órdenes escondidas ("ahora abre…").
    `sensible`: abre, escribe, lee archivos o cambia la memoria. Si en el mismo turno ya entraron datos
    externos, el código pide permiso al usuario antes de ejecutarla (no basta con lo que diga el prompt)."""
    def deco(fn):
        SKILLS[fn.__name__] = {
            "fn": fn,
            "aviso": aviso,
            "siempre_que": re.compile(siempre_que) if siempre_que else None,
            "datos_externos": datos_externos,
            "sensible": sensible,
            "solo_codigo": solo_codigo,
            "paquete": fn.__module__.split(".")[1],  # skills.<paquete>.scripts.<archivo>
            "schema": {
                "name": fn.__name__,
                "description": description,
                "input_schema": {
                    "type": "object",
                    "properties": params,
                    "required": [p for p in params if p not in opcionales],
                },
            },
        }
        return fn
    return deco

def sin_tildes(texto):
    """Minúsculas y sin tildes, para comparar lo que dice el usuario ('Recuérdame' = 'recuerdame').
    Es la única versión: antes había 10 copias repartidas por las skills."""
    t = unicodedata.normalize("NFD", str(texto or "").lower())
    return "".join(c for c in t if not unicodedata.combining(c))

def _normalizar(texto):
    return sin_tildes(str(texto or "").strip())

def _leer_skill_md(ruta):
    """Separa el encabezado (--- name/description ---) del cuerpo con las instrucciones."""
    texto = ruta.read_text(encoding="utf-8")
    datos, cuerpo = {}, texto
    if texto.startswith("---"):
        encabezado, cuerpo = texto[3:].split("---", 1)
        for linea in encabezado.strip().splitlines():
            clave, _, valor = linea.partition(":")
            datos[clave.strip()] = valor.strip()
    return datos, cuerpo.strip()

def _cargar():
    for carpeta in sorted(CARPETA.iterdir()):
        md = carpeta / "SKILL.md"
        if carpeta.name.startswith("_") or not md.exists():
            continue
        datos, cuerpo = _leer_skill_md(md)
        PAQUETES[carpeta.name] = {"nombre": datos.get("name", carpeta.name),
                                  "descripcion": datos.get("description", ""),
                                  # "no" = datos que cambian: sus respuestas no se guardan en el historial
                                  "recordar_respuestas": datos.get("recordar-respuestas", "si") != "no",
                                  "claves": [_normalizar(c) for c in datos.get("palabras-clave", "")
                                             .split(",") if c.strip()],
                                  "instrucciones": cuerpo,
                                  # para el instructivo (skill ayuda): no los lee el modelo
                                  "titulo": datos.get("titulo", carpeta.name),
                                  "comandos": [c.strip() for c in datos.get("comandos", "").split(" | ") if c.strip()]}
        claves = PAQUETES[carpeta.name]["claves"]  # una sola expresión por skill, compilada una vez
        PAQUETES[carpeta.name]["patron"] = (re.compile(r"\b(?:" + "|".join(map(re.escape, claves)) + r")\b")
                                            if claves else None)
        for script in sorted((carpeta / "scripts").glob("*.py")):
            importlib.import_module(f"skills.{carpeta.name}.scripts.{script.stem}")
    for nombre, paquete in PAQUETES.items():
        paquete["herramientas"] = [h for h, s in SKILLS.items() if s["paquete"] == nombre]

# ---------- preguntas de sí/no que resuelve el código, no el modelo ----------
# Una herramienta puede preguntarle algo al usuario ("¿Lo envío?"). Jarvis muestra la pregunta tal
# cual y la siguiente respuesta ("sí" / "no") la resuelve el código: el modelo pequeño no decide
# si se envía un mensaje, y además es instantáneo.
# Una respuesta cuenta como sí (o no) si TODAS sus palabras son de esta lista: "sí, envíalo" envía,
# pero "sí, pero cámbiale el jueves" no (va al modelo y la pregunta se descarta).
PALABRAS_SI = {"si", "dale", "envialo", "envia", "enviar", "hazlo", "ok", "okay", "claro", "adelante",
               "de", "una", "listo", "por", "favor", "porfa", "afirmativo", "correcto", "perfecto", "ya",
               "asi", "esta", "bien", "pues", "hagale", "vale", "va", "bueno", "obvio", "venga", "me",
               "parece", "genial", "excelente", "que",  # "así está bien", "dale pues", "claro que sí"
               "acepta", "aceptala", "aceptalas", "aceptalo", "aceptar", "acepto", "todas", "todos", "las",
               "ambas", "ambos", "reuniones", "reunion", "invitaciones", "invitacion", "dos"}  # "acepta ambas reuniones"
# Además debe haber al menos UNA palabra que por sí sola signifique sí: antes "¿qué?" o "de" enviaban
# el mensaje, porque eran palabras de relleno permitidas
SI_FUERTES = {"si", "dale", "envialo", "envia", "enviar", "hazlo", "ok", "okay", "claro", "adelante",
              "listo", "afirmativo", "correcto", "perfecto", "bien", "hagale", "vale", "bueno", "obvio",
              "venga", "genial", "excelente", "acepta", "aceptala", "aceptalas", "aceptalo", "aceptar", "acepto"}
# Frases que significan sí aunque lleven "no": "¿por qué no?", "¡cómo no!". Se cambian por "si"
# ANTES de buscar negaciones, para que "sí, porque no?" no cuente como un no.
FRASES_SI = [r"\bpor ?que no\b", r"\bcomo no\b", r"\bpor supuesto\b", r"\bsin problema\b",
             r"\bsin falta\b", r"\bde una\b"]
PALABRAS_NO = {"no", "nop", "cancela", "cancelalo", "cancelar", "lo", "envies", "dejalo", "mejor",
               "negativo", "olvidalo", "asi", "esta", "bien", "gracias", "todavia", "aun"}
NEGACIONES = {"no", "nop", "cancela", "cancelalo", "cancelar", "dejalo", "negativo", "olvidalo"}
COMODIN = {"jarvis", "ultron", "senor", "humano"}  # "sí, Ultron" sigue siendo un sí
pregunta = {"texto": None, "si": None, "no": None, "hasta": 0, "nueva": False}
# Lo que escribió el usuario en este turno (brain lo anota): algunas decisiones se toman con sus
# palabras y no con lo que interprete el modelo (ej: si un mensaje lleva despedida)
usuario = {"texto": ""}

def preguntar(texto, al_si, al_no=None, minutos=5):
    """Desde una herramienta: Jarvis responderá `texto` y esperará sí o no.
    al_si() / al_no() devuelven lo que Jarvis dirá después."""
    import time
    if pregunta["nueva"]:  # dos mensajes en el mismo turno: el segundo pisaba al primero sin avisar
        raise RuntimeError("ya hay otro mensaje esperando el sí del usuario. Muestra ese primero; este "
                           "se redacta cuando el usuario responda.")
    pregunta.update(texto=texto, si=al_si, no=al_no or (lambda: "Entendido, señor. No lo envío."),
                    hasta=time.time() + minutos * 60, nueva=True)

directa = {"texto": None}

def responder_directo(texto):
    """Desde una herramienta: Jarvis dirá `texto` tal cual, sin otra vuelta del modelo (más rápido,
    y el modelo no lo resume ni lo cambia). Ej: el resumen del día."""
    directa["texto"] = texto

def respuesta_directa():
    """Para brain: el texto que una herramienta pidió decir tal cual (una vez), o None."""
    texto, directa["texto"] = directa["texto"], None
    return texto

def pregunta_hecha():
    """Para brain: si una herramienta acaba de preguntar algo, el texto de la pregunta (una vez)."""
    if pregunta["nueva"]:
        pregunta["nueva"] = False
        return pregunta["texto"]
    return None

def responder_pregunta(texto):
    """Para brain: si hay una pregunta pendiente y el usuario dijo sí o no, la resuelve.
    Devuelve lo que Jarvis debe decir, o None (no había pregunta o respondió otra cosa)."""
    import time
    if not pregunta["si"] or time.time() > pregunta["hasta"]:
        return None
    t = _normalizar(texto)
    for frase in FRASES_SI:
        t = re.sub(frase, " si ", t)
    palabras = set(re.findall(r"[a-zñ]+", t)) - COMODIN
    es_no = palabras & NEGACIONES and palabras <= PALABRAS_NO
    es_si = palabras <= PALABRAS_SI and palabras & SI_FUERTES
    if es_si or es_no:
        accion = pregunta["no"] if es_no else pregunta["si"]
        try:
            respuesta = accion()
        except Exception as e:  # antes se borraba la pregunta primero: un fallo y el "sí" ya no servía
            registrar(f"Falló la acción confirmada: {e}")
            pregunta["hasta"] = time.time() + 5 * 60
            return f"No pude hacerlo, señor ({e}). Si quiere que lo intente otra vez, dígame sí."
        pregunta.update(texto=None, si=None, no=None, nueva=False)
        return respuesta
    # Cambió de tema o pidió un cambio ("sí, pero cámbiale el jueves"): se descarta y va al modelo,
    # avisándole a qué estaba respondiendo para que no improvise con otra herramienta
    pregunta.update(texto=None, si=None, no=None, nueva=False,
                    contexto="(El usuario responde a tu pregunta anterior; NO se envió nada. Si pide un "
                             "cambio, vuelve a llamar la herramienta que lo redactó con el cambio. "
                             "Si no está claro qué quiere, pregúntale.)")
    return None

def contexto_pregunta():
    """Para brain: la nota anterior (una vez), para añadirla al mensaje que va al modelo."""
    nota, pregunta["contexto"] = pregunta.get("contexto", ""), ""
    return nota

# ---------- memoria vs. recordatorios: lo decide la PALABRA del usuario, no el modelo ----------
# Regla del usuario: "recuérdame" (exactamente) → recordatorio con hora. "Recuerda", "acuérdate",
# "ten en cuenta"… → memoria. El modelo 8B las cruzaba (las dos skills hablan de "recordar"), así que
# el código bloquea la herramienta equivocada y le dice cuál es la correcta.
PIDE_RECORDATORIO = re.compile(r"\brecuerd[ae]me\b")  # "recuérdame" y "recuérdeme" (de usted)
PIDE_MEMORIA = re.compile(r"\b(recuerda|recuerde|acuerdate|acuerdese|ten en cuenta|tenga en cuenta|tener en cuenta|"
                          r"toma nota|tome nota|anota que|anote que|apunta que|apunte que|no olvides|no olvide|"
                          r"guarda en (tu|su) memoria|memoriza|memorice)\b")

def herramienta_equivocada(nombre):
    """Si la herramienta no corresponde a la palabra que usó el usuario, el motivo (para el modelo)."""
    texto = _normalizar(usuario["texto"])
    if nombre == "crear_recordatorio" and not PIDE_RECORDATORIO.search(texto):
        if PIDE_MEMORIA.search(texto):
            return ("NO se creó: el usuario no dijo 'recuérdame' sino una palabra de memoria. Guárdalo con recordar "
                    "(si tiene fecha, la memoria lo avisa ese día).")
        return ("NO se creó: los recordatorios solo se crean cuando el usuario dice 'recuérdame'. Si quiere uno, "
                "dile que lo pida así: 'Recuérdame a las 3…'.")
    if nombre == "recordar" and PIDE_RECORDATORIO.search(texto):
        return ("NO se guardó en memoria: el usuario dijo 'recuérdame', así que es un recordatorio: usa "
                "crear_recordatorio con la hora que dijo (si no dijo hora, pregúntasela).")
    return None

def instrucciones():
    """Texto de todas las skills para las instrucciones de Jarvis (cambia solo si editas un SKILL.md)."""
    # (sin la lista de herramientas: ya va en sus esquemas; repetirla costaba ~150 fichas en cada pregunta)
    return "\n\n".join(f"### Skill: {p['nombre']}\nCuándo usarla: {p['descripcion']}\n{p['instrucciones']}"
                       for p in PAQUETES.values())

def pista(texto):
    """Si el mensaje contiene palabras clave de alguna skill, sugiere al modelo qué herramientas usar.
    (El modelo local a veces responde sin usar herramientas; esta pista lo corrige.)"""
    texto = f" {_normalizar(texto)} "
    sugeridas = [p for p in PAQUETES.values() if p.get("patron") and p["patron"].search(texto)]
    if not sugeridas:
        return ""
    return "\n(Pista: usa " + "; ".join(f"la skill {p['nombre']} ({', '.join(p['herramientas'])})"
                                        for p in sugeridas) + ".)"

_cargar()
