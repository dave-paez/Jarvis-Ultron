---
name: voz
description: EN PAUSA. Hablarle a Jarvis con el micrófono (Whisper pasa la voz a texto), activarlo diciendo "Hey Jarvis" y que responda en voz alta. Por ahora Jarvis se usa escribiendo.
recordar-respuestas: si
palabras-clave:
---

# Voz (en pausa)

Esta skill está en pausa: la carpeta empieza por "_", así que Jarvis no la carga ni la menciona.
No es una herramienta que el modelo llame, sino otra forma de hablar con Jarvis (entrada y salida
de audio), así que no tiene funciones con @skill.

## Qué hay

- scripts/voz.py: grabar y pasar a texto (faster-whisper "small", sin internet), esperar "Hey Jarvis"
  (openwakeword), detectar el fin de la frase por silencio (umbral que se adapta al ruido) y
  hablar en voz alta (pyttsx3).
- scripts/prueba_mic.py: mide el ruido del lugar y tu voz, y sugiere el valor de VOLUMEN_VOZ.

## Cómo usarla aunque esté en pausa (desde la terminal, en la carpeta de Jarvis)

- `python main.py --oir`: hablas (Enter para empezar y terminar) y Jarvis responde escrito.
- `python main.py --voz`: igual, pero Jarvis responde en voz alta.
- `python main.py --jarvis`: se activa diciendo "Hey Jarvis" y responde en voz alta.
- `python -m skills._voz.scripts.prueba_mic`: calibrar el micrófono.

## Para retomarla del todo

Pendiente: calibrar el micrófono con la voz del usuario (no se pudo verificar) y conectarla al HUD
(el panel "Voz" es decorativo). Si se renombra la carpeta a `voz`, quitar este aviso de pausa.
