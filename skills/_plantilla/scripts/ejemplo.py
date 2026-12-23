"""Ejemplo de herramienta. Cada función con @skill es algo que Jarvis puede usar."""
from skills import skill


@skill("Qué hace la herramienta, en una frase. Jarvis la elige leyendo esto.",
       {"ciudad": {"type": "string", "description": "Para qué sirve este parámetro"},
        "dias": {"type": "integer", "description": "Opcional: cuántos días"}},
       opcionales=("dias",),
       aviso="Consultando el ejemplo")  # lo que se ve mientras trabaja ("⚙ Consultando el ejemplo")
def herramienta_de_ejemplo(ciudad, dias=1):
    # Devuelve siempre texto: es lo que lee Jarvis para responder.
    # Si algo falla, lanza una excepción con un mensaje claro: Jarvis lo verá como "Error: ...".
    return f"Resultado para {ciudad} en {dias} día(s)."
