---
name: clima
description: Da el clima en tiempo real y el pronóstico en el Valle de Aburrá (Medellín y municipios cercanos), con la lluvia medida por el sensor de SIATA más cercano. Úsala cuando pregunte por el clima, el tiempo, si llueve o va a llover, la temperatura, el pronóstico, si necesita paraguas, o cuando diga dónde está ubicado.
recordar-respuestas: no
palabras-clave: clima, tiempo hace, llueve, lloviendo, lluvia, llover, pronostico, temperatura, calor, frio, paraguas, sombrilla, aguacero, ubicado, vivo en
titulo: 🌦 Clima
comandos: ¿Cómo está el clima? | ¿Va a llover hoy? | ¿Cómo estará el clima mañana en Envigado? | Normalmente estoy en Laureles
---

# Clima y pronóstico

1. El clima cambia cada minuto: consulta SIEMPRE con una herramienta, nunca respondas de memoria.
2. "¿Cómo está el clima?", "¿está lloviendo?" → clima_ahora. "¿Va a llover?", "pronóstico", "mañana" → pronostico.
3. Si el usuario nombra un lugar ("en Envigado", "en Laureles"), pásalo en lugar. Si dice dónde está ubicado normalmente, guárdalo con fijar_ubicacion.
4. La lluvia del sensor SIATA es una medición real; el resto es un modelo. Si el sensor dice que llueve, créele al sensor.
5. Responde corto, como para leer en voz alta: temperatura, cómo está el cielo, si llueve cerca y un consejo (paraguas, bloqueador).
6. Fuentes, frecuencia de actualización y significado de los datos: skills/clima/references/fuentes.md.
