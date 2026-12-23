"""Recordatorios: "recuérdame a las 3 enviar el informe". A la hora, Jarvis avisa con una notificación
de Windows y en su pantalla. Se guardan en .recordatorios.json, así que sobreviven al cerrar Jarvis
(si estaba cerrado a esa hora, avisa apenas se abre)."""
import re
import subprocess
import threading
import time
from datetime import datetime, timedelta
from xml.sax.saxutils import escape

from nucleo import identidad
from skills import DATOS, guardar_json, leer_json, registrar, skill
from skills.agenda.scripts.agenda import DIAS, SEMANA, _dia, _hora_del_dia, _sin_tildes
from skills.recordatorios.scripts.hablar import hablar

ARCHIVO = DATOS / "recordatorios.json"
_candado = threading.Lock()

def _valido(r):
    """Un recordatorio con datos rotos se salta (antes uno solo dañado frenaba TODOS cada 20 s)."""
    try:
        datetime.fromisoformat(r["cuando"])
        return isinstance(r["que"], str)
    except (KeyError, TypeError, ValueError):
        return False

def _cargar():
    # Dañado → se aparta como .danado-FECHA (antes se leía como vacío y el siguiente guardado lo borraba)
    lista = leer_json(ARCHIVO, [])
    malos = [r for r in lista if not _valido(r)]
    if malos:
        registrar(f"Recordatorios con datos rotos, se ignoran: {malos}")
    return [dict(r, avisado=r.get("avisado", False)) for r in lista if _valido(r)]

def _guardar(lista):
    guardar_json(ARCHIVO, lista)  # atómico: nunca queda a medio escribir

def _cuando_texto(momento):
    hoy = datetime.now().date()
    dia = {hoy: "hoy", hoy + timedelta(days=1): "mañana"}.get(
        momento.date(), f"el {DIAS[momento.weekday()]} {momento:%d/%m}")
    return f"{dia} a las {momento:%H:%M}"

NUMEROS = {"un": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "diez": 10, "quince": 15,
           "veinte": 20, "treinta": 30, "media": 0.5}

def cuando(hora, dia="hoy", ahora=None):
    """'15:00', '3 pm', 'en 20 minutos', 'en una hora', 'en media hora' + día ('hoy', 'mañana',
    'viernes', '2026-11-07') → fecha y hora. La calcula el código: el modelo se equivoca contando."""
    ahora = ahora or datetime.now()
    t = _sin_tildes(hora).strip()
    t = re.sub(r"\b(en|dentro de) hora y media\b", r"\1 1 hora y media", t)
    if m := re.search(r"(?:en|dentro de) (\d+|[a-z]+) ?(minutos?|mins?|horas?|h)\b( y media)?", t):
        cantidad = float(m[1]) if m[1].isdigit() else NUMEROS.get(m[1])
        if cantidad is None:
            raise ValueError(f"No entendí '{hora}'. Ej: 'en 20 minutos' o '15:00'.")
        minutos = cantidad if m[2].startswith("m") else (cantidad + (0.5 if m[3] else 0)) * 60
        return (ahora + timedelta(minutes=minutos)).replace(second=0, microsecond=0)
    fecha = _dia(dia or "hoy", ahora.replace(hour=0, minute=0, second=0, microsecond=0))
    h, mi = _hora_del_dia(re.sub(r"^a las? ", "", t))
    momento = fecha.replace(hour=h, minute=mi)
    if momento <= ahora and _sin_tildes(dia or "").startswith(tuple(SEMANA)):
        momento += timedelta(days=7)  # "el martes a las 9", dicho un martes a las 11 → el próximo
    return momento

@skill("Crea un recordatorio con hora: a esa hora Jarvis avisa con notificación, voz y en su pantalla. Úsala "
       "SOLO cuando el usuario dice 'recuérdame…' (ej. 'recuérdame a las 3…', 'en 20 minutos recuérdame…'). "
       "'Recuerda…', 'acuérdate…' o 'ten en cuenta…' NO: eso es recordar (memoria).",
       {"que": {"type": "string", "description": "Qué hay que recordar, ej: 'enviar el informe de flota'"},
        "hora": {"type": "string", "description": "Tal como lo dijo el usuario: '15:00', '3 pm', "
                                                  "'en 20 minutos', 'en una hora'"},
        "dia": {"type": "string", "description": "Opcional: 'hoy' (por defecto), 'mañana', 'viernes' o "
                                                 "AAAA-MM-DD, tal como lo dijo"}},
       opcionales=("dia",), aviso="Anotando el recordatorio", sensible=True)
def crear_recordatorio(que, hora, dia="hoy"):
    momento = cuando(hora, dia)
    if momento <= datetime.now():
        return f"No lo anoté: {_cuando_texto(momento)} ya pasó. Pregúntale al usuario la hora correcta."
    with _candado:
        lista = _cargar()
        lista.append({"que": que.strip().rstrip("."), "cuando": momento.isoformat(timespec="minutes"),
                      "avisado": False})
        _guardar(lista)
    return f"Recordatorio anotado: «{que.strip().rstrip('.')}» {_cuando_texto(momento)}."

def pendientes(hasta=None):
    """Recordatorios que aún no han sonado (opcional: solo hasta cierta fecha), en orden."""
    lista = [r for r in _cargar() if not r["avisado"]]
    if hasta:
        lista = [r for r in lista if datetime.fromisoformat(r["cuando"]) <= hasta]
    return sorted(lista, key=lambda r: r["cuando"])

@skill("Muestra los recordatorios pendientes (los que aún no han sonado).", {},
       aviso="Revisando sus recordatorios")
def ver_recordatorios():
    lista = pendientes()
    if not lista:
        return "No tiene recordatorios pendientes."
    return f"{len(lista)} recordatorios:\n" + "\n".join(
        f"- {_cuando_texto(datetime.fromisoformat(r['cuando']))}: {r['que']}" for r in lista)

@skill("Borra recordatorios pendientes que contengan el texto indicado ('todos' los borra todos).",
       {"texto": {"type": "string", "description": "Parte del recordatorio, ej: 'informe', o 'todos'"}},
       aviso="Borrando el recordatorio", sensible=True)
def borrar_recordatorio(texto):
    if not _sin_tildes(texto).strip(" ?¿!¡.,"):  # "" está dentro de todo: un texto vacío borraba TODOS
        return "No borré nada: falta decir cuál recordatorio (o 'todos')."
    with _candado:
        lista = _cargar()
        borrar = [r for r in lista if not r["avisado"] and
                  (_sin_tildes(texto) in ("todos", "todo") or _sin_tildes(texto) in _sin_tildes(r["que"]))]
        _guardar([r for r in lista if r not in borrar])
    if not borrar:
        return f"No encontré recordatorios pendientes con '{texto}'."
    return "Borrados: " + "; ".join(f"«{r['que']}»" for r in borrar)

# ---------- avisar a la hora ----------

avisar = print  # dónde se muestra el aviso además de la notificación (el HUD lo cambia por su chat)
APP_ID = r"{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe"

def notificar(texto):
    """Notificación de Windows (la de la esquina, con sonido de recordatorio). Sin instalar nada."""
    # PowerShell también toma las comillas tipográficas ‘ ’ ‚ ‛ como fin de texto: van como entidad XML
    xml = escape(identidad.adaptar(texto)).replace("'", "&apos;")
    for c in "‘’‚‛":
        xml = xml.replace(c, f"&#{ord(c)};")
    ps = ("[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, "
          "ContentType = WindowsRuntime] > $null; "
          "[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] > $null; "
          "$x = New-Object Windows.Data.Xml.Dom.XmlDocument; "
          "$x.LoadXml('<toast scenario=\"reminder\"><visual><binding template=\"ToastGeneric\">"
          f"<text>{identidad.perfil()['nombre']}</text><text>{xml}</text></binding></visual>"
          "<actions><action content=\"Entendido\" arguments=\"ok\" activationType=\"system\"/></actions>"
          "<audio src=\"ms-winsoundevent:Notification.Reminder\"/></toast>'); "
          "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("
          f"'{APP_ID}').Show([Windows.UI.Notifications.ToastNotification]::new($x))")
    subprocess.Popen(["powershell", "-NoProfile", "-Command", ps], creationflags=subprocess.CREATE_NO_WINDOW)

def revisar(ahora=None):
    """Avisa los recordatorios cuya hora ya llegó (una sola vez cada uno). Devuelve los textos."""
    ahora = ahora or datetime.now()
    with _candado:
        lista = _cargar()
        vencidos = [r for r in lista if r["avisado"] or datetime.fromisoformat(r["cuando"]) <= ahora]
        if vencidos:  # apenas suena, se borra: no queda nada guardado
            _guardar([r for r in lista if r not in vencidos])
        vencidos = [r for r in vencidos if not r["avisado"]]  # (archivos viejos: los ya avisados no se repiten)
    textos = []
    for r in vencidos:
        momento = datetime.fromisoformat(r["cuando"])
        texto = f"⏰ Señor, le recuerdo: {r['que']}."
        if ahora - momento > timedelta(minutes=5):  # Jarvis estaba cerrado a esa hora
            texto += f" (Era para {_cuando_texto(momento)}.)"
        _avisar_todo(texto, f"Recordatorio «{r['que']}»")
        textos.append(texto)
    return textos

def _avisar_todo(texto, que):
    """Notificación de Windows, voz de Jarvis y chat, cada canal por separado: si uno falla, los otros
    igual avisan (antes un fallo cortaba el aviso de ese y de los siguientes, ya borrados del archivo)."""
    for canal in (notificar, hablar, avisar):
        try:
            canal(texto)
        except Exception as e:
            registrar(f"{que}: falló {getattr(canal, '__name__', canal)}: {e}")

AVISOS_MEMORIA = DATOS / "avisos_memoria.json"  # qué fechas de la memoria ya se avisaron hoy

def revisar_fechas_memoria(hoy=None):
    """Cumpleaños y fechas guardados en la memoria: se avisan UNA vez el día que llegan (si Jarvis se abre
    ese día, apenas arranca). Devuelve los textos avisados."""
    from skills.memoria.scripts import memoria
    hoy = hoy or datetime.now().date()
    with _candado:
        avisados = leer_json(AVISOS_MEMORIA, {})
        if avisados.get("fecha") != hoy.isoformat():
            avisados = {"fecha": hoy.isoformat(), "datos": []}
        nuevos = [dato for _, faltan, dato in memoria.fechas_proximas(hoy, dias=0)
                  if faltan == 0 and dato not in avisados["datos"]]
        if not nuevos:
            return []
        avisados["datos"] += nuevos
        guardar_json(AVISOS_MEMORIA, avisados)
    textos = []
    for dato in nuevos:
        texto = memoria.aviso_de_fecha(dato)
        _avisar_todo(texto, f"Fecha de la memoria «{dato}»")
        textos.append(texto)
    return textos

_vigilando = False

def iniciar(funcion_aviso=None):
    """Lo llaman el HUD y la terminal al arrancar: revisa cada 20 s si hay algo que avisar."""
    global avisar, _vigilando
    if funcion_aviso:
        avisar = funcion_aviso
    if _vigilando:
        return
    _vigilando = True

    def vigilar():
        while True:
            for tarea in (revisar, revisar_fechas_memoria):
                try:
                    tarea()
                except Exception as e:  # el hilo sigue vivo; el error queda en jarvis.log
                    registrar(f"Recordatorios ({tarea.__name__}): {e}")
            time.sleep(20)
    threading.Thread(target=vigilar, daemon=True).start()
