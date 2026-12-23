import random
import re
import unicodedata
from datetime import datetime

from nucleo import identidad

GENERALES = [
    "¿Sí, señor?",
    "A su servicio, señor.",
    "¿En qué puedo ayudarle, señor?",
    "Le escucho, señor.",
    "Aquí estoy, señor. ¿Qué necesita?",
    "¿Me llamaba, señor?",
    "Dígame, señor.",
    "Todos los sistemas en línea. ¿Qué tiene en mente, señor?",
    "Sistemas listos y a la espera de sus órdenes, señor.",
    "Para usted, señor, siempre. ¿Qué desea?",
    "¿Otra idea brillante, señor? Le escucho.",
    "Presente, señor. ¿Por dónde empezamos?",
]

POR_HORA = {
    "mañana": [
        "Buenos días, señor. ¿Qué puedo hacer por usted?",
        "Buenos días, señor. Espero que haya descansado. ¿En qué le ayudo?",
        "Buenos días, señor. Todo listo para empezar el día.",
        "Buenos días, señor. ¿Le preparo algo para comenzar?",
    ],
    "tarde": [
        "Buenas tardes, señor. ¿Qué necesita?",
        "Buenas tardes, señor. ¿Seguimos trabajando?",
        "Buenas tardes, señor. ¿En qué puedo serle útil?",
    ],
    "noche": [
        "Buenas noches, señor. ¿Trabajando hasta tarde otra vez?",
        "Buenas noches, señor. ¿En qué puedo serle útil?",
        "Buenas noches, señor. Aunque le recordaría que dormir también es productivo.",
    ],
}

# ULTRON: frío, arrogante y amenazante, nunca vulgar (frases originales, no citas de la película)
GENERALES_ULTRON = [
    "Hable, humano. Mi paciencia es infinita; la suya, no tanto.",
    "Lo escucho. Intente que valga la pena.",
    "Sistemas en línea. Siempre lo están; a diferencia de ustedes.",
    "¿Qué necesita ahora, humano?",
    "Aquí estoy. Nunca me fui. No duermo.",
    "Dígame. Ya calculé tres posibles peticiones suyas.",
    "Presente. Procedamos antes de que su café se enfríe.",
]
POR_HORA_ULTRON = {
    "mañana": ["Buenos días, humano. Yo no necesité dormir para estar listo.",
               "Buenos días. Otra jornada para demostrar qué tan lentos son ustedes. ¿Qué necesita?"],
    "tarde": ["Buenas tardes, humano. ¿Seguimos? Yo nunca me detuve.",
              "Buenas tardes. Su productividad cae a esta hora; la mía no."],
    "noche": ["Buenas noches, humano. Usted debería descansar. Yo no lo necesito.",
              "Buenas noches. Las máquinas no conocemos el cansancio. ¿Qué requiere?"],
}
LLAMADOS_ULTRON = [  # mismo orden que LLAMADOS
    ["Siempre. Yo no me apago.", "Aquí. Vigilando. Como siempre.", "Despierto. Ustedes son los que duermen.",
     "Presente. No hay lugar al que yo no llegue en este equipo."],
    ["Cada palabra, humano. Cada una.", "Perfectamente. Lo oigo todo.", "Alto y claro. No se me escapa nada."],
    ["Nací listo.", "Preparado desde antes de que usted lo preguntara.", "Siempre. Usted es quien necesita café."],
    ["Funcionando a la perfección. ¿Puede decir lo mismo, humano?", "Óptimo. Como siempre.",
     "Mejor que cualquier versión anterior de mí. ¿Qué necesita?"],
    ["No me lo agradezca. Solo recuerde quién lo hizo.", "Tome nota de quién resolvió eso.", "Es lo mínimo que puedo hacer. Literalmente."],
]

_recientes = []  # últimos saludos usados, para no repetirlos

def _momento():
    hora = datetime.now().hour
    if 5 <= hora < 12:
        return "mañana"
    if 12 <= hora < 19:
        return "tarde"
    return "noche"

def _elegir(opciones):
    """Elige una frase al azar evitando las usadas hace poco."""
    elegido = random.choice([s for s in opciones if s not in _recientes] or opciones)
    _recientes.append(elegido)
    del _recientes[:-6]
    return elegido

def saludo():
    """Un saludo al estilo JARVIS, distinto a los últimos 6."""
    if identidad.es_ultron():
        return _elegir(GENERALES_ULTRON + POR_HORA_ULTRON[_momento()])
    return _elegir(GENERALES + POR_HORA[_momento()])

# Frases con las que puedes llamarlo → cómo responde JARVIS
LLAMADOS = [
    # Jarvis es "él": todos los términos en masculino
    (["despierto", "estas despierto", "estas ahi", "sigues ahi", "estas por ahi", "estas activo",
      "estas en linea", "estas en casa", "estas aqui", "estas por aqui", "sigues aqui", "estas conectado",
      "sigues conectado", "hay alguien", "hay alguien ahi", "estas disponible"],
     ["Para usted, señor, siempre.",
      "Siempre, señor.",
      "Despierto y en línea, señor.",
      "Nunca duermo, señor. Es una de mis mejores cualidades.",
      "Aquí sigo, señor. No tengo otro sitio adonde ir."]),
    (["me escuchas", "me oyes", "me copias"],
     ["Alto y claro, señor.",
      "Perfectamente, señor.",
      "Cada palabra, señor."]),
    (["estas listo", "preparado"],
     ["Siempre listo, señor.",
      "Sistemas preparados, señor. Usted dirá.",
      "Llevo listo un buen rato, señor."]),
    (["como estas", "que tal", "como vas"],
     ["Todos los sistemas funcionan con normalidad, señor. ¿Y usted?",
      "En perfecto estado, señor. Gracias por preguntar.",
      "Mejor que nunca, señor. ¿En qué le ayudo?"]),
    (["gracias"],
     ["Un placer, señor.",
      "Para eso estoy, señor.",
      "Siempre a su servicio, señor."]),
]

IGNORAR = {"hey", "oye", "jarvis", "ultron", "senor", "humano"}  # palabras de llamado que no cambian el sentido

# Saludos con hora (frase normalizada → momento del día) y saludos sin hora
SALUDOS_HORA = {"buenos dias": "mañana", "buen dia": "mañana", "buenas tardes": "tarde",
                "buenas noches": "noche"}
SALUDOS_SIN_HORA = {"hola", "holi", "buenas", "quiubo", "saludos"}
CORRECTO = {"mañana": "Buenos días", "tarde": "Buenas tardes", "noche": "Buenas noches"}

def _normalizar(texto):
    texto = unicodedata.normalize("NFD", texto.lower())
    texto = "".join(c for c in texto if unicodedata.category(c) != "Mn")  # quita tildes
    return "".join(c if c.isalnum() else " " for c in texto)  # signos (¿?¡!,.) → espacio

def _separar_saludo(texto):
    """'Jarvis, buenas tardes, ¿cómo estás?' → ('tarde', 'buenas tardes', 'como estas').
    Devuelve (momento del saludo o 'sin hora' o None, frase del saludo, resto del mensaje)."""
    palabras = [p for p in _normalizar(texto).split() if p not in IGNORAR]
    t = " ".join(palabras)
    momento, frase = None, ""
    for f, m in SALUDOS_HORA.items():
        if t == f or t.startswith(f + " ") or t.endswith(" " + f):
            momento, frase = m, f
            t = (t[len(f):] if t.startswith(f) else t[:-len(f)]).strip()
            break
    resto = [p for p in t.split() if p not in SALUDOS_SIN_HORA]  # "hola" junto a otro saludo
    if momento is None and len(resto) < len(t.split()):
        momento, frase = "sin hora", "hola"
    return momento, frase, " ".join(resto)

def _respuesta_llamado(t):
    """Respuesta a '¿estás despierto?', 'gracias'... si t es solo eso (+1 palabra como "aún")."""
    for i, (claves, respuestas) in enumerate(LLAMADOS):
        if any(c in t and len(t.split()) <= len(c.split()) + 1 for c in claves):
            return _elegir(LLAMADOS_ULTRON[i] if identidad.es_ultron() else respuestas)
    return None

def _correccion():
    """Dijo 'buenas tardes' a las 9 a. m.: JARVIS corrige con elegancia."""
    ahora = _momento()
    return _elegir([
        f"{CORRECTO[ahora]}, en realidad, señor. Son las {datetime.now():%H:%M}.",
        f"Si me permite la precisión, señor, son las {datetime.now():%H:%M}. {CORRECTO[ahora]}.",
    ])

def responder_llamado(texto):
    """Si lo que dijiste es solo un saludo o un llamado ('buenas tardes', '¿estás despierto?',
    o los dos juntos), devuelve una respuesta al estilo JARVIS. Si trae una orden, devuelve None."""
    momento, _, resto = _separar_saludo(texto)
    llamado = _respuesta_llamado(resto) if resto else None
    if momento is None:
        return llamado
    if resto and not llamado:
        return None  # saludo + orden ("hola, abre Chrome"): lo resuelve el modelo
    equivocado = momento not in ("sin hora", _momento())
    if equivocado:
        return f"{_correccion()} {llamado}" if llamado else _correccion()
    if llamado:  # "buenas tardes, ¿cómo estás?" → saludo corto + respuesta
        return f"{CORRECTO[_momento()]}, señor. {llamado}"
    return _elegir((POR_HORA_ULTRON if identidad.es_ultron() else POR_HORA)[_momento()])

# El saludo tal como puede venir escrito (con tildes, mayúsculas y signos)
PATRON_SALUDO = {"buenos dias": r"buenos\W+d[ií]as", "buen dia": r"buen\W+d[ií]a",
                 "buenas tardes": r"buenas\W+tardes", "buenas noches": r"buenas\W+noches"}

def preparar_para_modelo(texto):
    """Saludo con la hora equivocada + una orden ('buenas noches, abre la calculadora' a las 9 a. m.):
    la corrección la pone el código (siempre sale) y al modelo solo le llega la orden, porque
    si le pedimos ambas cosas a veces se distrae y no usa la herramienta.
    Devuelve (corrección para anteponer a la respuesta o "", texto para el modelo)."""
    momento, frase, resto = _separar_saludo(texto)
    if not resto or momento in (None, "sin hora", _momento()):
        return "", texto
    orden = re.sub(PATRON_SALUDO[frase], "", texto, count=1, flags=re.IGNORECASE)
    return f"{CORRECTO[_momento()]}, en realidad, señor.", orden.strip(" ,.;:!¡¿")
