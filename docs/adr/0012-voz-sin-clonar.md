# ADR-0012: Voz neural formal con efecto, sin clonar la voz original de Jarvis

**Fecha**: 2026-11-04 (registrado el 2026-11-06)
**Estado**: aceptada
**Decidieron**: señor Paez

## Contexto

Se quería que los recordatorios se escucharan en voz alta, y el usuario preguntó por la "voz original" de
Jarvis. Esa voz pertenece a actores reales: Paul Bettany y los actores del doblaje.

## Decisión

La voz es **Álvaro** (es-ES, edge-tts), un poco más lenta y grave, con un efecto "holográfico" de ffmpeg:
un leve coro y un eco corto. Sin internet se usa la voz de Windows (Raúl), y si no hay ffmpeg suena sin
efecto. El código está en `skills/recordatorios/scripts/hablar.py`.

## Alternativas consideradas

### Clonar la voz del actor
- **Pros**: sonaría como en la película.
- **Contras**: suplanta a una persona real sin su permiso e infringe derechos de autor.
- **Por qué no**: no es correcto.

### Solo la voz de Windows
- **Pros**: no necesita internet y nada sale del PC.
- **Contras**: suena robótica.
- **Por qué no**: queda como respaldo cuando no hay internet.

## Consecuencias

### Positivas
- Suena al estilo de Jarvis sin imitar a nadie.

### Negativas
- El texto de cada recordatorio pasa por los servidores de Microsoft (edge-tts). Es la única excepción a
  ADR-0001.
