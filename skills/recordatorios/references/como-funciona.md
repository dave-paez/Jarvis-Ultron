# Cómo funcionan los recordatorios

- **Dónde se guardan:** `datos/recordatorios.json` (qué y cuándo). Apenas suena,
  se borra. No hay límite de cantidad y no van a la memoria de Jarvis (no ocupan espacio del modelo).
- **Cuándo suenan:** el HUD (y `main.py`) arrancan un hilo que revisa cada 20 s (`iniciar()`). A la
  hora: notificación de Windows con sonido de recordatorio y botón "Entendido", y el aviso
  "⏰ Señor, le recuerdo: …" en el chat de Jarvis.
- **Voz:** además, Jarvis lo dice en voz alta (`scripts/hablar.py`): voz neural de Álvaro (España,
  edge-tts, necesita internet) un poco más lenta y grave, con un efecto "holográfico" de ffmpeg
  (leve coro + eco corto). Sin internet usa la voz de Windows (Raúl); sin ffmpeg, suena sin efecto.
  Es una voz formal con efecto de sistema, no una imitación de ningún actor.
- **Si Jarvis estaba cerrado** a esa hora, avisa apenas se abre, indicando para cuándo era.
- **Notificación:** PowerShell + `Windows.UI.Notifications` con el identificador de PowerShell, así
  que no hay que instalar nada. Si Windows tiene activado "No molestar", la notificación va directo
  al centro de notificaciones.
- **Horas:** el modelo pasa la hora tal como la dijo el usuario y el código la calcula (`cuando()`):
  "15:00", "3 pm", "a las 3" (= 15:00), "en 20 minutos", "en una hora", "en hora y media",
  "en media hora", y el día: "hoy", "mañana", "pasado mañana", "viernes", "7/11", "2026-11-07".
