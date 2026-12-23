"""Leer correos de Outlook: los no leídos y buscar por remitente, asunto o texto. Solo LEE: no marca
como leído, no borra ni responde (para enviar está la skill de mensajes). El contenido de un correo lo
escribió otra persona: va marcado como datos externos (puede traer órdenes escondidas)."""
import re
from datetime import datetime, timedelta

from skills import skill
from skills.agenda.scripts.agenda import _formato_fecha, _outlook

from skills import sin_tildes as _sin_tildes  # noqa: E402 (una sola versión en todo Jarvis)

def _bandeja():
    return _outlook().GetNamespace("MAPI").GetDefaultFolder(6)  # 6 = bandeja de entrada

def _cuerpo(correo, largo):
    """Texto del correo sin el historial citado (De:/From: …) ni espacios de sobra."""
    texto = correo.Body or ""
    texto = re.split(r"\n\s*(De|From|Enviado el|El .{5,60} escribió):", texto, maxsplit=1)[0]
    texto = re.sub(r"\s+", " ", texto).strip()
    return texto[:largo] + ("…" if len(texto) > largo else "")

def _remitente(correo):
    return correo.SenderName or getattr(correo, "SenderEmailAddress", "") or "(desconocido)"

def _linea(correo, largo=160):
    hora = correo.ReceivedTime.replace(tzinfo=None)
    cuando = f"{hora:%H:%M}" if hora.date() == datetime.now().date() else f"{hora:%d/%m %H:%M}"
    adjuntos = f" 📎{correo.Attachments.Count}" if correo.Attachments.Count else ""
    return f"- {cuando} · {_remitente(correo)} · «{correo.Subject or '(sin asunto)'}»{adjuntos}: {_cuerpo(correo, largo)}"

@skill("Muestra los correos de Outlook SIN LEER de la bandeja de entrada (remitente, asunto y el comienzo). "
       "No los marca como leídos. Úsala cuando pregunte qué correos tiene o si le escribió alguien.",
       {"cantidad": {"type": "integer", "description": "Opcional: cuántos mostrar (por defecto 10)"}},
       opcionales=("cantidad",), aviso="Revisando su correo", datos_externos=True)
def correos_sin_leer(cantidad=10):
    items = _bandeja().Items.Restrict("[UnRead] = True")
    items.Sort("[ReceivedTime]", True)
    total = items.Count
    if not total:
        return "No tiene correos sin leer en la bandeja de entrada."
    lineas = []
    for correo in items:
        if len(lineas) >= max(1, min(int(cantidad or 10), 25)):
            break
        if getattr(correo, "Class", 43) == 43:  # 43 = correo (se saltan invitaciones y avisos)
            lineas.append(_linea(correo))
    extra = f"\n(y {total - len(lineas)} más)" if total > len(lineas) else ""
    return f"{total} correo(s) sin leer:\n" + "\n".join(lineas) + extra

@skill("Busca correos de Outlook por remitente, asunto o texto en los últimos días. Si encuentra uno solo, "
       "da su contenido completo. Úsala para '¿qué me escribió X?', 'busca el correo de…', 'léeme el correo…'.",
       {"texto": {"type": "string", "description": "Nombre del remitente, palabra del asunto o del contenido"},
        "dias": {"type": "integer", "description": "Opcional: cuántos días atrás buscar (por defecto 14)"}},
       opcionales=("dias",), aviso="Buscando en su correo", datos_externos=True)
def buscar_correos(texto, dias=14):
    buscado = _sin_tildes(texto).strip()
    if not buscado:
        return "Error: falta qué buscar (remitente, asunto o una palabra)."
    desde = datetime.now() - timedelta(days=max(1, min(int(dias or 14), 90)))
    items = _bandeja().Items.Restrict(f"[ReceivedTime] >= '{desde.strftime(_formato_fecha())}'")
    items.Sort("[ReceivedTime]", True)
    hallados = []
    for correo in items:
        if getattr(correo, "Class", 43) != 43:
            continue
        donde = _sin_tildes(f"{_remitente(correo)} {correo.Subject} {(correo.Body or '')[:3000]}")
        if all(p in donde for p in buscado.split()):
            hallados.append(correo)
            if len(hallados) >= 8:
                break
    if not hallados:
        return f"No encontré correos con '{texto}' en los últimos {dias} días."
    if len(hallados) == 1:
        c = hallados[0]
        return (f"Correo de {_remitente(c)}, {c.ReceivedTime.replace(tzinfo=None):%d/%m/%Y %H:%M}, "
                f"asunto «{c.Subject or '(sin asunto)'}»:\n{_cuerpo(c, 3000)}")
    return f"{len(hallados)} correos con '{texto}' (más recientes primero):\n" + "\n".join(
        _linea(c, 120) for c in hallados) + "\nSi quiere uno completo, busque con más detalle (ej. el asunto)."
