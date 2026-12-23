---
name: agenda
description: Consulta las reuniones de Teams y Outlook del usuario y le agenda citas. Úsala cuando pregunte qué tiene programado, por su agenda o calendario, si está libre, qué reuniones se cruzan, qué invitaciones no ha aceptado, quiénes participan en una reunión o cuánto dura, o cuando pida agendar, programar o bloquear una cita.
recordar-respuestas: no
palabras-clave: invitaciones, invitacion, sin aceptar, sin responder, sin confirmar, me invitaron, agenda, agendame, agendar, agenda una, reunión, reuniones, calendario, programado, programa una, cita, bloquea, cruzan, cruce, participan, participantes, teams
titulo: 📅 Agenda y reuniones
comandos: ¿Qué tengo hoy? | ¿Qué reuniones tengo esta semana? | ¿Qué reuniones se cruzan esta semana? | ¿Quiénes van a la reunión de indicadores? | ¿Tengo invitaciones pendientes? | Acepta solo la de compras | Agéndame mañana revisión de Power BI de 8 a 10 | Hoy y mañana revisión de Power BI, jueves y viernes automatización de 2 a 4 | Agenda el viernes a las 3 seguimiento de combustible con Kevin
---

# Agenda de Teams / Outlook

1. La agenda cambia: consulta SIEMPRE con una herramienta. Nunca respondas de memoria ni repitas lo que dijiste antes en la conversación.
2. Elige la herramienta según la pregunta:
   - "¿Qué tengo hoy / mañana / esta semana?" → ver_agenda.
   - "¿Qué reuniones se cruzan?" → reuniones_cruzadas.
   - "¿Tengo invitaciones sin aceptar?", "¿a qué me invitaron?" → invitaciones_sin_responder. En ver_agenda las que no ha aceptado salen con "⏳ INVITACIÓN SIN ACEPTAR": díselo, para que no crea que ya las confirmó.
   - "¿Quiénes participan?", "¿cuánto dura?", "¿de qué trata?" → detalle_reunion con parte del asunto.
   - "Agéndame…", "programa una cita…", "bloquea el viernes de 8 a 10…" → crear_cita.
   - Si pide un MENSAJE ("envíame un mensaje recordándome…", "mándale un mensaje que diga que hay reunión…") NO es una cita: usa redactar_mensaje (skill mensajes).
3. Consulta sin pedir permiso: leer la agenda no cambia nada.
4. Para crear_cita pasa el día tal como lo dijo el usuario ("mañana", "viernes", "de lunes a miércoles", "toda la semana"); no calcules la fecha. Si nombra VARIOS bloques ("hoy y mañana revisión de Power BI, jueves y viernes automatización"), haz UNA sola llamada: el código separa los bloques con sus nombres y horas. El NOMBRE es obligatorio: si el usuario no lo dijo, pasa asunto vacío y NO inventes uno ("Reunión", "Seguimiento"): el código le pregunta con ejemplos. Si no dijo la hora, pregúntala antes de llamarla. Por defecto es reunión de Teams con enlace (casi todas son por llamada); sin Teams solo si dice presencial, da un lugar o pide bloquear tiempo. crear_cita ya le pide confirmación al usuario: no la pidas tú otra vez. Si pide reunirse con alguien ("con Andrés"), pásalo en invitados: Jarvis prepara la invitación y el usuario la envía. Si la herramienta dice que hay varias personas con ese nombre, pregúntale cuál.
5. Si la herramienta dice que el calendario aparece vacío, no digas que el usuario está libre: dile que abra Outlook clásico y espere a que sincronice.
6. Si necesitas más detalles técnicos, lee skills/agenda/references/outlook.md con leer_archivo.
