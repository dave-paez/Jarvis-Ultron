# Decisiones de arquitectura de Jarvis

Cada archivo explica una decisión importante: por qué se tomó, qué otras opciones se descartaron y qué
consecuencias tiene. Las 12 primeras se registraron el 2026-11-06, después de tomarlas, a partir de lo
que se decidió mientras se construía Jarvis.

| ADR | Decisión | Estado | Fecha |
|-----|----------|--------|-------|
| [0001](0001-modelo-local-en-cpu.md) | Modelo de IA local (Ollama + qwen3:8b) en el procesador | aceptada | 2026-10 |
| [0002](0002-hud-web-local.md) | Interfaz HUD como página web local en una ventana de Edge | aceptada | 2026-10 |
| [0003](0003-skills-como-carpetas.md) | Las capacidades como skills, una carpeta por skill | aceptada | 2026-10 |
| [0004](0004-el-codigo-decide-lo-critico.md) | El código decide lo crítico, no el modelo | aceptada | 2026-11 |
| [0005](0005-barrera-de-datos-externos.md) | Barrera para los datos externos antes de las herramientas sensibles | aceptada | 2026-11-05 |
| [0006](0006-reutilizar-cache-de-ollama.md) | Prompt fijo e historial recortado en bloque (caché de Ollama) | aceptada | 2026-11-05 |
| [0007](0007-office-por-com-y-ui-automation.md) | Outlook por COM y Teams por UI Automation, en vez de Microsoft Graph | aceptada | 2026-10 |
| [0008](0008-power-bi-en-vivo-y-pbip.md) | Power BI en vivo (ADOMD) y edición solo en proyectos .pbip | aceptada | 2026-11-05 |
| [0009](0009-datos-privados-en-una-carpeta.md) | Todos los datos privados en `datos/`, con guardado atómico | aceptada | 2026-11-05 |
| [0010](0010-tono-automatico.md) | El tono lo elige el código según el contexto, sin modos | aceptada | 2026-11-05 |
| [0011](0011-musica-con-edge-oculto.md) | Música por YouTube en un Edge oculto, controlado por CDP | aceptada | 2026-10 |
| [0012](0012-voz-sin-clonar.md) | Voz neural formal con efecto, sin clonar la voz original | aceptada | 2026-11-04 |
| [0013](0013-modo-mini-del-hud.md) | Modo mini del HUD controlado por DevTools | aceptada | 2026-11-06 |

Para registrar una decisión nueva, copie [template.md](template.md) con el siguiente número.
