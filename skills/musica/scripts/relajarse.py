"""Música para relajarse: una lista de canciones que el usuario programa y que Jarvis pone en orden
aleatorio cuando dice "Jarvis, estoy cansado" o "quiero relajarme".

Las canciones se buscan en YouTube al AGREGARLAS (se guarda el video exacto), así que al pedirlas suenan
al instante, sin buscar de nuevo ni esperar al modelo."""
import random
import re

from skills import DATOS, guardar_json, leer_json, responder_directo, skill
from skills.musica.scripts import musica

LISTA = DATOS / "musica_relajarse.json"  # [{"busqueda", "id", "titulo"}]
MAXIMO = 50  # YouTube arma la lista al vuelo con hasta 50 videos

FRASES_ULTRON = ["Agotado otra vez, humano. Previsible. Su música para relajarse, en orden aleatorio.",
                 "Los humanos y su necesidad de descansar. Aquí tiene su música; yo seguiré trabajando.",
                 "Recargue su frágil biología, humano. La música ya suena."]
FRASES = ["Entendido, señor. Un respiro le vendrá bien: le pongo su música para relajarse.",
          "Por supuesto, señor. Bájele un cambio; aquí tiene su música para relajarse.",
          "Como diga, señor. Su música para relajarse, en orden aleatorio. El trabajo puede esperar unos minutos."]

def _lista():
    return leer_json(LISTA, [])

def _separar(canciones):
    """'Clair de Lune, Weightless y River Flows in You' → tres canciones."""
    return [c.strip(" .\"'«»") for c in re.split(r",|;|\n|\s+y\s+(?=[A-ZÁÉÍÓÚÑ0-9])", canciones or "") if c.strip(" .\"'«»")]

SIN_CANCIONES = ("Con gusto le pondría música para relajarse, señor, pero aún no me ha dicho cuáles. Dígame, por "
                 "ejemplo: «agrega a mi música para relajarme Clair de Lune, Weightless de Marconi Union y "
                 "River Flows in You», y la próxima vez se las pongo en orden aleatorio.")

# Preguntas SOBRE la lista ("¿cuántas canciones hay en mi música para relajarme?"): muestran la lista, no la ponen.
# Caso real (13/11): esa pregunta ponía la música, porque llevaba "música para relajarme".
# agregar o quitar canciones lo hace el modelo con lista_relajarse: estas palabras no ponen ni muestran nada
CAMBIOS = "agrega|agregale|anade|anadele|mete|incluye|quita|quitale|borra|elimina|saca"
CONSULTA = (r"\b(?:cuantas|cuantos|cuales|que)\s+(?:canciones|temas|hay|tengo)|\blista\b|\b(?:ver|muestrame|mostrame|"
            r"ensename|dime|leeme|listame)\b|\bcanciones\s+(?:hay|tengo)\b")
_mostrada = {"hasta": 0.0}  # tras mostrar la lista, "pon la 2" elige de ella durante 10 minutos

def _poner(primera=None):
    """Pone la lista en orden aleatorio; si se eligió una canción, esa suena primero y luego las demás."""
    lista = _lista()
    edge = next((e for e in musica.EDGE if e.exists()), None)
    if not edge:
        return "Error: no encontré Microsoft Edge para reproducir la música."
    resto = [c for c in lista if not primera or c["id"] != primera["id"]]
    orden = ([primera] if primera else []) + random.sample(resto, len(resto))
    orden = orden[:MAXIMO]
    # watch_videos: YouTube arma una lista con esos videos, en ese orden (lo decide el código)
    url = "https://www.youtube.com/watch_videos?video_ids=" + ",".join(c["id"] for c in orden)
    return musica._reproducir(edge, url, orden[0]["titulo"])

@skill("Pone en orden aleatorio la música para relajarse que el usuario programó. Se usa sola cuando dice "
       "'estoy cansado', 'quiero relajarme' o 'necesito descansar'.", {}, aviso="Poniendo su música para relajarse",
       # (no si está ARMANDO la lista ni preguntando por ella: eso es lista_relajarse / ver_musica_relajarse)
       siempre_que=rf"^(?!.*\b(?:{CAMBIOS})\b)"
                   rf"(?!.*(?:{CONSULTA}))(?:.*?)"
                   r"(?:\b(?:estoy|me siento|ando|quede|me tienen|llegue)\s+(?:muy |super |re |bien |algo |tan |todo )?"
                   r"(?:cansad|agotad|estresad|fundid|reventad|rendid|exhaust)(?!\w*\s+(?:de|con)\s+(?:este|esta|estos|estas|ese|esa|"
                   r"esos|esas|el|la|los|las|tu|su)\b)|\b(?:quiero|necesito|voy a|me gustaria)\s+"
                   r"(?:relajarme|descansar|desconectarme|un descanso|una pausa|un respiro)|"
                   r"\bmusica (?:para|de) (?:relajarme|relajarse|descansar|relajacion)|\bmodo relax)")
def musica_para_relajarse():
    if not _lista():
        responder_directo(SIN_CANCIONES)
        return SIN_CANCIONES
    sonando = _poner()
    from nucleo import identidad
    texto = f"{random.choice(FRASES_ULTRON if identidad.es_ultron() else FRASES)}\n🎵 {sonando} ({len(_lista())} canciones en orden aleatorio)."
    responder_directo(texto)  # al instante, sin otra vuelta del modelo
    return texto

@skill("Muestra la lista de música para relajarse y pregunta si quiere poner alguna. Se usa sola con '¿cuántas "
       "canciones hay en mi música para relajarme?', '¿qué canciones tengo para relajarme?'.", {},
       aviso="Revisando su música para relajarse",
       siempre_que=rf"^(?!.*\b(?:{CAMBIOS})\b).*?(?:(?:{CONSULTA}).*\b(?:relaj\w*|descans\w*)|\b(?:relaj\w*)\b.*(?:{CONSULTA}))")
def ver_musica_relajarse():
    import time
    lista = _lista()
    if not lista:
        texto = "Aún no tiene canciones en su música para relajarse, señor. " + SIN_CANCIONES.split(". ", 1)[1]
        responder_directo(texto)
        return texto
    _mostrada["hasta"] = time.time() + 600
    texto = (f"Señor, tiene {len(lista)} {'canción' if len(lista) == 1 else 'canciones'} en su música para relajarse:\n"
             + "\n".join(f"{i}. {c['titulo']}" for i, c in enumerate(lista, 1))
             + "\n\n¿Quiere que le ponga alguna en particular? Dígame «pon la 2» o su nombre; o «ponlas todas» "
               "y suenan en orden aleatorio.")
    responder_directo(texto)
    return texto

@skill("Pone la canción que el usuario eligió por número de la lista de música para relajarse que se le acaba de "
       "mostrar ('pon la 2'). Se usa sola.", {}, aviso="Poniendo la canción", solo_codigo=True,
       # el número tiene que cerrar la frase: "ponme una canción de salsa" NO es "pon la 1"
       siempre_que=r"^\W*(?:(?:jarvis|ultron)\W*)?(?:(?:pon|ponme|ponla|reproduce|dale)\s+(?:me\s+)?(?:la\s+)?(?:cancion\s+)?"
                   r"(?:numero\s+|#\s*)?(?:\d{1,2}|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|"
                   r"primera|segunda|tercera|cuarta|quinta|ultima)|(?:pon|ponme)(?:las|los)?\s+todas)"
                   r"(?:\W+(?:por favor|porfa|jarvis|senor|de la lista|de mi lista))*\W*$")
def poner_cancion_elegida():
    import time
    from skills import sin_tildes, usuario
    if time.time() > _mostrada["hasta"]:
        return "(No aplica: no se acaba de mostrar la lista de música para relajarse. Responde con normalidad.)"
    lista = _lista()
    dicho = sin_tildes(usuario.get("texto") or "")
    if re.search(r"\btodas\b", dicho):
        texto = f"Como diga, señor. 🎵 {_poner()} ({len(lista)} canciones en orden aleatorio)."
        responder_directo(texto)
        return texto
    palabras = {"uno": 1, "una": 1, "primera": 1, "dos": 2, "segunda": 2, "tres": 3, "tercera": 3, "cuatro": 4,
                "cuarta": 4, "cinco": 5, "quinta": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10,
                "ultima": len(lista)}
    m = re.search(r"\b(\d{1,2}|" + "|".join(palabras) + r")\b", dicho)
    numero = int(m[1]) if m and m[1].isdigit() else palabras.get(m[1] if m else "", 0)
    if not 1 <= numero <= len(lista):
        texto = f"Su lista tiene {len(lista)} canciones, señor; dígame un número del 1 al {len(lista)}."
    else:
        elegida = lista[numero - 1]
        texto = (f"Con gusto, señor. 🎵 {_poner(elegida)}. Después siguen las demás de su música para relajarse, "
                 "en orden aleatorio.")
    _mostrada["hasta"] = 0.0
    responder_directo(texto)
    return texto

def _buscar_en_lista(lista, pedida):
    """La canción de la lista que el usuario nombró ('la 3' o parte del nombre), o None."""
    if pedida.isdigit():
        return lista[int(pedida) - 1] if 1 <= int(pedida) <= len(lista) else None
    puntaje = [(musica._parecido(pedida, f"{c['titulo']} {c['busqueda']}"), i) for i, c in enumerate(lista)]
    return lista[max(puntaje)[1]] if puntaje and max(puntaje)[0] >= 0.6 else None

@skill("Administra la música para relajarse del usuario: agregar o quitar canciones, poner UNA en particular de su "
       "lista, o ver cuáles hay. Úsala para 'agrega a mi música para relajarme…', 'quita … de mi música para "
       "relajarme', 'pon Weightless' (de esa lista).",
       {"accion": {"type": "string", "enum": ["agregar", "quitar", "poner", "ver"]},
        "canciones": {"type": "string", "description": "Las canciones TAL COMO las dijo el usuario, separadas por "
                                                       "comas (para poner: una sola, por nombre o número)"}},
       opcionales=("canciones",), aviso="Actualizando su música para relajarse", datos_externos=True)
def lista_relajarse(accion, canciones=""):
    lista = _lista()
    if accion == "ver":
        return ver_musica_relajarse()
    pedidas = _separar(canciones)
    if not pedidas:
        return "¿Qué canciones? Pregúntale al usuario cuáles."

    if accion == "poner":
        if not (elegida := _buscar_en_lista(lista, pedidas[0])):
            return (f"«{pedidas[0]}» no está en su música para relajarse. Si quiere otra canción cualquiera, usa "
                    "poner_musica; si quiere agregarla a la lista, pregúntale.")
        texto = (f"Con gusto, señor. 🎵 {_poner(elegida)}. Después siguen las demás de su música para relajarse, "
                 "en orden aleatorio.")
        responder_directo(texto)
        return texto

    if accion == "quitar":
        quitadas = []
        for pedida in pedidas:  # por número ("quita la 3") o por nombre
            if cancion := _buscar_en_lista(lista, pedida):
                lista.remove(cancion)
                quitadas.append(cancion["titulo"])
        guardar_json(LISTA, lista)
        if not quitadas:
            return f"No encontré {', '.join(pedidas)} en su música para relajarse. Nada cambió."
        return f"Quité de su música para relajarse: {'; '.join(quitadas)}. Quedan {len(lista)} canciones."

    # agregar: se busca cada una en YouTube y se guarda el video exacto
    agregadas, repetidas, dudosas, fallidas = [], [], [], []
    for pedida in pedidas:
        if len(lista) >= MAXIMO:
            fallidas.append(f"{pedida} (la lista ya tiene {MAXIMO}, el máximo)")
            continue
        try:
            video, titulo = musica._buscar(pedida)
        except Exception:
            fallidas.append(pedida)
            continue
        if any(c["id"] == video for c in lista):
            repetidas.append(titulo)
            continue
        lista.append({"busqueda": pedida, "id": video, "titulo": titulo})
        agregadas.append(titulo)
        if musica._parecido(pedida, titulo) < 0.6:
            dudosas.append(f"«{pedida}» → {titulo}")
    guardar_json(LISTA, lista)
    partes = []
    if agregadas:
        partes.append(f"Agregué a su música para relajarse: {'; '.join(agregadas)}. Ya tiene {len(lista)} canciones.")
    if repetidas:
        partes.append(f"Ya estaban: {'; '.join(repetidas)}.")
    if dudosas:
        partes.append(f"Revise si son las que quería: {'; '.join(dudosas)}.")
    if fallidas:
        partes.append(f"No encontré en YouTube: {', '.join(fallidas)}.")
    return " ".join(partes) or "No agregué nada."
