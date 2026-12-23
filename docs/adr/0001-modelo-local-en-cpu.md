# ADR-0001: Modelo de IA local (Ollama + qwen3:8b) en el procesador

**Fecha**: 2026-10 (registrado el 2026-11-06)
**Estado**: aceptada
**Decidieron**: señor Paez, con Claude

## Contexto

Jarvis lee datos de CARGA: Excel de flota, agenda, chats de Teams, correos, el directorio y reportes de
Power BI. El PC no tiene tarjeta gráfica: Intel Core Ultra 5 225U con 15 GB de RAM. Mandar esos datos a
un servicio en la nube exigiría la aprobación de la empresa.

## Decisión

El modelo corre en el propio PC con Ollama. Se usa `qwen3:8b` con `think=False`, `num_ctx` de 16384 y
`keep_alive` de 30 minutos.

## Alternativas consideradas

### Modelos en la nube (Ollama Cloud, DeepSeek)
- **Pros**: modelos mucho más capaces; respuestas en segundos.
- **Contras**: los datos de la empresa salen del PC; tiene costo por tokens; requiere autorización de la empresa.
- **Por qué no**: la privacidad pesa más que la velocidad. Queda abierta una vía híbrida si la empresa lo aprueba.

### Un modelo más pequeño (qwen3.5:4b) o distinto (gemma4:e4b)
- **Pros**: el de 4B sería casi el doble de rápido.
- **Contras**: hay menos margen de calidad en las herramientas y en el español. Gemma consume mucha RAM.
- **Por qué no**: todavía no se ha medido; está pendiente una comparación con preguntas reales.

## Consecuencias

### Positivas
- Ningún dato sale del PC, salvo la voz de los recordatorios: ver ADR-0012.
- No hay costo por uso.

### Negativas
- Es lento: entre 15 segundos y 2 minutos por respuesta.
- Un modelo de 8B se equivoca de herramienta y se inventa datos. Por eso el código toma las decisiones
  críticas (ADR-0004).

### Riesgos
- La RAM queda justa con Power BI abierto. Mitigación: `keep_alive` y no abrir varios reportes a la vez.
