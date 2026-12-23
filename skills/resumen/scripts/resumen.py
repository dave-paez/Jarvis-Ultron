"""Resumen del día: reuniones que quedan hoy (y cruces), clima y lluvia, chats de Teams sin leer,
recordatorios de hoy y las noticias más importantes del sector, en una sola respuesta. Lo arma el código y Jarvis lo dice tal cual: es mucho
más rápido que esperar a que el modelo lo redacte, y no se le escapan datos."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

from nucleo.saludos import CORRECTO, _momento
import skills
from skills import SKILLS, responder_directo, skill

def _agenda(ahora):
    from skills.agenda.scripts import agenda
    hoy = ahora.replace(hour=0, minute=0, second=0, microsecond=0)
    try:
        eventos = agenda._eventos(hoy, hoy + timedelta(days=1))
    except Exception as e:
        return f"No pude leer su agenda ({e})."
    quedan = [e for e in eventos if e["fin"] > ahora]
    if not eventos:
        return "No tiene reuniones hoy."
    if not quedan:
        return f"Ya pasaron sus {len(eventos)} reuniones de hoy; la tarde está libre."
    cruces = agenda._cruces(quedan)
    lineas = []
    for e in quedan:
        hora = "todo el día" if e["todo_el_dia"] else f"{e['inicio']:%H:%M}-{e['fin']:%H:%M}"
        linea = f"- {hora}: {e['asunto']}" + (" (Teams)" if e["teams"] else "")
        if e.get("estado") == "sin responder":
            linea += " ⏳ sin aceptar"
        if e["inicio"] <= ahora:
            linea += " ← en curso"
        con = [b["asunto"] if a is e else a["asunto"] for a, b, _ in cruces if e in (a, b)]
        if con:
            linea += f" ⚠ se cruza con {', '.join(con)}"
        lineas.append(linea)
    total = f"Le quedan {len(quedan)} reuniones hoy" if len(quedan) > 1 else "Le queda 1 reunión hoy"
    return f"{total}:\n" + "\n".join(lineas)

def _clima():
    from skills.clima.scripts import clima
    try:
        d = clima.datos_ahora()
    except Exception as e:
        return f"No pude consultar el clima ({e})."
    # "con tormenta" → "hay tormenta"; "nublado" → "está nublado"
    cielo = d["cielo"]
    cielo = f"hay {cielo.removeprefix('con ')}" if cielo.startswith("con ") else f"está {cielo}"
    texto = f"En {d['lugar']} hace {d['temperatura']}° y {cielo}."
    if (d.get("sensor") or {}).get("lloviendo_cerca"):
        texto += " Está lloviendo cerca, según el sensor de SIATA."
    horas = d.get("proximas_horas") or []
    if horas:
        lluvia = max(horas, key=lambda h: h["prob_lluvia"])
        if lluvia["prob_lluvia"] >= 50:
            texto += f" Hay {lluvia['prob_lluvia']} % de probabilidad de lluvia hacia las {lluvia['hora']}: lleve paraguas."
        else:
            texto += " No se espera lluvia en las próximas horas."
    return texto

def _teams():
    try:
        texto = SKILLS["mensajes_sin_leer"]["fn"]()
    except Exception as e:
        return f"No pude revisar Teams ({e})."
    if texto.startswith("No tiene"):
        return "En Teams está al día."
    return "En Teams tiene " + texto.replace(" chats con mensajes sin leer:", " chats sin leer:")

def _recordatorios(ahora):
    from skills.recordatorios.scripts import recordatorios
    fin_del_dia = ahora.replace(hour=23, minute=59)
    lista = recordatorios.pendientes(hasta=fin_del_dia)
    if not lista:
        return ""
    return "Recordatorios de hoy:\n" + "\n".join(
        f"- {datetime.fromisoformat(r['cuando']):%H:%M}: {r['que']}" for r in lista)

def _fechas(ahora):
    """Fechas guardadas en la memoria (cumpleaños, aniversarios) de hoy y de los próximos 7 días."""
    from skills.memoria.scripts import memoria
    lineas = []
    for cuando, faltan, dato in memoria.fechas_proximas(ahora.date(), dias=7):
        cuando_txt = "Hoy" if faltan == 0 else "Mañana" if faltan == 1 else f"En {faltan} días ({cuando:%d/%m})"
        lineas.append(f"- {cuando_txt}: {dato.rstrip('.')}")
    return "Fechas para tener en cuenta:\n" + "\n".join(lineas) if lineas else ""

def _noticias():
    """Las 3 noticias del sector que más pesan (las que cubren más medios y tocan ACPM, peajes, paros…)."""
    from skills.noticias.scripts import noticias
    try:
        lineas = noticias.resumen_importantes(3)
    except Exception:
        return ""  # sin internet o Google cambió algo: el resumen sale igual, sin noticias
    return "Noticias del sector que más pesan:\n" + lineas if lineas else ""

@skill("Resumen del día en una sola respuesta: reuniones que quedan hoy y cruces, clima y lluvia, "
       "chats de Teams sin leer, recordatorios de hoy y las noticias más importantes del sector. Úsala para 'resumen del día', "
       "'¿cómo arranca mi día?', '¿qué hay para hoy?'.", {}, aviso="Preparando su resumen",
       siempre_que=r"resumen (del|de mi|de hoy|diario)|resumen de hoy|como (arranca|empieza|pinta|viene) "
                   r"(mi|el) dia|que hay para hoy|ponme al dia(?!\s+(?:con|sobre|en|del?)\b(?!\s+hoy\b))|briefing", datos_externos=True)
def resumen_del_dia():
    ahora = datetime.now()
    with ThreadPoolExecutor(max_workers=1) as hilo:
        noticias = hilo.submit(_noticias)  # se buscan en internet mientras se lee Outlook
        partes = _partes(ahora)
        if titulares := noticias.result():
            partes.append(f"📰 {titulares}")
    if leccion := _aprender():
        partes.append(leccion)
    # Con invitaciones sin aceptar, termina preguntando si las acepta; si no, "¿Por dónde empezamos?"
    texto = _con_invitaciones("\n\n".join(partes)) or "\n\n".join(partes + ["¿Por dónde empezamos, señor?"])
    responder_directo(texto)  # Jarvis lo dice tal cual, sin pasar por el modelo
    return texto

def _aprender():
    """La palabra del día en inglés (Jarvis la pronuncia) y el dato curioso. '' si algo falla."""
    try:
        from skills.aprender.scripts import aprender
        return aprender.para_el_resumen()
    except Exception:
        return ""  # el resumen sale igual

def _con_invitaciones(texto):
    """'… ⏳ Señor, tiene N reuniones pendientes por aceptar: … ¿Desea aceptarlas?' (un "sí" las acepta).
    None si no hay invitaciones pendientes, si Outlook no respondió o si ya hay otra pregunta esperando."""
    from skills.agenda.scripts import agenda
    try:
        if not (pendientes := agenda._pendientes()):
            return None
        pregunta = agenda.preguntar_por_pendientes(pendientes, encabezado=texto + "\n\n⏳ ")
    except Exception:
        return None
    skills.pregunta_hecha()  # el resumen ya la dice: que no quede como "nueva" para el siguiente turno
    return pregunta

def _partes(ahora):
    partes = [f"{CORRECTO[_momento()]}, señor. Son las {ahora:%H:%M}. Este es su resumen:",
              f"📅 {_agenda(ahora)}", f"🌦 {_clima()}", f"💬 {_teams()}"]
    if recordar := _recordatorios(ahora):
        partes.append(f"⏰ {recordar}")
    try:
        if fechas := _fechas(ahora):
            partes.insert(1, f"🎂 {fechas}")  # va de primero: un cumpleaños importa más que el clima
    except Exception:
        pass  # una memoria dañada no debe tumbar el resumen (leer_json ya la aparta y lo registra)
    return partes
