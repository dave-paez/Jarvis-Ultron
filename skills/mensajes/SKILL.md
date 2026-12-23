---
name: mensajes
description: Redacta mensajes de Teams o correos para personas de la empresa, escritos por JARVIS en nombre del señor Paez, se los muestra al usuario y, si él dice que sí, los envía. Úsala cuando pida escribirle, redactarle, mandarle o decirle algo a alguien, saludar, agradecer o despedirse de una persona, preparar un correo, o cuando pregunte qué mensajes de Teams tiene sin leer.
recordar-respuestas: no
palabras-clave: sin leer, no he leido, no he revisado, mensajes nuevos, pendientes en teams, quien me escribio, mensaje, enviame, mandame, recuerdame por teams, redacta, redactale, escribele, escribe a, mandale, enviale, dile a, saluda a, saludar a, agradecele, dale las gracias, despidete, correo para, correo a
titulo: 💬 Mensajes de Teams y correo
comandos: Mándale un mensaje a Kevin diciéndole que necesito el informe de llantas | Envíame un mensaje recordándome revisar el tablero | Escríbele un correo a Paola pidiéndole las facturas | Despídete de Kevin | ¿Tengo mensajes sin leer en Teams?
---

# Mensajes

1. Usa redactar_mensaje. Teams por defecto; correo solo si el usuario dice "correo".
2. Los mensajes de Teams van como una conversación y la herramienta pone SOLA las partes fijas: el primer mensaje del día a esa persona lleva el saludo; los siguientes, solo lo que hay que decir; y cuando el usuario termina ("despídete de Kevin", "ya terminé con Kevin") se agregan las gracias y la despedida. Eso lo decide la herramienta con las palabras del usuario: tú nunca escribas saludos, gracias ni despedidas, ni inventes un cuerpo si solo pidió saludar o despedirse.
3. En cuerpo pon SOLO lo que el usuario quiere comunicar, como lo diría JARVIS: formal, tratando a la otra persona de usted y SIN nombrar al señor Paez. Ej: "Necesito el reporte de combustible de octubre." Una o dos frases, sin inventar datos.
4. Si el usuario solo quiere saludar o solo despedirse, deja cuerpo vacío. Si agradece algo concreto, ponlo en cuerpo: "Le escribo para agradecerle su ayuda con los indicadores."
5. Después de redactar_mensaje, Jarvis le muestra al usuario el mensaje entre comillas y le pregunta si lo envía; el envío lo hace el código cuando el usuario dice que sí. Tú no digas que ya se envió. Si pide un cambio, vuelve a llamar redactar_mensaje con el cuerpo corregido.
6. Si el mensaje es para el propio usuario ("envíame…", "a mí mismo", "al señor Paez"), usa para="yo": llega a su propio chat de Teams. En ese caso el cuerpo le habla a él: "Le recuerdo enviar el informe de flota a las 3."
7. "¿Qué mensajes tengo sin leer?", "¿quién me escribió?" → mensajes_sin_leer. Dile los nombres tal cual; no abre los chats, así que siguen sin leer. No ofrezcas leer su contenido: solo se ven los nombres.
8. Si la herramienta dice que hay varias personas con ese nombre, pregúntale cuál (con apellido). Si no la encuentra, pídele el nombre completo o el correo.
9. Detalles (plantilla, directorio, Teams, borradores): skills/mensajes/references/como-funciona.md.
