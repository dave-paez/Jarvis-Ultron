# ADR-0004: El código decide lo crítico, no el modelo

**Fecha**: 2026-11 (registrado el 2026-11-06)
**Estado**: aceptada
**Decidieron**: señor Paez, con Claude

## Contexto

El modelo de 8B falló varias veces:
- inventaba parámetros (`para` en `recordar`);
- repetía respuestas viejas en vez de volver a consultar;
- escogía la herramienta equivocada ("recuerda" contra "recuérdame");
- no distinguía bien un "sí" de un "¿qué?".

Que se mande un mensaje, se cree una cita o se borre memoria no puede depender de que el modelo acierte.

## Decisión

Las decisiones con efectos reales las toma el código, de forma determinista:

- **Confirmaciones de sí o no**: `preguntar()` y `responder_pregunta()`. Un envío necesita una palabra
  que de verdad signifique sí, y nunca lo decide el modelo.
- **Consultas que se hacen siempre**: `siempre_que`, que se ejecuta antes del modelo (por ejemplo, los
  mensajes sin leer o el resumen del día).
- **Respuestas que se dicen tal cual**: `responder_directo()`, que el modelo no reescribe (el resumen y
  las confirmaciones).
- **Elegir herramienta por la palabra del usuario**: `herramienta_equivocada()`. "Recuérdame" va a un
  recordatorio; "recuerda" va a la memoria.
- **Datos inventados**: se rechazan los parámetros que la herramienta no tiene, y se le explica al modelo.
- **Límites**: como mucho 6 vueltas de herramientas y 15 minutos por respuesta.

## Alternativas consideradas

### Solo instrucciones en el prompt
- **Pros**: no hay que escribir código.
- **Contras**: el modelo de 8B las ignora o las mezcla; ya se comprobó varias veces.
- **Por qué no**: las instrucciones pueden fallar; el código no.

### Un modelo más grande
- **Pros**: obedecería mejor.
- **Contras**: sería más lento en CPU o tendría que ir a la nube (ADR-0001).
- **Por qué no**: no está disponible en este equipo.

## Consecuencias

### Positivas
- Nada se envía, agenda ni borra sin el sí explícito del usuario.
- Los errores del modelo se corrigen en la misma respuesta.

### Negativas
- Hay reglas de palabras que se mantienen a mano (sí y no, memoria y recordatorios).
- Una frase poco común puede no reconocerse. En ese caso se descarta y no se actúa: se prefiere no hacer
  nada antes que hacer algo indebido.

### Riesgos
- Las listas de palabras se quedan cortas. Mitigación: las pruebas de `tests/` cubren las frases reales.
