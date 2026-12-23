"""Agenda de Outlook (donde viven las reuniones de Teams). Requiere Outlook clásico configurado."""
import contextlib
import re
import winreg
from datetime import datetime, timedelta, timezone
import skills
from skills import sin_tildes, skill
from skills.sistema.scripts.sistema import confirmar

DIAS = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]
TIPO = {1: "obligatorio", 2: "opcional", 3: "sala/recurso"}
RESPUESTA = {0: "sin respuesta", 1: "organizador", 2: "provisional", 3: "aceptó",
             4: "rechazó", 5: "sin respuesta"}

PERIODO = {"type": "string", "enum": ["hoy", "mañana", "esta semana", "próxima semana"],
           "description": "Periodo a consultar"}
FECHA = {"type": "string", "description": "Opcional: un día concreto en formato AAAA-MM-DD "
                                          "(reemplaza al periodo)"}

# ---------- leer Outlook ----------

def _outlook():
    import time
    import pythoncom
    import win32com.client
    pythoncom.CoInitialize()  # necesario cuando se llama desde un hilo (la app y el HUD lo hacen)
    try:
        return win32com.client.Dispatch("Outlook.Application")
    except Exception:
        # Outlook cerrado o arrancando: lo abrimos MINIMIZADO y sin quitarle el foco a Jarvis, y esperamos
        import os
        from skills import segundo_plano
        with segundo_plano.trabajando():
            os.startfile("outlook.exe", show_cmd=7)  # 7 = minimizado, sin activarse
            time.sleep(20)
        outlook = win32com.client.Dispatch("Outlook.Application")
        try:
            # Recién abierto, su calendario está atrasado (lo que llegó con Outlook cerrado aún no baja):
            # se le pide sincronizar ya. Lo que falte lo cubren las invitaciones de la bandeja (_de_la_bandeja).
            outlook.GetNamespace("MAPI").SendAndReceive(False)
        except Exception:
            pass
        return outlook

_reconexion = {"ultima": 0.0}

def _al_dia(ns, espera_descarga=15):
    """Si Outlook quedó "sin conexión", lo reconecta y espera a que baje lo nuevo antes de leer.
    Caso real (23/11): el Outlook que abre Jarvis (sin ventana) pasó a modo 400 (en caché, desconectado) y dejó
    de bajar cambios: Teams mostraba la reunión del 24 y Jarvis no. "Enviar y recibir" lo reconecta (~5 s) y
    la reunión aparece ~10 s después. Si sigue sin conexión, se lee lo que haya (Teams podría ir adelante)."""
    import time
    try:
        modo = ns.ExchangeConnectionMode
    except Exception:
        return
    if not 100 <= modo < 500 or time.time() - _reconexion["ultima"] < 120:  # 100-400 = sin conexión
        return  # conectado, o ya se intentó hace poco (no frenar cada consulta del panel)
    _reconexion["ultima"] = time.time()
    try:
        ns.SendAndReceive(False)
        for _ in range(40):
            time.sleep(0.5)
            if ns.ExchangeConnectionMode >= 500:
                time.sleep(espera_descarga)  # reconectado: dejar que baje lo que llegó mientras estaba sin conexión
                return
    except Exception as e:
        skills.registrar(f"agenda: no pude reconectar Outlook: {e}")

def mantener_outlook(cada=300):
    """Lo arranca el HUD. Outlook abierto sin ventana se cierra solo cuando Jarvis suelta la última referencia
    (cada consulta corre en un hilo corto), y al reabrir arranca sin conexión unos segundos: Jarvis leía un
    calendario viejo (23/11). Este hilo guarda una referencia mientras Jarvis está abierto y lo reconecta si cae."""
    import threading
    import time

    def vigilar():
        outlook = None
        while True:
            try:
                if outlook is None and _outlook_abierto():  # no lo abre él: lo abre la agenda cuando hace falta
                    outlook = _outlook()
                if outlook is not None:
                    _al_dia(outlook.GetNamespace("MAPI"), espera_descarga=0)
            except Exception as e:  # el usuario cerró Outlook: se vuelve a tomar cuando esté abierto
                outlook = None
                skills.registrar(f"agenda (mantener Outlook): {e}")
            time.sleep(cada)
    threading.Thread(target=vigilar, daemon=True).start()

def _calendario():
    ns = _outlook().GetNamespace("MAPI")
    _al_dia(ns)
    cal = ns.GetDefaultFolder(9)  # 9 = calendario
    if cal.Items.Count == 0:
        # Mejor avisar que decir "está libre" con un calendario que aún no ha descargado
        raise RuntimeError("El calendario de Outlook aparece vacío: puede que Outlook clásico "
                           "aún esté sincronizando. Dígale al usuario que lo abra y espere unos minutos.")
    return cal

def _formato_fecha():
    """Outlook filtra fechas en el formato regional de Windows (día/mes o mes/día)."""
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\International") as k:
        corta = winreg.QueryValueEx(k, "sShortDate")[0].lower()
    if corta.startswith("m"):
        return "%m/%d/%Y %H:%M"
    if corta.startswith("y"):
        return "%Y/%m/%d %H:%M"
    return "%d/%m/%Y %H:%M"

def _rango(periodo, fecha=None):
    hoy = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    if fecha:
        ini = datetime.strptime(fecha, "%Y-%m-%d")
        return ini, ini + timedelta(days=1)
    lunes = hoy - timedelta(days=hoy.weekday())
    return {
        "mañana": (hoy + timedelta(days=1), hoy + timedelta(days=2)),
        "esta semana": (hoy, lunes + timedelta(days=7)),
        "próxima semana": (lunes + timedelta(days=7), lunes + timedelta(days=14)),
    }.get(periodo, (hoy, hoy + timedelta(days=1)))

def _estado(it):
    """Si usted ya respondió la invitación. Outlook pone en el calendario las que le llegan, aunque no las haya
    aceptado (como provisionales): hay que decirlo, o parecería que ya confirmó."""
    try:
        recibida, respuesta = it.MeetingStatus == 3, it.ResponseStatus  # 3 = invitación que le llegó
    except Exception:
        return ""
    if recibida and respuesta in (0, 5):
        return "sin responder"
    if respuesta == 2:
        return "provisional"
    return ""

def _evento(it, ini, fin):
    """La cita de Outlook como diccionario, o None si cae fuera de [ini, fin) o está cancelada."""
    inicio, final = it.Start.replace(tzinfo=None), it.End.replace(tzinfo=None)
    if inicio >= fin or final <= ini or it.MeetingStatus in (5, 7):  # 5 y 7 = cancelada
        return None
    return {"asunto": it.Subject or "(sin asunto)", "inicio": inicio, "fin": final,
            "todo_el_dia": bool(it.AllDayEvent), "libre": it.BusyStatus == 0,
            "lugar": it.Location or "", "organizador": it.Organizer or "",
            "teams": "teams" in (it.Location or "").lower(), "estado": _estado(it), "item": it}

def _clave(e):
    return (e["asunto"].strip().lower(), e["inicio"])

def _de_la_bandeja(ini, fin, ya_estan):
    """Reuniones de las invitaciones que ya llegaron a la bandeja y que el calendario aún no tiene.
    Pasa cuando Outlook estuvo cerrado: la invitación llega anoche, Jarvis abre Outlook en la mañana y el
    calendario tarda un minuto en ponerse al día (Teams sí la mostraba y Jarvis decía 'no tiene reuniones')."""
    bandeja = _outlook().GetNamespace("MAPI").GetDefaultFolder(6)  # 6 = bandeja de entrada
    desde = (datetime.now() - timedelta(days=45)).strftime(_formato_fecha())
    halladas = []
    for msg in bandeja.Items.Restrict(f"[MessageClass] = 'IPM.Schedule.Meeting.Request' AND [ReceivedTime] > '{desde}'"):
        try:
            cita = msg.GetAssociatedAppointment(False)  # False: solo leerla, no la agrega al calendario
            e = cita and _evento(cita, ini, fin)
        except Exception:
            continue  # una invitación dañada o borrada no debe tumbar la agenda
        if e and _clave(e) not in ya_estan:
            ya_estan.add(_clave(e))
            halladas.append(e)
    return halladas

def _eventos(ini, fin):
    items = _calendario().Items
    items.Sort("[Start]")  # Outlook pide ordenar ANTES de incluir las repeticiones
    items.IncludeRecurrences = True  # incluye cada repetición de las reuniones periódicas
    f = _formato_fecha()
    eventos = [e for it in items.Restrict(f"[Start] < '{fin.strftime(f)}' AND [End] > '{ini.strftime(f)}'")
               if (e := _evento(it, ini, fin))]
    try:
        eventos += _de_la_bandeja(ini, fin, {_clave(e) for e in eventos})
    except Exception:
        pass  # sin acceso a la bandeja: queda lo del calendario
    return sorted(eventos, key=lambda e: e["inicio"])

# ---------- lógica (no depende de Outlook) ----------

def _duracion(a, b):
    minutos = int((b - a).total_seconds() // 60)
    h, m = divmod(minutos, 60)
    return " ".join(p for p in (f"{h} h" if h else "", f"{m} min" if m else "") if p) or "0 min"

def _hora(e):
    if e["todo_el_dia"]:
        return f"{DIAS[e['inicio'].weekday()]} {e['inicio']:%d/%m} todo el día"
    return f"{DIAS[e['inicio'].weekday()]} {e['inicio']:%d/%m} {e['inicio']:%H:%M}-{e['fin']:%H:%M}"

def _cruces(eventos):
    """Pares de reuniones que se solapan (sin contar eventos de todo el día ni marcados como libre)."""
    ocupados = [e for e in eventos if not e["todo_el_dia"] and not e["libre"]]
    pares = []
    for i, a in enumerate(ocupados):
        for b in ocupados[i + 1:]:
            if b["inicio"] < a["fin"] and a["inicio"] < b["fin"]:
                pares.append((a, b, _duracion(max(a["inicio"], b["inicio"]), min(a["fin"], b["fin"]))))
    return pares

def _listar(eventos):
    if not eventos:
        return "No tiene reuniones en ese periodo."
    cruces = _cruces(eventos)
    lineas = []
    for e in eventos:
        con = [b["asunto"] if a is e else a["asunto"] for a, b, _ in cruces if e in (a, b)]
        linea = f"- {_hora(e)} ({_duracion(e['inicio'], e['fin'])}) | {e['asunto']}"
        linea += " | Teams" if e["teams"] else (f" | {e['lugar']}" if e["lugar"] else "")
        if e["organizador"]:
            linea += f" | organiza: {e['organizador']}"
        if e.get("estado") == "sin responder":
            linea += " | ⏳ INVITACIÓN SIN ACEPTAR"
        elif e.get("estado") == "provisional":
            linea += " | respondió: provisional"
        if con:
            linea += f" | ⚠️ SE CRUZA CON: {', '.join(con)}"
        lineas.append(linea)
    return f"{len(eventos)} reuniones:\n" + "\n".join(lineas)

def _texto_cruces(eventos):
    cruces = _cruces(eventos)
    if not cruces:
        return "No hay reuniones que se crucen en ese periodo."
    return f"{len(cruces)} cruces:\n" + "\n".join(
        f"- '{a['asunto']}' ({_hora(a)}) se cruza con '{b['asunto']}' ({_hora(b)}) durante {solape}"
        for a, b, solape in cruces)

# ---------- entender fechas y horas como las dice el usuario ----------

SEMANA = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]

def _sin_tildes(texto):
    return sin_tildes(texto.strip())

def _dia(texto, hoy):
    """'hoy', 'mañana', 'pasado mañana', 'viernes', '2026-11-07', '7/11' o '7/11/2026' → fecha.
    (Calcularla en código: el modelo pequeño se equivoca contando días.)"""
    t = _sin_tildes(texto).removeprefix("el ").removeprefix("este ").strip()
    if t in ("hoy", ""):
        return hoy
    if t == "manana":
        return hoy + timedelta(days=1)
    if t == "pasado manana":
        return hoy + timedelta(days=2)
    for i, nombre in enumerate(SEMANA):
        if t.startswith(nombre):
            return hoy + timedelta(days=(i - hoy.weekday()) % 7)  # hoy mismo o el próximo
    if m := re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", t):
        return datetime(int(m[1]), int(m[2]), int(m[3]))
    if m := re.fullmatch(r"(\d{1,2})/(\d{1,2})(?:/(\d{4}))?", t):
        fecha = datetime(int(m[3] or hoy.year), int(m[2]), int(m[1]))
        return fecha if m[3] or fecha >= hoy else fecha.replace(year=hoy.year + 1)
    raise ValueError(f"No entendí la fecha '{texto}'. Usa hoy, mañana, un día de la semana o AAAA-MM-DD.")

FIN_DE_SEMANA = (5, 6)
MAX_DIAS = 31

def _dias(texto, hoy):
    """Uno o varios días, como los dice el usuario → lista de fechas:
    'mañana' · 'miércoles, jueves y viernes' · 'a partir de mañana hasta el viernes' · 'de lunes a viernes'
    · 'del 10/11 al 14/11' · 'esta semana' · 'la próxima semana'. En los rangos se saltan sábado y domingo,
    salvo que el rango empiece o termine en uno de ellos."""
    t = _sin_tildes(texto).rstrip(".")
    lunes = hoy - timedelta(days=hoy.weekday())
    if t in ("esta semana", "toda la semana", "toda esta semana", "el resto de la semana"):
        ini, fin = hoy, lunes + timedelta(days=4)
    elif t in ("la proxima semana", "proxima semana", "la semana que viene", "toda la proxima semana"):
        ini, fin = lunes + timedelta(days=7), lunes + timedelta(days=11)
    elif m := re.fullmatch(r"(?:a partir de|desde|del|de)\s+(?:el\s+)?(.+?)\s+(?:hasta(?:\s+el)?|al|a)\s+(.+)", t):
        ini, fin = _dia(m[1], hoy), _dia(m[2], hoy)
        if fin < ini and _sin_tildes(m[2]).removeprefix("el ").startswith(tuple(SEMANA)):
            fin += timedelta(days=7)  # "del jueves al martes": el martes siguiente
    else:
        partes = [p.strip() for p in re.split(r",|;|\s+y\s+|\s+e\s+", t) if p.strip()]
        if len(partes) > 1:
            fechas = sorted({_dia(p, hoy) for p in partes})
            if len(fechas) > MAX_DIAS:
                raise ValueError(f"Son demasiados días ({len(fechas)}); máximo {MAX_DIAS}.")
            return fechas
        if t.startswith(("a partir de", "desde")):
            raise ValueError(f"'{texto}': ¿hasta qué día? Pregúntale al usuario el último día.")
        return [_dia(texto, hoy)]
    if fin < ini:
        raise ValueError(f"No entendí el rango '{texto}': el último día queda antes del primero.")
    if (fin - ini).days >= MAX_DIAS:
        raise ValueError(f"El rango '{texto}' es muy largo; máximo {MAX_DIAS} días.")
    extremos_finde = ini.weekday() in FIN_DE_SEMANA or fin.weekday() in FIN_DE_SEMANA
    return [ini + timedelta(days=i) for i in range((fin - ini).days + 1)
            if extremos_finde or (ini + timedelta(days=i)).weekday() not in FIN_DE_SEMANA]

# Un día dicho por el usuario: nombre de día, hoy/mañana/pasado mañana, 12/11 o 2026-11-12 (no "10" a secas:
# en "de 10 a 11" son horas, no días). "en la mañana" / "de la mañana" es la jornada, no el día siguiente.
_UN_DIA = (r"(?<![a-z])(?:el\s+|este\s+)?(?:" + "|".join(SEMANA) + r"|hoy|pasado manana|(?<!la )manana"
           r"|\d{4}-\d{1,2}-\d{1,2}|\d{1,2}/\d{1,2}(?:/\d{4})?)(?![a-z/\d])")
_RANGO = re.compile(rf"(?<![a-z])(?:a partir de|desde|del|de)\s+({_UN_DIA})\s+(?:hasta(?:\s+el)?|al|a)\s+({_UN_DIA})")
_LISTA = re.compile(rf"{_UN_DIA}(?:\s*(?:,|\by\b|\be\b)\s*{_UN_DIA})+")
SEMANAS = ("toda la proxima semana", "la proxima semana", "proxima semana", "la semana que viene",
           "el resto de la semana", "toda esta semana", "toda la semana", "esta semana")
_SEMANA = r"(?<![a-z])(?:" + "|".join(re.escape(s) for s in SEMANAS) + r")(?![a-z])"
# Cualquier forma de decir días, de la más larga a la más corta (para encontrar varios bloques en una frase)
_GRUPO = re.compile(rf"{_SEMANA}|{_RANGO.pattern}|{_LISTA.pattern}|{_UN_DIA}")

def _dias_del_usuario(texto, fechas_modelo, hoy):
    """Los días que el usuario dijo en SU mensaje, si nombró varios ("desde el miércoles al viernes",
    "miércoles, jueves y viernes"). El modelo pequeño a veces los resume mal: con "desde el miércoles al
    viernes" pasó "miércoles y viernes" y faltó el jueves (12/11). Lo que escribió el usuario manda.
    Si el mensaje tiene varios grupos de días ("hoy y mañana X, jueves y viernes Y"), se usa el grupo que
    comparte días con lo que pasó el modelo (antes se tomaba siempre el primero y Y caía en hoy y mañana)."""
    t = _sin_tildes(corregir_dias(texto or ""))
    for patron in (_RANGO, _LISTA):
        for m in patron.finditer(t):
            try:
                fechas = _dias(m[0], hoy)
            except ValueError:
                continue
            if len(fechas) > 1 and set(fechas) & set(fechas_modelo):
                return fechas
    return None

# ---------- días mal escritos: "vernes" → "viernes" ----------

_NOMBRES_DIA = {"lunes": "lunes", "martes": "martes", "miercoles": "miércoles", "jueves": "jueves",
                "viernes": "viernes", "sabado": "sábado", "domingo": "domingo"}

def corregir_dias(texto):
    """Corrige nombres de día con un error de tecleo ('vernes', 'mierocles'). Solo palabras de 5+ letras muy
    parecidas a un día (85 %): 'luces' o 'nueves' no se tocan."""
    import difflib

    def cambiar(m):
        palabra = m[0]
        clave = sin_tildes(palabra)
        if clave in _NOMBRES_DIA or len(clave) < 5:
            return palabra
        parecido = difflib.get_close_matches(clave, _NOMBRES_DIA, n=1, cutoff=0.85)
        return _NOMBRES_DIA[parecido[0]] if parecido else palabra
    return re.sub(r"[A-Za-zÁÉÍÓÚáéíóúÑñÜü]+", cambiar, texto)

# ---------- horas dichas por el usuario: "de 8 a 10", "a las 3 pm", "15:00" ----------

_AMPM = r"(?:\s*([ap])\.?\s?m\b\.?)?"
_H = r"(\d{1,2}(?::\d{2})?)"
_DE_A = re.compile(rf"(?<![\w/])(?:de|desde|entre)\s+(?:las\s+)?{_H}{_AMPM}\s+(?:a|y|hasta)\s+(?:las\s+)?{_H}{_AMPM}(?![\w/:])")
_A_LAS = re.compile(rf"(?<![\w/])(?:a\s+las|a\s+la|desde\s+las)\s+{_H}{_AMPM}(?![\w/:])")
_SUELTA = re.compile(rf"(?<![\w/])(\d{{1,2}}:\d{{2}}){_AMPM}(?![\w/])|(?<![\w/:])(\d{{1,2}})\s*([ap])\.?\s?m\b\.?")

def _hora_con(texto, ampm):
    return _hora_del_dia(texto + (f" {ampm}m" if ampm else ""))

def _tiempo(t):
    """Busca una hora en el texto (ya sin tildes) → ((hora, min), minutos o None, (inicio, fin) en el texto)
    o None si no hay."""
    if m := _DE_A.search(t):
        ampm_fin = m[4]
        ini, fin = _hora_con(m[1], m[2] or ampm_fin), _hora_con(m[3], ampm_fin)  # "de 2 a 4 pm": las 2 son pm
        if fin <= ini and not m[2]:
            ini = _hora_con(m[1], None)  # "de 11 a 1 pm": las 11 son de la mañana
        minutos = (fin[0] * 60 + fin[1]) - (ini[0] * 60 + ini[1])
        if minutos <= 0:
            raise ValueError(f"No entendí el horario '{m[0]}': la hora final queda antes de la inicial.")
        return ini, minutos, m.span()
    if m := _A_LAS.search(t):
        return _hora_con(m[1], m[2]), None, m.span()
    if m := _SUELTA.search(t):
        return (_hora_con(m[1], m[2]) if m[1] else _hora_con(m[3], m[4])), None, m.span()
    return None

# ---------- el nombre de la reunión es obligatorio ----------

PREGUNTA_NOMBRE = ("¿Qué nombre le pongo a la reunión, señor? Puede decírmelo por días, por ejemplo: "
                   "«hoy y mañana revisión de Power BI, jueves y viernes automatización», "
                   "«toda la semana automatización» o «de lunes a miércoles Power BI y de miércoles a viernes "
                   "automatización».")
_GENERICAS = {"reunion", "reuniones", "cita", "citas", "llamada", "llamadas", "evento", "sesion", "junta",
              "bloque", "teams", "microsoft", "virtual", "nueva", "agenda", "agendada", "programada", "seguimiento",
              "de", "del", "la", "el", "los", "las", "con", "para", "una", "un", "por", "en", "y", "sobre"}

def _nombre_dicho(asunto, dicho):
    """¿El nombre lo dijo el usuario? El modelo, si no hay nombre, inventa 'Reunión' o 'Reunión de
    seguimiento': al menos una palabra con contenido del asunto tiene que estar en lo que escribió el usuario."""
    palabras = [p for p in re.findall(r"[a-z0-9ñ]+", _sin_tildes(asunto or "")) if p not in _GENERICAS and len(p) > 1]
    if not palabras:
        return False
    if not dicho:
        return True  # sin el mensaje del usuario (pruebas, botones de la pantalla): no hay con qué comparar
    t = _sin_tildes(dicho)
    return any(re.search(rf"(?<![a-z0-9ñ]){re.escape(p)}", t) for p in palabras)

# ---------- varios bloques en una frase: "hoy y mañana revisión de Power BI, jueves y viernes automatización" ----------

_ORDEN = re.compile(r"\s*(?:(?:jarvis|ultron)\W*)?(?:por favor\s+)?(?:(?:me\s+)?(?:agend|program|cre|pon|bloque|reserv|separ)\w*\s+)?"
                    r"(?:(?:las|unas|una|un|el|la|me)\s+)?(?:(?:reuniones|reunion|citas|cita|llamadas|llamada|"
                    r"bloques|bloque)\s+)?(?:(?:de|para|sobre)\s+)?")
_RELLENO_INICIO = re.compile(r"(?:[\s,;:.\-–]|\b(?:y|e|para|de|la|el|una|un|las|los|reunion(?:es)?(?: de)?|"
                             r"cita(?: de)?|llamada(?: de)?)\b)+")
_RELLENO_FIN = re.compile(r"(?:[\s,;:.\-–]|\b(?:y|e|de|del|el|la|para|todas|todos)\b)+$")

def _nombre_del_bloque(original, t):
    """Limpia el pedazo de texto que nombra un bloque (sin la hora, sin 'y', comas ni 'reunión de')."""
    m = _RELLENO_INICIO.match(t)
    ini = m.end() if m else 0
    m = _RELLENO_FIN.search(t, ini)
    fin = m.start() if m else len(t)
    nombre = original[ini:fin].strip()
    return nombre[:1].upper() + nombre[1:]

def _bloques_del_usuario(texto, hoy):
    """Si el usuario nombró varios bloques con su nombre ("hoy y mañana revisión de Power BI, jueves y viernes
    automatización", "de lunes a miércoles Power BI y de miércoles a viernes automatización") → lista de
    {"fechas", "asunto", "hora", "minutos"} (hora/minutos None si ese bloque no dijo hora). Si no, None.
    Lo arma el código con las palabras del usuario: el modelo pequeño confunde qué nombre va con qué días."""
    original = corregir_dias(texto or "")
    t = _sin_tildes(original)
    if len(t) != len(original):
        original = t  # letras raras que cambian de largo al quitar tildes: se usa el texto sin tildes
    grupos = list(_GRUPO.finditer(t))
    if len(grupos) < 2:
        return None

    def pedazo(ini, fin):
        """Texto entre dos grupos de días → (nombre, hora, minutos, ¿la hora va antes del nombre?)."""
        tt, oo = t[ini:fin], original[ini:fin]
        hora = minutos = None
        hora_primero = False
        if encontrado := _tiempo(tt):
            hora, minutos, (a, b) = encontrado
            tt, oo = tt[:a] + " " * (b - a) + tt[b:], oo[:a] + " " * (b - a) + oo[b:]
            hora_primero = not tt[:a].strip(" ,;:.-y")
        return _nombre_del_bloque(oo, tt), hora, minutos, hora_primero

    # Lo normal: primero los días y luego el nombre ("jueves y viernes automatización de 2 a 4")
    finales = [g.start() for g in grupos[1:]] + [len(t)]
    despues = [pedazo(g.end(), fin) for g, fin in zip(grupos, finales)]
    bloques = [(n, h, m) for n, h, m, _ in despues]
    if not despues[-1][0]:
        # Al revés: "revisión de Power BI hoy y mañana de 8 a 10, y automatización el jueves a las 3".
        # Entre dos grupos queda "de 8 a 10, y automatización": la hora es del bloque anterior y el nombre del siguiente.
        inicios = [_ORDEN.match(t).end()] + [g.end() for g in grupos[:-1]]
        antes = [pedazo(ini, g.start()) for ini, g in zip(inicios, grupos)]
        if all(n for n, _, _, _ in antes):
            bloques = []
            for i, (nombre, hora, minutos, hora_primero) in enumerate(antes):
                if hora and hora_primero and i > 0:
                    hora = minutos = None  # esa hora era del bloque anterior
                if i + 1 < len(antes) and antes[i + 1][1] and antes[i + 1][3]:
                    hora, minutos = antes[i + 1][1], antes[i + 1][2]
                elif i + 1 == len(antes) and despues[-1][1]:
                    hora, minutos = despues[-1][1], despues[-1][2]
                bloques.append((nombre, hora, minutos))
    return [{"fechas": _dias(g[0], hoy), "asunto": nombre, "hora": hora, "minutos": minutos}
            for g, (nombre, hora, minutos) in zip(grupos, bloques)]

def _hora_del_dia(texto):
    """'15:00', '3 pm', '3:30 p. m.', '9' → (hora, minuto). 'a las 3' sin am/pm = 3 de la tarde,
    porque nadie agenda trabajo a las 3 de la madrugada."""
    t = _sin_tildes(texto).replace(".", "").replace(" ", "")
    m = re.fullmatch(r"(\d{1,2})(?::|h)?(\d{2})?(am|pm)?", t)
    if not m or int(m[1]) > 23 or int(m[2] or 0) > 59:
        raise ValueError(f"No entendí la hora '{texto}'. Usa formato 24 horas, ej: 15:00.")
    hora, minuto = int(m[1]), int(m[2] or 0)
    if m[3] == "pm" and hora < 12:
        hora += 12
    elif m[3] == "am" and hora == 12:
        hora = 0
    elif not m[3] and 1 <= hora <= 6:
        hora += 12
    return hora, minuto

# ---------- skills ----------

@skill("Muestra las reuniones de Teams/Outlook del usuario: hora, duración, asunto, organizador "
       "y si se cruzan con otra. Úsala para '¿qué tengo programado?', 'mi agenda', etc. "
       "NO incluye participantes: para eso usa detalle_reunion.",
       {"periodo": PERIODO, "fecha": FECHA}, opcionales=("fecha",), aviso="Consultando su agenda", datos_externos=True)
def ver_agenda(periodo="hoy", fecha=None):
    eventos = _eventos(*_rango(periodo, fecha))
    texto = _listar(eventos)
    if pendientes := _agrupar([e for e in eventos if e["estado"] == "sin responder"]):
        try:  # la agenda y la pregunta se dicen tal cual: si responde "sí", se aceptan
            preguntar_por_pendientes(pendientes, encabezado=texto + "\n\n⏳ ")
        except RuntimeError:
            pass  # ya hay otra pregunta esperando respuesta: la agenda igual las marca "SIN ACEPTAR"
    return texto

# ---------- invitaciones sin responder: avisar y aceptarlas (con el sí del usuario) ----------

RESPUESTAS_INVITACION = {"aceptar": (3, "Acepté"), "provisional": (2, "Respondí como provisional"),
                         "rechazar": (4, "Rechacé")}  # códigos de Outlook: olMeetingAccepted / Tentative / Declined

def _agrupar(eventos):
    """Una entrada por invitación: una reunión semanal sin aceptar sale una vez ('se repite 4 veces'), no 4."""
    grupos = {}
    for e in eventos:
        try:
            clave = e["item"].GlobalAppointmentID or None
        except Exception:
            clave = None
        clave = clave or f"{e['asunto']}|{e['inicio']:%Y%m%d%H%M}"
        if clave in grupos:
            grupos[clave]["veces"] += 1
        else:
            grupos[clave] = {**e, "veces": 1, "clave": clave}
    return list(grupos.values())

def _pendientes(dias=30):
    """Invitaciones sin aceptar ni rechazar de aquí a `dias` días (calendario + bandeja), agrupadas."""
    ahora = datetime.now()
    hasta = ahora.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=dias + 1)
    return _agrupar([e for e in _eventos(ahora, hasta) if e["estado"] == "sin responder"])

def _linea_pendiente(p):
    texto = f"- {_hora(p)} | {p['asunto']}" + (f" | organiza: {p['organizador']}" if p["organizador"] else "")
    return texto + (f" (se repite: {p['veces']} veces en el próximo mes)" if p["veces"] > 1 else "")

def _maestra(it):
    """De una reunión periódica se responde la serie completa, no solo ese día."""
    try:
        if it.IsRecurring and it.RecurrenceState in (2, 3):  # 2 = un día de la serie, 3 = un día cambiado
            return it.GetRecurrencePattern().Parent
    except Exception:
        pass
    return it

def _responder(pendientes, respuesta):
    """Acepta (o rechaza…) las invitaciones: el organizador recibe la respuesta, como al pulsar Aceptar en Outlook.
    Se vuelven a leer de Outlook AQUÍ: el "sí" llega en otro turno, que Jarvis atiende en otro hilo, y los objetos
    de Outlook leídos en el turno anterior ya no sirven ("El objeto no está conectado al servidor", 13/11)."""
    codigo, verbo = RESPUESTAS_INVITACION[respuesta]
    frescas = {p["clave"]: p for p in _pendientes()}
    hechas, fallidas = [], []
    for p in pendientes:
        if p["clave"] not in frescas:  # ya la respondió (en Outlook o Teams) o la cancelaron
            hechas.append(f"{p['asunto']} (ya estaba respondida)")
            continue
        try:
            r = _maestra(frescas[p["clave"]]["item"]).Respond(codigo, True)  # True: sin ventanas de Outlook
            if r is not None:
                r.Send()  # la respuesta al organizador
            hechas.append(p["asunto"])
        except Exception as e:
            skills.registrar(f"agenda: no pude {respuesta} '{p['asunto']}': {e}")
            fallidas.append(p["asunto"])
    texto = f"{verbo} {len(hechas)} invitación(es), señor: {'; '.join(hechas)}." if hechas else ""
    if hechas and len(hechas) > sum("ya estaba respondida" in h for h in hechas) and not _enviar_ya():
        organizadores = sorted({p["organizador"].split(" - ")[0] for p in pendientes if p["organizador"]})
        texto = (f"{verbo} en su Outlook {len(hechas)} invitación(es): {'; '.join(hechas)}. Pero OJO, señor: la "
                 f"respuesta{' a ' + ', '.join(organizadores) if organizadores else ''} sigue en la Bandeja de salida "
                 "porque Outlook está sin conexión, así que en Teams todavía aparece sin responder. Saldrá cuando "
                 "Outlook se conecte: ábralo y espere un momento.")
    if fallidas:
        texto += (f" No pude responder: {'; '.join(fallidas)}. Ábrala(s) en Outlook o Teams para responder a mano.")
    return texto.strip()

def _enviar_ya(segundos=40):
    """Hace que Outlook envíe YA las respuestas a las invitaciones y espera a que salgan. True si salieron.
    Caso real (13/11): Jarvis dijo "Acepté 2 invitaciones", pero las respuestas se quedaron en la Bandeja de
    salida (el Outlook que abre Jarvis estaba desconectado del servidor y se cerró antes de enviarlas): en Teams
    seguían sin responder. Pedir "Enviar y recibir" lo reconecta y las envía en segundos."""
    import time
    ns = _outlook().GetNamespace("MAPI")
    salida = ns.GetDefaultFolder(4)  # 4 = Bandeja de salida

    def quedan():
        try:
            return sum(1 for m in salida.Items if (m.MessageClass or "").startswith("IPM.Schedule.Meeting.Resp"))
        except Exception:
            return 0
    try:
        ns.SendAndReceive(False)
    except Exception as e:
        skills.registrar(f"agenda: Enviar y recibir falló: {e}")
    for _ in range(segundos * 2):
        if not quedan():
            return True
        time.sleep(0.5)
    skills.registrar("agenda: las respuestas a invitaciones siguen en la Bandeja de salida")
    return False

def preguntar_por_pendientes(pendientes, encabezado=""):
    """'Señor, tiene N reuniones pendientes por aceptar: … ¿Desea aceptarlas?' y espera el sí o el no.
    Devuelve el texto de la pregunta. Lanza RuntimeError si ya hay otra pregunta esperando respuesta."""
    n = len(pendientes)
    texto = (f"{encabezado}Señor, tiene {n} {'reunión pendiente' if n == 1 else 'reuniones pendientes'} por aceptar:\n"
             + "\n".join(_linea_pendiente(p) for p in pendientes)
             + f"\n\n¿Desea {'aceptarla' if n == 1 else 'aceptarlas'}? (También puede decirme «acepta solo la de …» "
               "o «rechaza la de …».)")
    skills.preguntar(texto, al_si=lambda: _responder(pendientes, "aceptar"),
                     al_no=lambda: "Entendido, señor. Las dejo sin responder; me dice cuando quiera aceptarlas.")
    return texto

@skill("Invitaciones a reuniones que le llegaron y aún NO ha aceptado ni rechazado (próximos 30 días); pregunta si "
       "desea aceptarlas. Úsala para '¿tengo invitaciones pendientes?', '¿a qué reuniones me invitaron sin aceptar?', "
       "'reuniones sin confirmar'.",
       {}, aviso="Buscando invitaciones sin responder", datos_externos=True)
def invitaciones_sin_responder():
    pendientes = _pendientes()  # calendario + bandeja
    if not pendientes:
        return "No tiene invitaciones sin responder en los próximos 30 días."
    return preguntar_por_pendientes(pendientes)  # Jarvis la dice tal cual y espera el sí

@skill("Acepta, rechaza o responde como provisional las invitaciones a reuniones que el usuario no ha respondido "
       "(todas, o solo la de un asunto). El organizador recibe la respuesta; antes el usuario confirma. Úsala para "
       "'acepta las invitaciones', 'acepta solo la de indicadores', 'rechaza la reunión de X'.",
       {"respuesta": {"type": "string", "enum": ["aceptar", "rechazar", "provisional"]},
        "asunto": {"type": "string", "description": "Parte del asunto de la reunión; vacío = todas las pendientes"}},
       opcionales=("asunto",), aviso="Respondiendo invitaciones")
def responder_invitaciones(respuesta, asunto=""):
    pendientes = _pendientes()
    if asunto:
        pendientes = [p for p in pendientes if sin_tildes(asunto.strip()) in sin_tildes(p["asunto"])]
    if not pendientes:
        return f"No tiene invitaciones sin responder{f' con «{asunto}»' if asunto else ''} en los próximos 30 días."
    verbo = {"aceptar": "aceptar", "rechazar": "rechazar", "provisional": "responder como provisional"}[respuesta]
    texto = (f"Voy a {verbo} {'esta invitación' if len(pendientes) == 1 else f'estas {len(pendientes)} invitaciones'}:\n"
             + "\n".join(_linea_pendiente(p) for p in pendientes)
             + "\nEl organizador recibirá su respuesta. ¿Lo hago, señor?")
    skills.preguntar(texto, al_si=lambda: _responder(pendientes, respuesta),
                     al_no=lambda: "Entendido, señor. No respondí nada.")
    return texto

# ---------- aviso cuando llegan invitaciones nuevas (lo arranca el HUD) ----------

AVISADAS = skills.DATOS / "invitaciones_avisadas.json"

def _outlook_abierto():
    import psutil
    return any((p.info["name"] or "").lower() == "outlook.exe" for p in psutil.process_iter(["name"]))

def revisar_invitaciones_nuevas(avisar):
    """Si llegaron invitaciones que no se han avisado: 'Señor, tiene N reuniones pendientes… ¿Desea aceptarlas?'.
    Solo con Outlook ya abierto (no lo abre para esto) y cada invitación se avisa una sola vez."""
    if not _outlook_abierto():
        return
    pendientes = _pendientes()
    avisadas = set(skills.leer_json(AVISADAS, []))
    nuevas = [p for p in pendientes if p["clave"] not in avisadas]
    if not nuevas:
        return
    try:
        texto = preguntar_por_pendientes(pendientes, encabezado=f"📨 Le {'llegó 1 invitación nueva' if len(nuevas) == 1 else f'llegaron {len(nuevas)} invitaciones nuevas'}. ")
    except RuntimeError:
        return  # hay otra pregunta esperando respuesta: se avisa en la próxima revisión
    skills.pregunta_hecha()  # el aviso ya la muestra: que no quede como "nueva" para el siguiente turno
    skills.guardar_json(AVISADAS, sorted(avisadas | {p["clave"] for p in nuevas})[-300:])
    avisar(texto)

def iniciar_aviso_invitaciones(avisar, cada=600):
    """Revisa cada 10 min (la primera vez, al minuto de abrir Jarvis)."""
    import threading
    import time

    def vigilar():
        time.sleep(60)
        while True:
            try:
                revisar_invitaciones_nuevas(avisar)
            except Exception as e:
                skills.registrar(f"agenda (aviso de invitaciones): {e}")
            time.sleep(cada)
    threading.Thread(target=vigilar, daemon=True).start()

@skill("Indica qué reuniones se cruzan (se solapan en horario) entre sí y durante cuánto tiempo.",
       {"periodo": PERIODO, "fecha": FECHA}, opcionales=("fecha",), aviso="Buscando cruces en su agenda", datos_externos=True)
def reuniones_cruzadas(periodo="esta semana", fecha=None):
    return _texto_cruces(_eventos(*_rango(periodo, fecha)))

@skill("Úsala cuando pregunten QUIÉNES participan o asisten a una reunión, o por su detalle. "
       "Da participantes (obligatorios/opcionales y si aceptaron), "
       "organizador, fecha, duración, lugar o enlace de Teams y notas. Busca por parte del asunto "
       "entre ayer y los próximos 30 días.",
       {"asunto": {"type": "string", "description": "Parte del asunto de la reunión"}}, aviso="Revisando la reunión", datos_externos=True)
def detalle_reunion(asunto):
    hoy = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    hallados = [e for e in _eventos(hoy - timedelta(days=1), hoy + timedelta(days=31))
                if asunto.lower() in e["asunto"].lower()]
    if not hallados:
        return f"No encontré reuniones con '{asunto}' entre ayer y los próximos 30 días."
    proximas = [e for e in hallados if e["fin"] >= datetime.now()] or hallados
    e, it = proximas[0], proximas[0]["item"]
    texto = (f"Asunto: {e['asunto']}\nCuándo: {_hora(e)}\n"
             f"Duración: {_duracion(e['inicio'], e['fin'])}\n"
             f"Organizador: {e['organizador']}\n"
             f"Lugar: {'Microsoft Teams' if e['teams'] else e['lugar'] or '(sin lugar)'}\n")
    participantes = [f"  - {r.Name} ({TIPO.get(r.Type, 'invitado')}, "
                     f"{RESPUESTA.get(r.MeetingResponseStatus, 'sin respuesta')})"
                     for r in it.Recipients]
    texto += f"Participantes ({len(participantes)}):\n" + "\n".join(participantes)
    try:
        notas = (it.Body or "").split("________________")[0].strip()  # quita el bloque de unirse a Teams
        if notas:
            texto += f"\nNotas: {notas[:400]}"
    except Exception:
        pass
    if len(proximas) > 1:
        texto += "\n\nOtras reuniones con ese nombre: " + "; ".join(_hora(x) for x in proximas[1:6])
    return texto

# ---------- reuniones de Teams ----------

# Sin enlace de Teams solo si el usuario lo dice o si es presencial (la mayoría de sus reuniones son por llamada)
SIN_TEAMS = re.compile(r"presencial|en persona|sin teams|sin enlace|sin link|no es por teams|no es llamada|"
                       r"en la oficina|en la sala|bloquea|bloquear|bloqueo")
DIAS_OUTLOOK = [2, 4, 8, 16, 32, 64, 1]  # lunes..domingo en la máscara de días de Outlook

def _boton_teams(ventana):
    """El botón 'Reunión de Teams' de la cinta (lo pone el complemento de Teams de Outlook). Se busca a mano,
    tolerando errores: la búsqueda normal de uiautomation se corta con un error de la cinta de Outlook."""
    hallado = []

    def buscar(control, profundidad):
        if profundidad > 14 or hallado:
            return
        try:
            hijo = control.GetFirstChildControl()
        except Exception:
            return
        while hijo and not hallado:
            try:
                if hijo.ControlTypeName == "ButtonControl" and hijo.Name in ("Reunión de Teams", "Teams Meeting"):
                    hallado.append(hijo)
                    return
            except Exception:
                pass
            buscar(hijo, profundidad + 1)
            try:
                hijo = hijo.GetNextSiblingControl()
            except Exception:
                return
    buscar(ventana, 0)
    return hallado[0] if hallado else None

def _agregar_teams(cita, abiertas):
    """Abre la cita y pulsa 'Reunión de Teams': el complemento crea la reunión y pone el enlace para unirse.
    `abiertas`: ventanas de Outlook que ya estaban abiertas (para no confundirlas con la nueva si tienen el
    mismo asunto). Devuelve (¿quedó con enlace?, ventana)."""
    import time
    import uiautomation as ui
    cita.Display(False)
    ventana = None
    for _ in range(20):  # la ventana nueva con ese asunto
        time.sleep(0.5)
        nuevas = [w for w in ui.GetRootControl().GetChildren()
                  if w.ClassName == "rctrl_renwnd32" and cita.Subject in (w.Name or "")
                  and w.NativeWindowHandle not in abiertas]
        if nuevas:
            ventana = nuevas[0]
            break
    if not ventana:
        return False, None
    abiertas.add(ventana.NativeWindowHandle)
    boton = None
    for _ in range(10):  # la cinta tarda un poco en cargar el botón del complemento
        if boton := _boton_teams(ventana):
            break
        time.sleep(0.5)
    if not boton:
        return False, ventana
    boton.GetInvokePattern().Invoke()
    # El complemento le pide la reunión a Teams (~6 s, a veces más de 20): primero pone el lugar y luego el enlace.
    # Hay que esperar al enlace: si se guarda y se cierra antes, el complemento sigue escribiendo en una
    # ventana cerrada y Outlook deja abierto un "¿Desea guardar los cambios?" que bloquea todo (prueba del 10/11).
    for _ in range(90):
        time.sleep(0.5)
        if "teams.microsoft.com" in (cita.Body or ""):
            time.sleep(1)  # que termine de escribir
            return True, ventana
    return False, ventana

def _esperar_que_cierre(ventana):
    """Hasta que la ventana de la reunión desaparezca (antes de abrir la siguiente)."""
    import time
    import win32gui
    for _ in range(20):
        if not ventana or not win32gui.IsWindow(ventana.NativeWindowHandle):
            return
        time.sleep(0.25)

def _poner(objeto, propiedad, valor):
    """Asigna una propiedad de Outlook, reintentando: justo después de cerrar la ventana de una reunión (la del
    botón de Teams), Outlook rechaza cambios un instante. Pasó en la prueba real del 10/11 con DayOfWeekMask."""
    import time
    import pythoncom
    for intento in range(8):
        try:
            # directo por COM: pywin32 tapa el error real con "can not be set"
            objeto._oleobj_.Invoke(objeto._oleobj_.GetIDsOfNames(propiedad), 0, pythoncom.DISPATCH_PROPERTYPUT, 0, valor)
            return
        except pythoncom.com_error:
            if intento == 7:
                raise
            time.sleep(0.5)

def _reintentar(funcion):
    """Llama a Outlook reintentando si está ocupado un instante (ver _poner)."""
    import time
    import pythoncom
    for intento in range(8):
        try:
            return funcion()
        except (pythoncom.com_error, AttributeError):
            if intento == 7:
                raise
            time.sleep(0.5)

def _ventana_principal(outlook):
    """Una ventana principal de Outlook sin mostrar (si no había): mientras exista, Outlook no se cierra solo."""
    try:
        if outlook.Explorers.Count == 0:
            return outlook.Session.GetDefaultFolder(9).GetExplorer()
    except Exception:
        pass
    return None

def _de_nuevo(cita, entrada):
    """La misma cita, leída otra vez de Outlook si este se reinició (la referencia vieja ya no sirve)."""
    try:
        cita.Subject  # ¿sigue viva?
        return cita
    except Exception:
        if not entrada:
            raise
        return _outlook().Session.GetItemFromID(entrada)

def _serie(fechas):
    """Si los días son 'todos los X, Y… entre el primero y el último' (un rango de lunes a viernes, 'jueves y
    viernes'), se crean como UNA reunión periódica: un solo enlace de Teams y una sola invitación."""
    if len(fechas) < 2:
        return None
    dias = {f.weekday() for f in fechas}
    todos = [fechas[0] + timedelta(days=i) for i in range((fechas[-1] - fechas[0]).days + 1)]
    if [f for f in todos if f.weekday() in dias] != fechas:
        return None
    return sum(DIAS_OUTLOOK[d] for d in dias)

# ---------- crear citas ----------

@skill("Crea citas o reuniones en el calendario de Outlook/Teams del usuario, en UNO O VARIOS días en una sola "
       "llamada (\"de mañana al viernes\", \"toda la semana\"). Si el usuario nombra varios bloques (\"hoy y mañana "
       "revisión de Power BI, jueves y viernes automatización\"), UNA sola llamada con todo: el código separa los "
       "bloques. Por defecto es reunión de Teams con enlace. El nombre es obligatorio: si el usuario no lo dijo, NO "
       "lo inventes (pásalo vacío y el código le pregunta). Con invitados prepara la invitación y la abre para que el "
       "usuario la envíe. Antes el usuario la confirma. Si no dijo la hora ni que es todo el día, pregúntale. "
       "NO la uses si el usuario pide un MENSAJE (\"envíame un mensaje…\", \"mándale un mensaje…\"): eso es redactar_mensaje.",
       {"asunto": {"type": "string", "description": "Nombre de la reunión TAL COMO lo dijo el usuario, ej: 'Revisión "
                                                    "de Power BI'. Vacío si no lo dijo"},
        "dia": {"type": "string", "description": "El día o los días TAL COMO los dijo el usuario, todos en "
                                                 "este mismo texto: 'mañana', 'viernes', 'miércoles, jueves y "
                                                 "viernes', 'a partir de mañana hasta el viernes', 'de lunes a "
                                                 "viernes', 'esta semana' o AAAA-MM-DD"},
        "hora": {"type": "string", "description": "Hora de inicio en formato 24 h, ej: '15:00'"},
        "duracion_minutos": {"type": "integer", "description": "Duración; si no la dijo, 60"},
        "todo_el_dia": {"type": "boolean", "description": "true solo si pidió el día completo"},
        "lugar": {"type": "string", "description": "Solo si es presencial: dónde"},
        "notas": {"type": "string", "description": "Detalles que el usuario mencionó"},
        "invitados": {"type": "string", "description": "Solo si pidió invitar a alguien: nombres o "
                                                       "correos separados por comas, ej: 'Andrés Gómez, Ana Pérez'"}},
       opcionales=("hora", "duracion_minutos", "todo_el_dia", "lugar", "notas", "invitados"),
       aviso="Agendando la cita")
def crear_cita(asunto, dia, hora=None, duracion_minutos=60, todo_el_dia=False, lugar="", notas="",
               invitados=""):
    ahora = datetime.now()
    hoy = ahora.replace(hour=0, minute=0, second=0, microsecond=0)
    dicho = skills.usuario.get("texto") or ""

    # 1. Los bloques: los que dijo el usuario (varios con su nombre) o uno solo con lo que pasó el modelo
    if not (bloques := _bloques_del_usuario(dicho, hoy)):
        fechas = _dias(corregir_dias(dia), hoy)
        if dichas := _dias_del_usuario(dicho, fechas, hoy):
            fechas = dichas  # el usuario nombró varios días en su mensaje: esos mandan sobre el resumen del modelo
        bloques = [{"fechas": fechas, "asunto": (asunto or "").strip(), "hora": None, "minutos": None}]
        if not todo_el_dia and (en_mensaje := _tiempo(_sin_tildes(dicho))):
            bloques[0]["hora"], bloques[0]["minutos"] = en_mensaje[0], en_mensaje[1]  # "de 8 a 10": manda el usuario
    if not all(_nombre_dicho(b["asunto"], dicho) for b in bloques):
        skills.responder_directo(PREGUNTA_NOMBRE)  # Jarvis lo pregunta tal cual, con los ejemplos
        return "Falta el nombre de la reunión: se le preguntó al usuario."
    if not todo_el_dia and not hora and not all(b["hora"] for b in bloques):
        return "Falta la hora: pregúntale al usuario a qué hora es la cita (o si es todo el día)."

    # 2. Cada día de cada bloque: ¿ya pasó?, ¿ya existe?, ¿se cruza?
    citas, notas_res = [], []  # (nueva, choques, bloque) · lo que se omitió y por qué
    for b in bloques:
        h, m = (0, 0) if todo_el_dia else (b["hora"] or _hora_del_dia(hora))
        minutos = b["minutos"] or int(duracion_minutos or 60)
        un_dia_de_semana = len(b["fechas"]) == 1 and _sin_tildes(dia or "").removeprefix("el ").startswith(tuple(SEMANA))
        for fecha in b["fechas"]:
            if todo_el_dia:
                inicio, fin = fecha, fecha + timedelta(days=1)
            else:
                inicio = fecha.replace(hour=h, minute=m)
                if inicio < ahora and un_dia_de_semana and len(bloques) == 1:
                    inicio += timedelta(days=7)  # "el martes a las 9" dicho un martes a las 11 → el próximo
                fin = inicio + timedelta(minutes=minutos)
            nueva = {"asunto": b["asunto"], "inicio": inicio, "fin": fin, "todo_el_dia": bool(todo_el_dia), "libre": False}
            if fin <= ahora:
                notas_res.append(f"{_hora(nueva)} ya pasó")
                continue
            try:
                existentes = _eventos(inicio, fin)
            except RuntimeError:
                existentes = []  # calendario vacío: no hay con qué cruzarse
            # Si ya hay una cita igual (mismo asunto y hora) no se crea otra: evita duplicados al repetir la orden
            if any(_sin_tildes(e["asunto"]) == _sin_tildes(b["asunto"]) and e["inicio"] == inicio for e in existentes):
                notas_res.append(f"{_hora(nueva)} ya estaba en su calendario")
                continue
            choques = [e for e in existentes + [c[0] for c in citas] if _cruces([nueva, e])]  # también entre bloques
            citas.append((nueva, choques, b))
    if not citas:
        return "No creé ninguna cita: " + "; ".join(notas_res) + "."

    personas = []
    if invitados:
        from skills.mensajes.scripts.personas import NoEncontrada, buscar
        try:
            personas = [buscar(n) for n in re.split(r",|;| y ", invitados) if n.strip()]
        except NoEncontrada as e:
            return f"No creé la cita. {e}"
    teams = not lugar and not todo_el_dia and not SIN_TEAMS.search(_sin_tildes(dicho))

    # 3. Una sola confirmación con todo
    por_bloque = {}
    for nueva, _, b in citas:
        por_bloque.setdefault(id(b), (b, []))[1].append(nueva)
    lineas = [f"'{b['asunto']}'" + ("" if todo_el_dia else f" ({_duracion(n[0]['inicio'], n[0]['fin'])})")
              + ": " + "; ".join(_hora(x) for x in n) for b, n in por_bloque.values()]
    detalles = ("por Teams (con enlace para unirse)" if teams else f"en {lugar}" if lugar else "sin enlace de Teams")
    if personas:
        detalles += " con " + ", ".join(f"{p['nombre']} <{p['correo']}>" for p in personas)
    aviso_cruce = "".join(f"\n⚠ {_hora(n)} se cruza con '{e['asunto']}'" for n, ch, _ in citas for e in ch)
    omitidas = ("\n(No se crean: " + "; ".join(notas_res) + ")") if notas_res else ""
    titulo = f"crear {len(citas)} citas" if len(citas) > 1 else "crear la cita"
    if not confirmar(f"{titulo} {detalles}:\n" + "\n".join(lineas) + aviso_cruce + omitidas):
        return "El usuario no autorizó crear la cita. No se creó nada."

    # 4. Crearlas. Con Teams, los días de un bloque van en UNA reunión periódica (un enlace, una invitación).
    outlook = _outlook()
    grupos = []  # (asunto, [citas nuevas]) que se crean como un solo elemento de Outlook
    for b, nuevas in por_bloque.values():
        if (teams or personas) and _serie([n["inicio"].replace(hour=0, minute=0) for n in nuevas]):
            grupos.append((b["asunto"], nuevas))
        else:
            grupos += [(b["asunto"], [n]) for n in nuevas]
    sin_enlace, abiertas, creadas = [], set(), []
    from skills import segundo_plano
    # sin invitados todo pasa en segundo plano; con invitados el usuario tiene que ver las invitaciones
    with segundo_plano.trabajando() if not personas else contextlib.nullcontext():
        # 4a. Crear y guardar todas, sin abrir ventanas. (Primero todas y luego Teams: justo después de cerrar
        # la ventana de una reunión, Outlook rechaza cambios en la siguiente un instante. Prueba real del 10/11.)
        for asunto_grupo, nuevas in grupos:
            primera = nuevas[0]
            cita = outlook.CreateItem(1)  # 1 = cita
            propiedades = [("Subject", asunto_grupo),
                           # Outlook toma la hora sin zona como UTC y la corre 5 h; marcada así queda tal cual
                           ("Start", primera["inicio"].replace(tzinfo=timezone.utc))]
            if todo_el_dia:
                propiedades.append(("AllDayEvent", True))
            else:
                propiedades.append(("Duration", int((primera["fin"] - primera["inicio"]).total_seconds() // 60)))
            for propiedad, valor in propiedades:
                _poner(cita, propiedad, valor)
            if len(nuevas) > 1:
                patron = cita.GetRecurrencePattern()
                for propiedad, valor in (
                        ("RecurrenceType", 1),  # semanal, en los días de la máscara
                        ("DayOfWeekMask", _serie([n["inicio"].replace(hour=0, minute=0) for n in nuevas])),
                        ("Interval", 1),
                        ("PatternStartDate", primera["inicio"].replace(hour=0, minute=0, tzinfo=timezone.utc)),
                        ("PatternEndDate", nuevas[-1]["inicio"].replace(hour=0, minute=0, tzinfo=timezone.utc))):
                    _poner(patron, propiedad, valor)
            for propiedad, valor in (("Location", lugar or ""), ("Body", notas or ""), ("BusyStatus", 2),  # ocupado
                                     ("ReminderSet", not todo_el_dia), ("ReminderMinutesBeforeStart", 15),
                                     ("MeetingStatus", 1 if teams or personas else 0)):  # 1 = reunión
                _poner(cita, propiedad, valor)
            for p in personas:
                cita.Recipients.Add(p["correo"])
            if personas:
                cita.Recipients.ResolveAll()
            _reintentar(cita.Save)
            creadas.append((asunto_grupo, cita, getattr(cita, "EntryID", None)))

        # 4b. El enlace de Teams, una por una. Con invitados se dejan abiertas: ENVIAR lo decide el usuario.
        # Outlook abierto por Jarvis (sin su ventana principal) se cierra solo al cerrar la última ventana: al
        # cerrar la de la primera reunión, la segunda encontraba Outlook apagado (prueba real del 10/11). Una
        # ventana principal sin mostrar lo mantiene vivo; y cada cita se vuelve a buscar por su EntryID.
        principal = _ventana_principal(outlook) if teams else None  # noqa: F841 (basta con tenerla)
        for asunto_grupo, cita, entrada in creadas:
            if not teams and not personas:
                continue
            ventana, con_enlace = None, not teams
            try:
                cita = _de_nuevo(cita, entrada)
                if teams:
                    con_enlace, ventana = _reintentar(lambda: _agregar_teams(cita, abiertas))
                if personas:
                    _reintentar(cita.Save)
                    _reintentar(lambda: cita.Display(False))
                else:
                    _poner(cita, "MeetingStatus", 0)  # sin invitados: queda como cita propia, con el enlace de Teams
                    _reintentar(cita.Save)
                    _reintentar(lambda: cita.Close(0))  # 0 = guardar y cerrar la ventana del botón de Teams
                    _esperar_que_cierre(ventana)
            except Exception as e:
                # La cita ya quedó guardada en 4a: si Outlook falla aquí, se avisa y se sigue con la siguiente
                skills.registrar(f"agenda: no pude terminar '{asunto_grupo}' con Teams: {e}")
                con_enlace = False
            if not con_enlace:
                sin_enlace.append(asunto_grupo)

    # 5. Contarle al usuario
    resumen = "; ".join(lineas)
    cruces = [f"{_hora(n)} con '{e['asunto']}'" for n, ch, _ in citas for e in ch]
    if personas:
        texto = (f"Preparé {len(citas)} reunión(es) {detalles}: {resumen}. Las dejé abiertas en Outlook y NO se han "
                 "enviado: el usuario debe revisarlas y pulsar Enviar.")
    else:
        texto = f"Creé {len(citas)} cita(s) {detalles}: {resumen}."
        if not todo_el_dia:
            texto += " Recordatorio 15 min antes."
    if sin_enlace:
        texto += (f" Ojo: no pude ponerle el enlace de Teams a {', '.join(repr(s) for s in sin_enlace)}; "
                  "se puede agregar en Outlook con el botón 'Reunión de Teams'.")
    if cruces:
        texto += " Ojo, se cruzan: " + "; ".join(cruces) + "."
    if notas_res:
        texto += " No se crearon: " + "; ".join(notas_res) + "."
    return texto
