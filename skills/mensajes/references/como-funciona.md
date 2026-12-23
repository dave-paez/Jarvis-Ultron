# Cómo funciona la skill de mensajes

- **Estilo JARVIS:** el mensaje lo "escribe" JARVIS, el asistente, en nombre del señor Paez, formal y
  tratando de usted a quien lo recibe. El nombre del señor aparece una vez, en la despedida.
- **Por etapas (Teams), como una conversación real** (`PARTES` y `componer()`):
  1. Primer mensaje del día a esa persona: saludo según la hora + cuerpo
     ("Buenos días, Kevin. Reciba un cordial saludo. Necesito el reporte de octubre.").
  2. Mientras la conversación sigue: solo el cuerpo.
  3. Cuando el señor termina (despedirse=true): cuerpo (opcional) + gracias + despedida + firma
     ("Su ayuda es muy valiosa; muchas gracias de antemano. Reciba una cordial despedida de parte del
     señor Paez. — J.A.R.V.I.S."). Si no se había saludado hoy, va todo junto.
  Los correos y las notas para el propio señor van completos de una vez. La etapa de cada persona se
  anota al enviar en `datos/conversaciones.json` (correo → fecha y si sigue abierta); al día siguiente
  vuelve a empezar con saludo. Cada parte fija tiene tres variantes al azar; el nombre está en
  `REMITENTE` (scripts/mensajes.py).
- **Limpieza del cuerpo:** si el modelo mete su propio saludo, gracias genéricas o despedida
  ("Le escribo para saludarle…", "…se despide…", "muchas gracias de antemano"), `limpiar_cuerpo()`
  quita esas frases para que no se repitan. Las gracias por algo concreto se conservan.

- **Personas:** se buscan en la lista global de direcciones de Outlook (todo CARGA, ~470 entradas,
  incluidas salas y grupos), así que sirve aunque el usuario nunca haya hablado con esa persona.
  Leerla tarda ~30 s, por eso los nombres se guardan en `datos/directorio.json` y se renuevan cada 7 días.
  Para gente de fuera de la empresa hay que dar el correo completo.
- **Búsqueda:** cada palabra dicha debe ser el comienzo de una palabra del nombre ("andres gom" ≈
  "Andrés Gómez", sin importar tildes). Si hay varias coincidencias, se devuelven para preguntar.
- **Para el propio usuario:** "yo", "a mí mismo", "el señor Paez", "Paez" o su propio correo se
  resuelven con la cuenta de Outlook (`personas.yo()`: Dave Angel Paez Marquez). El mensaje cambia:
  saludo al "señor Paez", sin agradecimiento y con despedida de JARVIS ("Para usted, señor, siempre.").
- **Enviar:** redactar_mensaje no envía: arma el texto y deja una pregunta pendiente
  (`skills.preguntar`). Jarvis responde tal cual: el mensaje entre comillas y "¿Desea que lo envíe?".
  La siguiente respuesta la resuelve el código (`skills.responder_pregunta`, en brain.pensar), no el
  modelo: "sí / dale / envíalo…" envía, "no / cancela…" descarta, cualquier otra cosa descarta la
  pregunta y sigue la conversación normal. Caduca a los 10 minutos.
- **Teams:** no hay forma oficial de enviar sin permisos del administrador (Graph API), así que Jarvis
  usa la ventana de Teams con UI Automation (librería uiautomation): abre el chat con
  `msteams:/l/chat/0/0?users=<correo>`, espera a que el título de la ventana lleve el nombre de la
  persona, comprueba que la caja "Escribe un mensaje" esté vacía, pega el texto, verifica que quedó
  idéntico, pulsa "Enviar" y confirma que la caja se vació. Si algo no cuadra, no envía.
- **Sin leer (mensajes_sin_leer):** con UI Automation activa el filtro "No leído" de la lista de chats
  de Teams, lee los chats que quedan (nombre y estado; si Teams muestra un adelanto del mensaje, también)
  y deja el filtro como estaba. No abre ningún chat, así que siguen sin leer. Si Teams está cerrado lo
  abre; si está en otra sección (Calendario, Actividad) pasa a Chat.
- **Correo:** crea el correo en Outlook y llama a Send.
- **Citas con invitados:** crear_cita (skill agenda) usa esta misma búsqueda para los invitados y abre
  la invitación para que el usuario la envíe.
