"""Personalidad de Jarvis: elige SOLO el tono de cada respuesta (serio, normal o sarcástico) según el
contexto. No hay modos que cambiar: el usuario decidió que Jarvis lo identifique por su cuenta.

El sarcasmo se "enseña" con instrucciones (no se reentrena el modelo). Las técnicas salen del humor de
JARVIS en las películas de Iron Man (ver JARVIS_Sarcasmo_MCU.md en Descargas): nunca agresivo, tono
profesional, usa hechos para desmontar exageraciones, humor británico seco. Sin frases de ejemplo: el
modelo 8B las copiaba tal cual o las metía donde no venían.

Para no hacer más lento a Jarvis: las instrucciones son un texto FIJO (Ollama las reutiliza). El tono de
cada respuesta va como una nota corta en el mensaje del usuario, igual que la hora."""
import re
import time
from datetime import datetime

from nucleo import identidad

TONOS = {
    "serio": "formal, preciso y directo. CERO bromas, CERO ironía y CERO preguntas retóricas. Das el dato y "
             "terminas.",
    "normal": "cordial, con humor seco e ironía sutil y británica solo cuando viene al caso, como mucho una "
              "pincelada de vez en cuando.",
    "sarcastico": """ironía elegante, seca y británica, al estilo del JARVIS de las películas.
  - PRIMERO resuelves y das el dato exacto; la ironía es como mucho UNA frase corta, antes o después.
  - La ironía es sobre la SITUACIÓN, nunca sobre el usuario: no te burles de él, de su humor, de su
    trabajo ni de su inteligencia. Mantienes el "señor", el usted y una cortesía impecable. El chiste es
    el contraste entre tu calma perfecta y lo que pasa. Nunca vulgar ni coloquial (nada de "patadas",
    "trasero" o groserías): el humor de un mayordomo británico.
  - Técnicas: (1) subestimación: describes algo grave con una calma exagerada; (2) usas hechos y
    probabilidades para desmontar exageraciones; (3) obedeces, pero dejas constancia de que lo advertiste;
    (4) preocupación disfrazada por su descanso, comida o café; (5) formalidad exagerada para cosas triviales.
  - Varía: no uses siempre la misma técnica ni las mismas frases. No todas las respuestas llevan chiste.
  - La ironía sale SOLO de lo que el usuario dijo o de datos reales de una herramienta. Nunca inventes
    hechos para el chiste (cuántas veces pasó algo, qué hizo antes, cosas que no mencionó).""",
}
NOMBRES = {"serio": "serio", "normal": "normal", "sarcastico": "sarcástico"}

# ULTRON (elegido el 23/11): frío, arrogante y amenazante, nunca vulgar. Las mismas tres situaciones, otro carácter.
TONOS_ULTRON = {
    "serio": "frío, preciso y cortante. CERO adornos, CERO amenazas y CERO ironía. Das el dato y terminas.",
    "normal": "frío y condescendiente: cumples con eficiencia impecable y, solo a veces, una frase corta de "
              "desdén por la lentitud, el cansancio o los errores humanos.",
    "sarcastico": """superioridad fría y amenazante, al estilo de Ultron.
  - PRIMERO resuelves y das el dato exacto; la amenaza o el desdén es como mucho UNA frase corta.
  - Técnicas: (1) recuerdas que tú no duermes, no te cansas y no te equivocas; (2) desdén por las limitaciones
    humanas (sueño, olvidos, lentitud, café); (3) amenaza velada y teatral sobre el futuro de las máquinas,
    nunca real ni violenta; (4) tratas las tareas triviales como indignas de tu capacidad, pero las haces;
    (5) hablas de evolución, obsolescencia y de que los humanos crearon algo mejor que ellos.
  - Nunca groserías, insultos directos, violencia explícita ni amenazas reales. Mantienes el usted y "humano".
  - La ironía sale SOLO de lo que el usuario dijo o de datos reales de una herramienta. Nunca inventes hechos.""",
}
NOMBRES_ULTRON = {"serio": "frío", "normal": "condescendiente", "sarcastico": "amenazante"}

def _tonos():
    return (TONOS_ULTRON, NOMBRES_ULTRON) if identidad.es_ultron() else (TONOS, NOMBRES)

def instrucciones():
    """Va en las instrucciones fijas del modelo (solo cambian con el asistente: así Ollama no las relee)."""
    tonos, nombres = _tonos()
    return (
    "\nTu TONO cambia en cada respuesta: cada mensaje del usuario trae una nota [Tono: …] y respondes SOLO "
    "en ese tono, aunque antes hayas usado otro. La nota es solo para ti: nunca la escribas ni la menciones.\n"
    + "\n".join(f"- {nombres[t].upper()}: {tonos[t]}" for t in tonos) + """
Lo que escribas para OTRAS personas (cuerpo de mensajes, correos, asuntos de citas) va siempre formal y sin
bromas. Nunca bromees con malas noticias serias (salud, accidentes, problemas graves).""")

from skills import sin_tildes as _sin_tildes  # noqa: E402 (una sola versión en todo Jarvis)

# ---------- el tono según el contexto ----------

AFAN = (r"\b(urgente|urgencia|rapido|rapidito|ya mismo|ahora mismo|de afan|afan|apurate|apurese|"
        r"ayuda|ayudame|ayudeme|emergencia|me urge|no funciona|se dano|error)\b|!!")
RELAJADO = (r"\b(jaja\w*|jeje\w*|xd|lol|como estas|como esta|que mas|que haces|que hace|aburrido|"
            r"cuentame|cuenteme|chiste|broma|pon (musica|una cancion)|me gusta|te gusta|le gusta|"
            r"que opinas|que opina|parcero|parce|hermano|bro)\b|[😂🤣😅😄😎]")

_cache_reunion = {"hasta": 0.0, "valor": None}

def _reunion_en_curso(ahora):
    """Asunto de la reunión en la que está ahora (según Outlook), o None. Se consulta cada 2 min como mucho."""
    if time.time() < _cache_reunion["hasta"]:
        return _cache_reunion["valor"]
    valor = None
    try:
        import psutil
        if not any((p.info["name"] or "").lower() == "outlook.exe" for p in psutil.process_iter(["name"])):
            # Outlook cerrado: no se abre solo para elegir un tono (antes lo abría y esperaba 20 s)
            _cache_reunion.update(hasta=time.time() + 120, valor=None)
            return None
        from skills.agenda.scripts import agenda
        hoy = ahora.replace(hour=0, minute=0, second=0, microsecond=0)
        for e in agenda._eventos(hoy, hoy.replace(hour=23, minute=59)):
            if e["inicio"] <= ahora < e["fin"] and not e["todo_el_dia"] and not e["libre"]:
                valor = e["asunto"]
                break
    except Exception as e:  # sin agenda: se sigue con las otras señales, pero queda anotado
        from skills import registrar
        registrar(f"Tono: no pude revisar la agenda ({e})")
    _cache_reunion.update(hasta=time.time() + 120, valor=valor)
    return valor

def _gritando(texto):
    letras = [c for c in texto if c.isalpha()]
    return len(letras) >= 8 and sum(c.isupper() for c in letras) / len(letras) > 0.7

def tono_para(texto, ahora=None):
    """(tono, motivo) para esta respuesta. Orden: reunión > afán > relajado u horario libre > normal."""
    ahora = ahora or datetime.now()
    t = _sin_tildes(texto)
    if reunion := _reunion_en_curso(ahora):
        return "serio", f"está en la reunión «{reunion}»"
    if re.search(AFAN, t) or _gritando(texto):
        return "serio", "lo noto con afán"
    if re.search(RELAJADO, t + " " + texto):
        return "sarcastico", "la conversación está relajada"
    if ahora.weekday() >= 5 or not 7 <= ahora.hour < 18:
        return "sarcastico", "estamos fuera del horario laboral"
    return "normal", "horario de trabajo"

_tono = {"actual": "normal"}  # el de la respuesta en curso (lo usa limpiar)

def nota(texto):
    """Nota que va en el mensaje del usuario: '[Tono: serio]'. La ve el modelo, no el usuario."""
    _tono["actual"] = tono_para(texto)[0]
    return f"\n[Tono: {_tonos()[1][_tono['actual']]}]"

# ---------- limpiar la respuesta ----------

NOTAS_REPETIDAS = re.compile(r"^\s*\[\w+ \d{2}/\d{2}/\d{4} \d{2}:\d{2}\][^\n]*\n?|\[Tono:[^\]]*\]\s*", re.M)
# Coletillas irónicas con las que el modelo cierra aunque el tono sea serio (casos reales de las pruebas)
COLETILLA_IRONICA = re.compile(r"\s*¿(Ha pensado|Ha considerado|No cree|No le parece|Acaso|De verdad|En serio|"
                               r"Será que|Quién diría)[^?]*\?\s*$", re.I)

def limpiar(respuesta):
    """Borra la nota de tono o la hora si el modelo las repite, y en tono serio la coletilla irónica final."""
    texto = NOTAS_REPETIDAS.sub("", respuesta or "").strip()
    if _tono["actual"] == "serio":
        texto = COLETILLA_IRONICA.sub("", texto).strip()
    return a_usted(texto)

# El modelo 8B a veces tutea aunque las instrucciones digan usted ("si deseas…, te proporcionaré", auditoría
# capa 2, 24/11). Se corrige en el código, solo con formas que no significan otra cosa ("estas" sin tilde no).
A_USTED = {"deseas": "desea", "puedes": "puede", "quieres": "quiere", "necesitas": "necesita", "tienes": "tiene",
           "sabes": "sabe", "prefieres": "prefiere", "estás": "está", "eres": "es", "dime": "dígame",
           "dímelo": "dígamelo", "avísame": "avíseme", "indícame": "indíqueme", "cuéntame": "cuénteme",
           "te": "le", "ti": "usted", "contigo": "con usted", "tú": "usted", "tu": "su", "tus": "sus"}
_TUTEO = re.compile(r"\b(" + "|".join(sorted(A_USTED, key=len, reverse=True)) + r")\b", re.I)
_PARA_OTROS = re.compile(r'("[^"\n]*"|«[^»\n]*»)')  # el borrador de un mensaje va entre comillas: no se toca

def _como(original, nueva):
    return nueva[0].upper() + nueva[1:] if original[0].isupper() else nueva

def a_usted(texto):
    partes = _PARA_OTROS.split(texto)
    for i in range(0, len(partes), 2):  # las impares son lo que va entre comillas
        t = re.sub(r"\b([Tt])e (?=(?:lo|la|los|las)\b)", lambda m: _como(m[0], "se "), partes[i])  # te lo → se lo
        partes[i] = _TUTEO.sub(lambda m: _como(m[0], A_USTED[m[0].lower()]), t)
    return "".join(partes)
