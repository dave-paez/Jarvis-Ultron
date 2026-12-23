"""Cambiar de asistente: "modo Ultron" / "modo Jarvis", en vivo (sin reabrir). Se guarda en datos/identidad.json.
Cambian la personalidad, la voz, la firma y el historial del modelo; la pantalla lo nota en su siguiente consulta
(/api/progreso trae el asistente activo) y hace la transición de colores."""
import re

from nucleo import identidad
from skills import responder_directo, sin_tildes, skill, usuario

@skill("Cambia de asistente entre Jarvis y Ultron.", {}, aviso="Cambiando de asistente", solo_codigo=True,
       siempre_que=r"^\W*(?:(?:jarvis|ultron)\W*)?(?:activa(?:r)?\s+(?:el\s+)?)?(?:modo|cambia(?:r)?\s+a|"
                   r"vuelve\s+a(?:\s+ser)?|quiero\s+a)\s+(?:jarvis|ultron)\W*$")
def cambiar_asistente():
    nuevo = re.findall(r"jarvis|ultron", sin_tildes(usuario.get("texto") or ""))[-1]
    if nuevo == identidad.activa():
        texto = f"Ya está activo {identidad.PERFILES[nuevo]['nombre']}."
    else:
        identidad.guardar(nuevo)
        from nucleo import brain  # aquí y no arriba: brain carga las skills al importarse
        brain.cambiar_asistente()
        texto = ("Protocolo ULTRON en línea. J.A.R.V.I.S. ha sido desactivado, humano." if nuevo == "ultron" else
                 "J.A.R.V.I.S. de vuelta en línea, señor. Ultron ha sido desactivado.")
    responder_directo(texto)
    return texto
