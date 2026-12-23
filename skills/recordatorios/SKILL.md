---
name: recordatorios
description: Anota recordatorios con hora y avisa a esa hora con una notificación de Windows, voz y en la pantalla de Jarvis. Se crean SOLO cuando el usuario dice "recuérdame…". También muestra o borra los recordatorios pendientes.
recordar-respuestas: no
palabras-clave: recuerdame, recuerdeme, recordatorio, recordatorios
titulo: ⏰ Recordatorios
comandos: Recuérdame a las 3 enviar el informe | Recuérdame en 20 minutos llamar a mi mamá | ¿Qué recordatorios tengo? | Borra el recordatorio del informe
---

# Recordatorios

1. Solo con la palabra "recuérdame" o "recuérdeme": "Recuérdame a las 3 enviar el informe" → crear_recordatorio(que="enviar el informe", hora="3 pm"). Pasa la hora y el día tal como los dijo ("en 20 minutos", "mañana"); no calcules la hora tú.
2. "Recuerda…", "acuérdate…", "ten en cuenta…" NO son recordatorios: son la skill memoria.
3. Si dijo "recuérdame" pero no cuándo, pregúntale la hora antes de crearlo.
4. "¿Qué recordatorios tengo?" → ver_recordatorios. "Borra el del informe" → borrar_recordatorio.
5. No es una cita ni un mensaje: "envíame un mensaje…" es la skill mensajes; "agéndame…" es crear_cita.
6. Confirma corto con el día y la hora que devolvió la herramienta.
