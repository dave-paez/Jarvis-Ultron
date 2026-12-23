# ADR-0010: El tono lo elige el código según el contexto, sin modos

**Fecha**: 2026-11-05 (registrado el 2026-11-06)
**Estado**: aceptada (reemplaza a la primera versión, que tenía modos manuales)
**Decidieron**: señor Paez

## Contexto

El usuario quería un Jarvis sarcástico, pero no en momentos serios, y sin tener que cambiar de modo a
mano.

## Decisión

`nucleo/personalidad.py` elige en cada mensaje entre tono serio, normal y sarcástico. Las señales, por
orden de prioridad:

1. Una reunión en curso en Outlook (sin abrir Outlook si está cerrado).
2. Palabras de afán o texto en mayúsculas.
3. Una charla relajada.
4. Estar fuera del horario laboral.

El tono va como una nota en el mensaje del usuario (ADR-0006). El código borra la nota si el modelo la
repite, y las coletillas irónicas si el tono es serio.

## Alternativas consideradas

### Modos manuales ("modo serio" o "modo sarcástico")
- **Pros**: es predecible.
- **Contras**: obliga al usuario a acordarse de cambiarlo.
- **Por qué no**: el usuario lo descartó explícitamente.

### Detectar la emoción en la voz
- **Pros**: se acerca más a lo que siente el usuario.
- **Contras**: la voz está en pausa, acierta 6 o 7 de cada 10 veces en español y consume CPU.
- **Por qué no**: es poco fiable para el costo que tiene.

### Frases de ejemplo en las instrucciones
- **Pros**: suele ser la mejor manera de "enseñar" un estilo.
- **Contras**: el modelo de 8B las copiaba tal cual o las metía donde no venían (comprobado).
- **Por qué no**: se reemplazaron por técnicas descritas.

## Consecuencias

### Positivas
- Nunca hace chistes en reuniones ni cuando hay afán. Mensajes y correos siempre salen formales.

### Negativas
- El humor del modelo de 8B a veces resulta forzado o regañón.
