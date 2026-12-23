import ctypes
import json
import os
import random
import re
import time
import urllib.parse
from datetime import date

from nucleo import identidad
from nucleo.saludos import CORRECTO, _momento
import skills
from skills import DATOS, preguntar, segundo_plano, skill
from skills.mensajes.scripts.personas import NoEncontrada, buscar

# Jarvis escribe como el mayordomo del señor: habla con la otra persona en nombre del usuario.
# Como en una conversación real, por etapas: el primer mensaje del día lleva el SALUDO, los
# siguientes solo lo que hay que decir, y cuando el señor termina la conversación se envían las
# GRACIAS y la DESPEDIDA. Esas partes las pone el código; el modelo solo escribe el cuerpo.
# El nombre del señor aparece una vez, en la despedida, para no sonar repetitivo.
REMITENTE = "el señor Paez"
SENOR = REMITENTE[0].upper() + REMITENTE[1:]  # "El señor Paez" al comienzo de una frase

SALUDOS = [
    "{hola}, {nombre}. Espero que se encuentre muy bien.",
    "{hola}, {nombre}. Reciba un cordial saludo.",
    "{hola}, {nombre}. Espero que esté teniendo una buena jornada.",
]
GRACIAS = [
    "De antemano, muchas gracias por su atención y colaboración.",
    "Le agradezco mucho su amable colaboración.",
    "Su ayuda es muy valiosa; muchas gracias de antemano.",
]
DESPEDIDAS = [
    "{senor} se despide cordialmente de usted.",
    "Sin otro particular, {remitente} se despide cordialmente.",
    "Reciba una cordial despedida de parte {del_remitente}.",
]
def firma():
    return f"Att: {identidad.perfil()['firma']}"  # en TODOS los mensajes (pedido del señor, 17/11); ULTRON desde el 23/11

# Mensaje para el propio señor ("envíame un recordatorio"): JARVIS le habla a él directamente,
# así que no se agradece ni se despide "de parte del señor Paez".
SALUDOS_A_MI = [
    "{hola}, señor Paez. Le dejo esta nota, como me pidió.",
    "{hola}, señor Paez. Aquí tiene lo que me pidió recordarle.",
    "{hola}, señor Paez.",
]
DESPEDIDAS_A_MI = [
    "Quedo atento a sus indicaciones, señor.",
    "Siempre a su servicio, señor.",
    "Para usted, señor, siempre.",
]

# Etapas de la conversación con una persona
INICIO, SEGUIMIENTO, CIERRE, COMPLETO = "inicio", "seguimiento", "cierre", "completo"
PARTES = {INICIO: ("saludo", "cuerpo", "firma"),            # primer mensaje del día
          SEGUIMIENTO: ("cuerpo", "firma"),                 # la conversación sigue
          CIERRE: ("cuerpo", "gracias", "despedida", "firma"),  # el señor termina la conversación
          COMPLETO: ("saludo", "cuerpo", "gracias", "despedida", "firma")}  # correo o todo de una vez

# El modelo a veces mete en el cuerpo su propio saludo o despedida ("Le escribo para saludarle
# cordialmente. … se despide …"): esas frases se quitan, las pone el código en su momento
RELLENO = re.compile(r"saludarl|^saludos\b|un cordial saludo|le saluda|espero que (se encuentre|este )|"
                     r"buen[oa]s? (dias?|tardes|noches)|se despide|despedida|hasta (luego|pronto)|"
                     r"de antemano|su ayuda es muy valiosa|amable colaboracion|atencion y colaboracion|"
                     r"^(muchas )?gracias por su (colaboracion|atencion|ayuda)\.?$|jarvis|ultron|"  # y su firma
                     # el tono de Ultron ("humano…") nunca llega a un compañero; "recursos/talento humano" sí
                     r"(?<!recursos )(?<!talento )\bhumanos?\b")

# En lo que dijo el usuario: ¿termina la conversación? ¿trae algo que decir además de saludar?
PIDE_DESPEDIDA = re.compile(r"despid|despedida|termin[eo]|cierra|ya acab|hasta luego|chao")
TRAE_CONTENIDO = re.compile(r"\bque\b|\bpor\b|:|\bdile\b|\bdigale\b|necesit|\bpid|pregunt|recuerd|"
                            r"inform|avis|solicit|envi[ae]le (el|la|los|las|un|una)")

from skills import sin_tildes as _sin_tildes  # noqa: E402 (una sola versión en todo Jarvis)

def limpiar_cuerpo(cuerpo):
    frases = re.split(r"(?<=[.!?])\s+", cuerpo.strip())
    # sin puntos para reconocer la firma "Att: J.A.R.V.I.S." y sin "—" para que "^saludos" funcione
    return " ".join(f for f in frases
                    if f and not RELLENO.search(_sin_tildes(f).replace(".", "").strip(" —-,")))

def componer(nombre, cuerpo="", a_mi=False, etapa=COMPLETO):
    """Las partes del mensaje según la etapa (ver PARTES) → lista de párrafos.
    a_mi=True: el mensaje es para el propio señor Paez (saludo y despedida para él, sin gracias)."""
    hola = CORRECTO[_momento()]  # Buenos días / Buenas tardes / Buenas noches
    cuerpo = limpiar_cuerpo(cuerpo)
    if a_mi:
        saludo = random.choice(SALUDOS_A_MI).format(hola=hola)
        return [p for p in (saludo, cuerpo, random.choice(DESPEDIDAS_A_MI), firma()) if p]
    datos = {"hola": hola, "nombre": nombre, "senor": SENOR, "remitente": REMITENTE,
             "del_remitente": "del" + REMITENTE.removeprefix("el")}  # "del señor Paez"
    partes = {"saludo": random.choice(SALUDOS).format(**datos), "cuerpo": cuerpo,
              "gracias": random.choice(GRACIAS), "despedida": random.choice(DESPEDIDAS).format(**datos),
              "firma": firma()}
    if not nombre:  # solo se tiene el correo: "Buenos días. Reciba un cordial saludo."
        partes["saludo"] = partes["saludo"].replace(", .", ".")
    # Si el cuerpo ya agradece algo concreto ("Le escribo para agradecerle su ayuda con…"),
    # no se repite el agradecimiento fijo
    if re.search(r"agradec|gracias", cuerpo.lower()):
        partes["gracias"] = ""
    return [partes[p] for p in PARTES[etapa] if partes[p]]

# ---------- en qué etapa va la conversación con cada persona (se recuerda al reabrir Jarvis) ----------

CONVERSACIONES = DATOS / "conversaciones.json"

def _conversaciones():
    try:
        return json.loads(CONVERSACIONES.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}

def conversacion_abierta(correo):
    """¿Ya se saludó hoy a esta persona y no se ha despedido?"""
    c = _conversaciones().get(correo.lower())
    return bool(c and c["abierta"] and c["fecha"] == f"{date.today()}")

def _anotar(correo, etapa):
    datos = _conversaciones()
    datos[correo.lower()] = {"fecha": f"{date.today()}", "abierta": etapa in (INICIO, SEGUIMIENTO)}
    CONVERSACIONES.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")

@skill("Redacta un mensaje para una persona de la empresa o para el propio usuario (\"envíame un "
       "mensaje recordándome…\") por Teams o correo, se lo muestra al "
       "usuario y le pregunta si lo envía; si dice que sí, Jarvis lo envía. JARVIS habla en nombre "
       "del señor Paez. El saludo (al empezar la conversación) y las gracias y la despedida (al "
       "terminarla) se agregan solos.",
       {"para": {"type": "string", "description": "Nombre de la persona (ej: 'Andrés Gómez') o su correo. "
                                                "'yo' si el mensaje es para el propio usuario (el señor Paez)"},
        "cuerpo": {"type": "string",
                   "description": "SOLO lo que el usuario quiere comunicar, SIN nombrar al señor Paez "
                                  "(su nombre ya va en la despedida), ej: 'Le escribo para solicitarle el "
                                  "reporte de combustible de octubre.' Sin saludo, sin gracias y sin "
                                  "despedida. Vacío si solo quiere saludar, agradecer o despedirse."},
        "medio": {"type": "string", "enum": ["teams", "correo"],
                  "description": "teams (por defecto) o correo si el usuario pidió correo"},
        "asunto": {"type": "string", "description": "Solo para correo: asunto corto"}},
       opcionales=("cuerpo", "medio", "asunto"), aviso="Redactando el mensaje")
def redactar_mensaje(para, cuerpo="", medio="teams", asunto="", despedirse=None):
    # La etapa se decide con las palabras del USUARIO, no del modelo (el modelo marcaba despedida
    # en todos los mensajes e inventaba un cuerpo cuando solo se pedía saludar)
    dicho = _sin_tildes(skills.usuario["texto"])
    if despedirse is None:
        despedirse = bool(PIDE_DESPEDIDA.search(dicho))
    if dicho and not TRAE_CONTENIDO.search(dicho):
        cuerpo = ""  # "salúdame a Kevin", "despídete de Kevin": solo las partes fijas
    try:
        persona = buscar(para)
    except NoEncontrada as e:
        return str(e)
    if not persona["correo"]:
        return f"Encontré a {persona['nombre']}, pero no tiene correo en el directorio."
    primer_nombre = persona["nombre"].split()[0] if "@" not in persona["nombre"] else ""
    abierta = conversacion_abierta(persona["correo"])
    if medio == "correo" or persona.get("yo"):
        etapa = COMPLETO  # un correo (o una nota para él mismo) va completo de una vez
    elif despedirse:
        etapa = CIERRE if abierta else COMPLETO  # sin saludo previo hoy: saludo y despedida juntos
    else:
        etapa = SEGUIMIENTO if abierta else INICIO
    if etapa == SEGUIMIENTO and not limpiar_cuerpo(cuerpo):
        return (f"Ya saludó hoy a {persona['nombre']} y la conversación sigue abierta: pregúntale al "
                "usuario qué quiere decirle, o si quiere despedirse (despedirse=true).")
    parrafos = componer(primer_nombre, cuerpo, a_mi=persona.get("yo", False), etapa=etapa)

    if medio == "correo":
        texto = "\n\n".join(parrafos)
        asunto = asunto or f"Mensaje de parte del{REMITENTE.removeprefix('el')}"
        enviar = lambda: _enviar_correo(persona, asunto, texto)
        como = f"por correo (asunto: {asunto})"
    else:
        texto = " ".join(parrafos)  # un solo párrafo: en Teams un salto de línea lo enviaría a medias

        def enviar():
            resultado = _enviar_teams(persona, texto)
            if resultado.startswith("Enviado") and not persona.get("yo"):
                _anotar(persona["correo"], etapa)  # para saber si el próximo lleva saludo o no
            return resultado
        como = "por Teams" + {INICIO: " (saludo; las gracias y la despedida van cuando usted termine "
                                      "la conversación)",
                              SEGUIMIENTO: " (la conversación sigue)",
                              CIERRE: " (gracias y despedida: cierra la conversación)"}.get(etapa, "")
    # Jarvis lo muestra tal cual y el "sí" del usuario lo resuelve el código (ver skills.preguntar)
    destinatario = f"usted ({persona['nombre']})" if persona.get("yo") else persona["nombre"]
    preguntar(f"Este es el mensaje para {destinatario} {como}:\n\n\"{texto}\"\n\n"
              "¿Desea que lo envíe, señor?", al_si=enviar)
    return f"Mensaje redactado para {persona['nombre']}; se le mostró al usuario y se le preguntó si enviarlo."

def _enviar_correo(persona, asunto, texto):
    from skills.agenda.scripts.agenda import _outlook
    correo = _outlook().CreateItem(0)  # 0 = correo
    correo.To = persona["correo"]
    correo.Subject = asunto
    correo.Body = texto
    correo.Send()
    return f"Enviado, señor. El correo ya va camino a {persona['nombre']}."

def _igual(a, b):
    return " ".join(a.split()) == " ".join(b.split())

def _enviar_teams(persona, texto):
    """Teams no deja enviar desde otros programas sin permisos del administrador, así que Jarvis
    escribe en la ventana como lo haría el usuario, comprobando cada paso: si algo no cuadra
    (otro chat abierto, caja con texto, texto distinto), NO envía."""
    import uiautomation as ui
    nombre = persona["nombre"]
    # Para escribir, Teams tiene que estar al frente; al terminar Jarvis vuelve al frente (sin modo mini)
    with ui.UIAutomationInitializerInThread(), segundo_plano.trabajando():  # Jarvis responde desde otro hilo
        os.startfile("msteams:/l/chat/0/0?" + urllib.parse.urlencode(
            {"users": persona["correo"]}, quote_via=urllib.parse.quote))
        ventana = None
        for _ in range(30):  # espera a que Teams muestre ESE chat (el título lleva su nombre)
            w = ui.WindowControl(searchDepth=1, SubName="Microsoft Teams")
            if w.Exists(0, 0) and _sin_tildes(nombre) in _sin_tildes(w.Name):
                ventana = w
                break
            time.sleep(0.5)
        if not ventana:
            return f"No pude abrir el chat con {nombre} en Teams, señor. No envié nada."
        caja = ventana.EditControl(searchDepth=40, Compare=lambda c, _: c.AutomationId.startswith("new-message"))
        if not caja.Exists(5, 0.5):
            return "No encontré la caja de mensaje de Teams, señor. No envié nada."
        escrito = _contenido(caja)
        if escrito:
            return (f"La caja del chat con {nombre} ya tiene texto escrito (\"{escrito[:80]}\"). "
                    "No envié nada para no mezclarlo, señor: bórrelo y pídamelo de nuevo.")
        ventana.SetActive()
        caja.SetFocus()
        _copiar(texto)
        ui.SendKeys("{Ctrl}v", waitTime=0.5)
        for _ in range(10):
            if _igual(_contenido(caja), texto):
                break
            time.sleep(0.3)
        else:
            return ("El texto no quedó igual en la caja de Teams, señor, así que no lo envié. "
                    "Revíselo allí y envíelo usted si está bien.")
        boton = ventana.ButtonControl(searchDepth=40, Compare=lambda c, _: c.Name in ("Enviar", "Send"))
        if not boton.Exists(3, 0.5):
            return "Escribí el mensaje en Teams pero no encontré el botón Enviar, señor: púlselo usted."
        boton.GetInvokePattern().Invoke()
        for _ in range(10):  # enviado = la caja vuelve a quedar vacía
            time.sleep(0.3)
            if not _contenido(caja):
                if persona.get("yo"):
                    return "Enviado, señor. Ya lo tiene en su propio chat de Teams."
                return f"Enviado, señor. {nombre.split()[0]} ya tiene el mensaje en Teams."
        return f"Pulsé Enviar en el chat con {nombre}, pero no pude confirmarlo, señor. Revise Teams."

# ---------- chats de Teams sin leer ----------

# Lo que no es un chat en la lista de Teams, y el estado que Teams pega al final del nombre
SECCIONES = {"Copilot", "Vistas rápidas", "Borradores", "Favoritos", "Chats", "Equipos y canales",
             "Menciones", "Reuniones"}
ESTADOS = ("Disponible", "Ocupado", "Ausente", "No molestar", "Desconectado", "Fuera de la oficina",
           "En una llamada", "En una reunión", "Presentando", "Volveré enseguida", "Concentrado")

def _limpiar_chat(nombre):
    """'Chat Kevin Uribe Alvarez Disponible' → 'Kevin Uribe Alvarez (disponible)'."""
    nombre = nombre.removeprefix("Chat ").strip()
    for estado in ESTADOS:
        if f" {estado}" in nombre:
            antes, _, despues = nombre.partition(f" {estado}")
            return f"{antes} ({estado.lower()})" + (f": {despues.strip(' ,.:')}" if despues.strip(" ,.:") else "")
    return nombre

@skill("Dice qué chats de Teams tienen mensajes sin leer (personas y grupos), sin abrirlos: "
       "siguen apareciendo como no leídos para el usuario.", {}, aviso="Revisando Teams",
       # no con "correo": "¿tengo correos sin leer?" es Outlook (correos_sin_leer), y abrir Teams no sirve (17/11)
       siempre_que=r"^(?!.*\b(?:correos?|e-?mails?|outlook)\b)(?:.*?)(?:sin leer|no (he|e) (leido|revisado|visto)|"
                   r"mensajes nuevos|quien me (escribio|ha escrito)|pendientes (en|de) teams|me (han )?escrito)",
       datos_externos=True)
def mensajes_sin_leer():
    """Usa el filtro "No leído" de la lista de chats de Teams: lo activa, lee la lista y lo deja
    como estaba. No abre ningún chat, así que no los marca como leídos.
    Todo en segundo plano: al pulsar sus botones Teams se pone al frente, así que al terminar Jarvis vuelve
    al frente, Teams queda minimizado si lo estaba (o si estaba cerrado) y el HUD no pasa a modo mini."""
    import uiautomation as ui
    with ui.UIAutomationInitializerInThread(), segundo_plano.trabajando():  # Jarvis responde desde otro hilo
        ventana = ui.WindowControl(searchDepth=1, SubName="Microsoft Teams")
        a_la_vista = ventana.Exists(1, 0.5) and not ctypes.windll.user32.IsIconic(ventana.NativeWindowHandle)
        if not ventana.Exists(0, 0):
            os.startfile("msteams:")
            if not ventana.Exists(25, 1):
                return "No pude abrir Microsoft Teams, señor."
        try:
            return _leer_no_leidos(ui, ventana)
        finally:
            if not a_la_vista:  # estaba minimizado o cerrado: se vuelve a minimizar, sin activar nada
                ctypes.windll.user32.ShowWindow(ventana.NativeWindowHandle, 7)  # 7 = SW_SHOWMINNOACTIVE

def _leer_no_leidos(ui, ventana):
    filtro = ventana.ButtonControl(searchDepth=25, Name="No leído")
    seccion = None  # si Teams estaba en Calendario, Actividad…, se vuelve allá al terminar
    if not filtro.Exists(2, 0.5):
        chat = ventana.ButtonControl(searchDepth=20, Name="Chat")
        if not chat.Exists(2, 0.5):
            return "No encontré la sección de Chat de Teams, señor."
        # los botones de la barra de Teams son interruptores: el que está activo es la sección actual
        seccion = next((b for b in chat.GetParentControl().GetParentControl().GetChildren()
                        for b in [b] + b.GetChildren()
                        if b.ControlTypeName == "ButtonControl" and b.GetPattern(ui.PatternId.TogglePattern)
                        and b.GetTogglePattern().ToggleState), None)
        chat.GetTogglePattern().Toggle()
        if not filtro.Exists(5, 0.5):
            return "No encontré la lista de chats de Teams, señor."
    interruptor = filtro.GetTogglePattern()
    estaba = interruptor.ToggleState
    try:
        if not estaba:
            interruptor.Toggle()
            time.sleep(2)  # que Teams filtre la lista
        chats = [_limpiar_chat(c.Name) for c, _ in ui.WalkControl(ventana, maxDepth=25)
                 if c.ControlTypeName == "TreeItemControl" and c.Name and c.Name not in SECCIONES]
    finally:
        if interruptor.ToggleState != estaba:
            interruptor.Toggle()  # dejar Teams como estaba
        if seccion and seccion.Name != "Chat":
            seccion.GetTogglePattern().Toggle()
    if not chats:
        return "No tiene mensajes sin leer en Teams, señor. Está al día."
    return f"{len(chats)} chats con mensajes sin leer:\n" + "\n".join(f"- {c}" for c in chats)

def _contenido(caja):
    """Lo escrito en la caja de Teams; vacía, Teams devuelve su texto de ayuda ("Escribe un mensaje")."""
    valor = caja.GetValuePattern().Value.strip()
    return "" if valor == caja.Name.strip() else valor

def _copiar(texto):
    import win32clipboard
    for _ in range(10):  # el portapapeles puede estar ocupado un instante por otro programa
        try:
            win32clipboard.OpenClipboard()
            break
        except Exception:
            time.sleep(0.1)
    try:
        win32clipboard.EmptyClipboard()
        win32clipboard.SetClipboardText(texto, win32clipboard.CF_UNICODETEXT)
    finally:
        win32clipboard.CloseClipboard()
