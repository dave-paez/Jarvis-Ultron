# Cómo lee Jarvis el calendario de Outlook

Referencia para la skill `agenda`. Útil para entender respuestas raras o depurar.

## De dónde salen los datos

- Se leen del **Outlook clásico** instalado (no del "Nuevo Outlook"), con su calendario por defecto.
- Las reuniones de Teams viven en ese mismo calendario: se reconocen porque el lugar dice "Microsoft Teams".
- Si Outlook está cerrado, Jarvis lo abre en segundo plano y espera ~20 s.
- Las reuniones periódicas se expanden: cada repetición cuenta como una reunión.

## Qué se descarta

| Caso | Por qué |
|---|---|
| Reuniones canceladas | Ya no ocurren |
| Eventos de todo el día (festivos, cumpleaños) | No cuentan para cruces |
| Eventos marcados como "Libre" | No ocupan tiempo, no cuentan para cruces |

## Estados de respuesta de los participantes

| Estado | Significado |
|---|---|
| organizador | Quien creó la reunión |
| aceptó / rechazó / provisional | Lo que respondió a la invitación |
| sin respuesta | No ha respondido |

Tipo de participante: obligatorio, opcional o sala/recurso.

## Problemas conocidos

- **Calendario vacío aunque hay reuniones**: Outlook clásico no ha terminado de sincronizar. Abrirlo y esperar unos minutos.
- **Fechas**: Outlook filtra en el formato regional de Windows (día/mes o mes/día); el script lo detecta solo.

## Crear citas (crear_cita)

- Crea un `AppointmentItem` (CreateItem(1)) sin destinatarios: queda solo en el calendario del
  usuario y no se envía ningún correo. Ocupado, con recordatorio 15 min antes (salvo todo el día).
- Siempre pasa por `confirmar()` (ventana Sí/No del HUD) mostrando día, hora, duración y cruces.
- Fechas: el modelo pasa el día como lo dijo el usuario ("mañana", "viernes") y el código calcula la
  fecha; "a las 3" sin am/pm se toma como 15:00.
- Varios días en una sola llamada (`_dias`): "de mañana al viernes", "a partir de mañana hasta el viernes",
  "miércoles, jueves y viernes", "del 10/11 al 14/11", "esta semana", "la próxima semana". En los rangos se
  saltan sábado y domingo (salvo que el rango empiece o termine en uno). Se crea una cita por día, con UNA
  sola confirmación; los días que ya pasaron se omiten.
- Sin duplicados: si ese día ya hay una cita con el mismo asunto a la misma hora, no se crea otra (pasaba al
  repetir la orden: quedaban dos reuniones iguales).
- Zona horaria: pywin32 manda la hora sin zona como UTC y Outlook la corre 5 h. Por eso `Start` se
  asigna con `tzinfo=timezone.utc` sobre la hora local, que es como Outlook la devuelve al leer.

## Bloques, nombre obligatorio y Teams (10/11/2026)

- **Varios bloques en una frase** (`_bloques_del_usuario`): "hoy y mañana revisión de Power BI, jueves y viernes
  automatización de 2 a 4" → un bloque por grupo de días, cada uno con su nombre y su hora. Lo arma el código con
  las palabras del usuario. También entiende el nombre antes de los días ("revisión de Power BI hoy y mañana…").
- **Días mal escritos**: "vernes" → viernes (`corregir_dias`, 85 % de parecido, palabras de 5+ letras).
- **Horas del usuario mandan**: "de 8 a 10" fija inicio y duración (120 min) aunque el modelo pase otra cosa.
  "en la mañana" / "de la mañana" no es "mañana" (el día).
- **Nombre obligatorio** (`_nombre_dicho`): al menos una palabra con contenido del asunto debe estar en lo que
  escribió el usuario. Si no ("Reunión", "Reunión de seguimiento" inventados), Jarvis pregunta con
  `PREGUNTA_NOMBRE`, que trae ejemplos por días.
- **Teams por defecto**: Jarvis abre la reunión y pulsa "Reunión de Teams" (complemento TeamsAddin.FastConnect)
  con UI Automation; el complemento pone el lugar y el enlace (~6 s, a veces más de 20). Sin Teams si el usuario
  dice presencial, da un lugar o pide bloquear tiempo (`SIN_TEAMS`).
- **Reunión periódica**: con Teams o invitados, los días de un bloque que forman "todos los X entre el primero y
  el último" se crean como UNA serie semanal (`_serie`): un enlace y una invitación. Sin invitados queda como
  cita propia (MeetingStatus 0) con el enlace.
- **Outlook ocupado**: justo después de cerrar la ventana de una reunión, Outlook rechaza cambios un instante.
  Por eso primero se crean y guardan todas (4a) y luego se pone Teams una por una (4b), con reintentos
  (`_poner`, `_reintentar`). Si se guarda y cierra antes de que llegue el enlace, Outlook deja abierto un
  "¿Desea guardar los cambios?" que bloquea todo: hay que esperar al enlace.

## Invitaciones sin aceptar: avisar y responder (13/11/2026)

- `_pendientes()`: invitaciones sin responder de los próximos 30 días (calendario + bandeja), agrupadas por
  `GlobalAppointmentID`: una reunión semanal sale una vez ("se repite: 4 veces").
- Jarvis pregunta "Señor, tiene N reuniones pendientes por aceptar… ¿Desea aceptarlas?" en: la consulta de
  invitaciones, `ver_agenda` (si en el periodo hay alguna), el resumen del día y un aviso automático del HUD
  (cada 10 min, solo con Outlook ya abierto; cada invitación se avisa una vez, en `datos/invitaciones_avisadas.json`).
- Con el "sí" del usuario (lo resuelve el código, `skills.preguntar`), `_responder` llama `Respond(3, True)` y
  `Send()`: el organizador recibe la aceptación, igual que al pulsar Aceptar en Outlook. De una reunión periódica
  se responde la serie completa. `responder_invitaciones` sirve para una sola ("acepta solo la de…") o para
  rechazar / responder provisional, también con el sí del usuario.
