---
name: musica
description: Pone música por internet (YouTube, sin descargar nada) y la controla: pausar, seguir, siguiente, anterior, volumen y detener. Úsala cuando pida poner, reproducir o escuchar una canción, artista, género o playlist, o controlar la música que suena, o administrar su música para relajarse.
recordar-respuestas: no
palabras-clave: relajarme, relajarse, relajacion, musica para relajarme, musica, cancion, canciones, reproduce, reproducir, ponme, playlist, pausa, pausar, volumen, siguiente cancion, cancion anterior, quita la musica, para la musica, deten la musica
titulo: 🎵 Música
comandos: Pon música de Metallica | Pausa la música | Siguiente canción | Sube el volumen | Quita la música | Jarvis, estoy cansado | ¿Qué canciones tengo para relajarme? | Pon la 2 | Agrega a mi música para relajarme Clair de Lune, Weightless de Marconi Union
---

# Música

1. Para poner algo usa poner_musica con lo que el usuario pidió tal cual ("salsa para trabajar", "Back in Black de AC/DC"). No inventes canciones si no las nombró.
2. Después de la canción pedida siguen sonando otras parecidas (mix de YouTube); "siguiente" las salta.
3. Pausar, seguir, siguiente, anterior, volumen o quitar la música → control_musica. Nunca digas que la pausaste o cambiaste sin usarla.
4. Música para relajarse: "estoy cansado" o "quiero relajarme" la pone sola (musica_para_relajarse); "¿cuántas/qué canciones tengo para relajarme?" muestra la lista sola (ver_musica_relajarse) y luego "pon la 2" la pone sola. Para agregar, quitar o poner una por NOMBRE ("pon Weightless", si está en esa lista) usa lista_relajarse. No inventes canciones.
5. Confirma en una frase corta con el título que devolvió la herramienta.
6. Cómo funciona por dentro (ventana, autoplay, teclas multimedia): skills/musica/references/como-funciona.md.
