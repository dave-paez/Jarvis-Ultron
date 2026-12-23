# ADR-0002: Interfaz HUD como página web local en una ventana de Edge

**Fecha**: 2026-10 (registrado el 2026-11-06)
**Estado**: aceptada
**Decidieron**: señor Paez, con Claude

## Contexto

Se quería una pantalla completa al estilo Iron Man: chat, agenda, clima, música y estado del sistema. Todo
debía funcionar en Python, sin instalar frameworks pesados.

## Decisión

`jarvis_hud.py` levanta un `ThreadingHTTPServer` que solo escucha en 127.0.0.1:8765 y sirve `web/index.html`.
La ventana es Edge en modo aplicación (`--app`), con su propio perfil en `datos/perfil-hud/`.
- **Protección de la API**: un token aleatorio en cada sesión (cabecera `X-Token`) y un control de la
  cabecera `Host`.
- **Una sola respuesta a la vez**: el estado "ocupado" evita que dos peticiones al modelo corran juntas.

## Alternativas consideradas

### Tkinter (`app.py`)
- **Pros**: viene con Python y no necesita navegador.
- **Contras**: la interfaz se ve anticuada y cuesta animarla.
- **Por qué no**: se conserva solo como ventana sencilla de respaldo.

### Electron o PyQt
- **Pros**: son aplicaciones de escritorio "de verdad".
- **Contras**: son pesadas de instalar y mantener en un PC de la empresa.
- **Por qué no**: no aportan nada que Edge en modo aplicación no dé ya.

## Consecuencias

### Positivas
- HTML y CSS dan total libertad visual.
- No hay que instalar nada: Edge viene con Windows.

### Negativas
- El token viaja en la línea de comandos de Edge, donde otro proceso del mismo usuario puede leerlo.
  Está pendiente en la auditoría.
- Como no hay WebSocket, el chat pregunta por novedades cada cierto tiempo.

### Riesgos
- Un dato de internet (el clima) insertado en la página podría ejecutar código. Mitigación: todo pasa
  por `esc()`.
