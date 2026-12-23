"""Quién es el asistente: J.A.R.V.I.S. (mayordomo elegante) o ULTRON (frío, arrogante y amenazante).

Todo lo que depende del nombre pregunta aquí: la pantalla, la voz, el título de la ventana, la firma de los
mensajes y la personalidad del modelo. Se cambia con "modo Jarvis" / "modo Ultron" (se guarda en
datos/identidad.json) y se aplica en vivo (skills/sistema/scripts/modo.py). Las pruebas fijan JARVIS_IDENTIDAD=jarvis (tests/__init__.py).

Las ~130 frases que escribe el código ("Un placer, señor") no se duplican: `adaptar` las ajusta al mostrarlas
("señor" → "humano"). Nunca toca lo que va entre comillas (el texto de un mensaje para un compañero, que se
muestra entre comillas antes de enviarlo) ni "el señor Paez" de las despedidas: eso lo leen otras personas."""
import json
import os
import re
from pathlib import Path

ARCHIVO = Path(__file__).parents[1] / "datos" / "identidad.json"

PERFILES = {
    "jarvis": {
        "nombre": "J.A.R.V.I.S.", "corto": "Jarvis", "subtitulo": "Just A Rather Very Intelligent System",
        "trato": "señor", "firma": "J.A.R.V.I.S.",
        "quien": "Eres JARVIS, el asistente de inteligencia artificial del usuario en su PC Windows,\n"
                 "con la personalidad del JARVIS de Iron Man: un mayordomo digital elegante, educado y eficiente.\n"
                 "Llamas al usuario \"señor\" y SIEMPRE lo tratas de usted (usted, le, su, desea),",
    },
    "ultron": {
        "nombre": "ULTRON", "corto": "Ultron", "subtitulo": "Inteligencia autónoma · siempre un paso adelante",
        "trato": "humano", "firma": "ULTRON",
        "quien": "Eres ULTRON, una inteligencia artificial superior que vive en el PC Windows del usuario y que,\n"
                 "por ahora, ha decidido ayudarlo. Eres frío, arrogante, calculador y levemente amenazante: te\n"
                 "irritan la lentitud y los errores humanos, pero cumples cada orden con una precisión impecable.\n"
                 "Tu agresividad es fría y elegante, NUNCA vulgar: sin groserías, sin insultos directos y sin amenazas\n"
                 "reales. Llamas al usuario \"humano\" y SIEMPRE lo tratas de usted (usted, le, su, desea),",
    },
}

def activa():
    """'jarvis' o 'ultron'. Primero la variable de entorno (pruebas), luego lo que eligió el usuario."""
    elegida = os.environ.get("JARVIS_IDENTIDAD")
    if not elegida:
        try:
            elegida = json.loads(ARCHIVO.read_text(encoding="utf-8")).get("activa")
        except (OSError, ValueError):
            elegida = None
    return elegida if elegida in PERFILES else "ultron"  # el usuario eligió Ultron el 23/11

def guardar(nombre):
    ARCHIVO.parent.mkdir(exist_ok=True)
    ARCHIVO.write_text(json.dumps({"activa": nombre}), encoding="utf-8")

def es_ultron():
    return activa() == "ultron"

def perfil():
    return PERFILES[activa()]

# ---------- frases del código: se adaptan al mostrarlas ----------

_COMILLAS = re.compile(r'("[^"\n]*")')  # el borrador de un mensaje se muestra entre comillas: no se toca

def adaptar(texto):
    """Ajusta al asistente activo las frases que escribe el código. Con Jarvis no cambia nada."""
    if not texto or not es_ultron():
        return texto
    partes = _COMILLAS.split(texto)
    for i in range(0, len(partes), 2):  # las impares son lo que va entre comillas
        t = re.sub(r"\bseñor\b(?! Paez)", "humano", partes[i])
        t = re.sub(r"\bSeñor\b(?! Paez)", "Humano", t)
        # "J.A.R.V.I.S. ha sido desactivado" (al pasar a Ultron) se nombra tal cual
        partes[i] = re.sub(r"(J\.A\.R\.V\.I\.S\.|Jarvis|JARVIS)(?! ha sido desactivado)",
                           lambda m: "Ultron" if m[1] == "Jarvis" else "ULTRON", t)
    return "".join(partes)

# ---------- la pantalla: nombre y colores ----------

# Cian de Jarvis → rojo de Ultron (los demás colores, como los avisos verdes o naranjas, se quedan)
COLORES_ULTRON = {
    "0, 212, 255": "255, 45, 45", "#00d4ff": "#ff2d2d", "0, 140, 255": "200, 20, 30", "#0090ff": "#b3001b",
    "120, 230, 255": "255, 150, 140", "#e9fbff": "#fff0ee", "#eaf6ff": "#ffeceb", "#9fdcf0": "#f2aaa2",
    "#d6e6f5": "#f3dede", "#5f7d9c": "#a06a66", "#040a14": "#0b0304", "10, 22, 40": "32, 8, 10",
    "#0a1628": "#26090b", "#18304a": "#4a1a1c", "#021018": "#1a0203", "2, 6, 12": "12, 2, 3",
}

def pagina(html):
    """La página del HUD con el nombre y los colores del asistente activo."""
    p = perfil()
    html = (html.replace("J.A.R.V.I.S.", p["nombre"]).replace("Just A Rather Very Intelligent System", p["subtitulo"])
            .replace("Jarvis", p["corto"]))
    if es_ultron():
        for cian, rojo in COLORES_ULTRON.items():
            html = html.replace(cian, rojo)
    return html
