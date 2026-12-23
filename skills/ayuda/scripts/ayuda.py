"""Instructivo de Jarvis: qué sabe hacer y con qué frases. Lo arma el código con los campos `titulo` y
`comandos` del SKILL.md de cada skill, así que una skill nueva aparece sola en el instructivo.

"Jarvis, ¿qué puedes hacer?" → todas las skills con 2 ejemplos cada una (al instante, sin el modelo).
"Ayuda de agenda", "comandos de música", "¿qué puedes hacer con el clima?" → todos los comandos de esa skill."""
import re

from skills import PAQUETES, responder_directo, sin_tildes, skill, usuario

# Orden del instructivo: lo del día a día primero. Las que no estén aquí van al final (skills nuevas).
ORDEN = ["resumen", "agenda", "mensajes", "recordatorios", "memoria", "clima", "noticias", "web", "pantalla",
         "excel", "powerbi", "office", "musica", "aprender", "git", "sistema", "ayuda"]
# Cómo puede nombrar el usuario cada skill (además de su nombre y sus palabras clave)
OTROS_NOMBRES = {"agenda": "calendario reuniones citas invitaciones", "mensajes": "teams correo mensaje",
                 "musica": "canciones relajarme", "aprender": "ingles quiz palabra", "powerbi": "power bi tablero",
                 "office": "word powerpoint presentacion documento correos", "sistema": "pc computador abrir",
                 "pantalla": "error ventana leer", "web": "internet buscar", "git": "github repositorio",
                 "recordatorios": "recordatorio recuerdame", "memoria": "recuerda", "resumen": "dia manana",
                 "excel": "archivo csv"}

def _con_comandos():
    con = {n: p for n, p in PAQUETES.items() if p.get("comandos")}
    return [con[n] | {"carpeta": n} for n in ORDEN if n in con] + \
           [p | {"carpeta": n} for n, p in con.items() if n not in ORDEN]

def _cual(texto):
    """La skill que nombró el usuario en '… de agenda', '… con el clima', o None."""
    t = f" {sin_tildes(texto)} "
    mejor, puntos = None, 0
    for p in _con_comandos():
        nombres = {p["carpeta"], sin_tildes(p["nombre"])} | set(OTROS_NOMBRES.get(p["carpeta"], "").split())
        nombres |= {c for c in p.get("claves", []) if len(c) > 3}
        nombres |= {sin_tildes(w) for w in re.findall(r"\w{4,}", p.get("titulo", ""))}
        n = sum(1 for nombre in nombres if re.search(rf"\b{re.escape(nombre)}\b", t))
        if n > puntos:
            mejor, puntos = p, n
    return mejor

def _general():
    from nucleo import identidad
    lineas = [f"📘 Instructivo de {identidad.perfil()['nombre']}. Hábleme normal; estas son algunas frases que entiendo:\n"]
    for p in _con_comandos():
        if p["carpeta"] == "ayuda":
            continue
        ejemplos = " · ".join(f"«{c}»" for c in p["comandos"][:2])
        lineas.append(f"{p['titulo']}: {ejemplos}")
    lineas.append("\nPara ver todos los comandos de una: «ayuda de agenda», «comandos de música», "
                  "«¿qué puedes hacer con Power BI?»…")
    return "\n".join(lineas)

def _detalle(p):
    # la descripción está escrita para el modelo ("…del usuario. Úsala cuando…"): se adapta para el usuario
    que = p["descripcion"].split(" Úsala")[0].rstrip(".")
    que = re.sub(r"\s+del usuario\b", "", que).replace(" al usuario", " a usted").replace("el usuario", "usted")
    return (f"{p['titulo']} — {que}.\n\n"
            + "\n".join(f"• «{c}»" for c in p["comandos"])
            + "\n\nNo hace falta decirlo exacto: con sus palabras también le entiendo.")

@skill("Instructivo de Jarvis.", {}, aviso="Preparando el instructivo", solo_codigo=True,
       # al comienzo y corto ("ayuda", "ayuda de agenda"): "necesito ayuda con el Excel del consumo" es una tarea
       siempre_que=r"^\W*(?:(?:jarvis|ultron)\W*)?(?:ayuda|instructivo|comandos|manual|menu)(?:\s+(?:de|del|con|para|sobre)"
                   r"\s+(?:la |el |los |las |mi |mis )?[a-z ]{2,25})?\W*$|"
                   r"\b(?:que (?:puedes|sabes) hacer|que mas (?:puedes|sabes) hacer|que comandos|lista de comandos|"
                   r"instructivo|como te uso|que skills tienes|cuales son tus (?:comandos|funciones|skills|habilidades))\b")
def instructivo():
    dicho = sin_tildes(usuario.get("texto") or "")
    # "¿qué puedes hacer con el clima?", "ayuda de agenda" → solo esa skill
    pedido = re.search(r"\b(?:de|del|con|para|sobre|en)\s+(?:la |el |los |las |mi |mis )?(.+?)\W*$", dicho)
    elegida = _cual(pedido[1]) if pedido else None
    texto = _detalle(elegida) if elegida else _general()
    responder_directo(texto)
    return texto
