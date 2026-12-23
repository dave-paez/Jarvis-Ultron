# ADR-0006: Prompt fijo e historial recortado en bloque para reutilizar el caché de Ollama

**Fecha**: 2026-11-05 (registrado el 2026-11-06)
**Estado**: aceptada
**Decidieron**: señor Paez, con Claude

## Contexto

En el procesador, Ollama tarda varios minutos en leer unos 10.000 tokens de instrucciones. Cuando el
**principio** del prompt es idéntico al de la pregunta anterior, reutiliza lo que ya leyó: medido, unos
4 segundos. En cambio, quitar el turno más viejo en cada pregunta cambiaba ese principio y las
respuestas pasaban a tardar de 2 a 9 minutos.

## Decisión

- **Las instrucciones son un texto fijo**: el núcleo, los `SKILL.md`, la personalidad y la memoria.
- **Lo que cambia en cada mensaje va en el mensaje del usuario**: la hora, la pista de skills, la nota de
  tono y el contexto de la pregunta pendiente.
- **El historial se recorta en bloque**: cuando pasa de 10 turnos, baja a 4. Así solo se relee una vez
  cada 6 preguntas.
- **Los resultados de las herramientas se resumen** antes de entrar al historial: 500 caracteres guardados
  y 6.000 en el turno en curso.
- **La memoria va justo después de las instrucciones**, como un par de mensajes, y no dentro de ellas
  (cambio del 2026-11-06). Guardar un dato ya no obliga a releer las ~10.000 fichas de instrucciones:
  medido, 13 segundos en vez de 2 a 5 minutos.
- **Cada mensaje del usuario se guarda tal como se envió**, con su hora y su tono, para que el
  historial sea idéntico en la siguiente pregunta.

## Alternativas consideradas

### Historial deslizante (quitar el turno más viejo)
- **Pros**: el contexto siempre tiene el mismo tamaño.
- **Contras**: rompe el caché en cada pregunta (medido: de 2 a 9 minutos).
- **Por qué no**: es la causa de la lentitud que se corrigió.

### Historial sin límite
- **Pros**: nunca rompe el caché.
- **Contras**: se pasa del espacio del modelo y Ollama recorta el inicio a ciegas.
- **Por qué no**: era el comportamiento anterior a la auditoría.

## Consecuencias

### Positivas
- Respuestas de unos 1,3 a 1,8 minutos, frente a 2 a 9 minutos antes.

### Negativas
- Cambiar un `SKILL.md` o la descripción de una herramienta obliga a releer todo una vez (medido: unos 11
  minutos en frío). La memoria ya no causa esto.

### Riesgos
- Una línea que cambie en las instrucciones (como la hora) rompe el caché de nuevo. Mitigación:
  `tests/test_personalidad.py` comprueba que las instrucciones no cambian con el tono.
