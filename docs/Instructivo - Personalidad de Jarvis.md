# Instructivo: personalidad de Jarvis

Jarvis **elige solo su tono** en cada respuesta, según el momento: serio, normal o sarcástico.
No hay modos ni comandos que aprender. Usted le habla como siempre y él se adapta.

---

## 1. Los tres tonos

| Tono | Cómo habla | Ejemplo |
|---|---|---|
| **Serio** | Formal, directo y breve. Sin bromas. | *"Tiene dos reuniones esta tarde, señor: a las 2:00 y a las 4:00."* |
| **Normal** | Cordial, con alguna ironía muy de vez en cuando. | *"Dos reuniones esta tarde, señor. Una agenda razonable, para variar."* |
| **Sarcástico** | Ironía elegante y británica, al estilo del Jarvis de las películas. Siempre respetuoso y siempre le resuelve lo que pidió. | *"Dos reuniones, señor, y ninguna se cruza. Atesore este momento."* |

En los tres tonos Jarvis le dice "señor", lo trata de usted y le da la información completa.
El tono solo cambia el comentario que la acompaña. La ironía es sobre la situación, nunca sobre usted.

---

## 2. Cómo decide el tono

En cada mensaje, Jarvis revisa estas señales, en este orden. **La primera que se cumple es la que manda:**

| # | Si… | Tono | Por qué |
|---|---|---|---|
| 1 | Está en una **reunión en curso** según su calendario de Outlook | Serio | Puede estar compartiendo pantalla. |
| 2 | Escribe con **afán**: *urgente, rápido, ya mismo, ayúdame, no funciona, error, me urge*, signos **!!**, o en **MAYÚSCULAS** | Serio | Cuando hay afán, lo único que sirve es la respuesta. |
| 3 | La charla está **relajada**: *jaja, xd, ¿cómo estás?, ¿qué más?, cuéntame, chiste, parce, pon música* o emojis 😂😎 | Sarcástico | Hay espacio para el humor. |
| 4 | Es **fuera del horario laboral** (antes de las 7:00, después de las 18:00 o fin de semana) | Sarcástico | Ya no está en modo oficina. |
| 5 | Cualquier otro caso (horario de trabajo, pregunta normal) | Normal | El punto medio. |

**Ejemplos:**

| Usted escribe | Cuándo | Tono |
|---|---|---|
| *"¿Qué tengo en la agenda?"* | Miércoles, 10:00 | Normal |
| *"URGENTE, ¿qué tengo en la agenda?"* | Miércoles, 10:00 | Serio |
| *"jajaja qué más, Jarvis"* | Miércoles, 10:00 | Sarcástico |
| *"jajaja qué más, Jarvis"* | Durante una reunión | Serio |
| *"¿Qué tengo mañana?"* | Miércoles, 21:00 | Sarcástico |
| *"Urgente, ¿qué tengo mañana?"* | Miércoles, 21:00 | Serio (el afán gana al horario) |

**Si quiere que Jarvis se ponga serio**, escriba con palabras de afán o en un tono de trabajo.
Si quiere que se suelte, háblele relajado.

---

## 3. Lo que nunca cambia, sea cual sea el tono

- **Los mensajes y correos a sus compañeros** siempre salen formales, con la plantilla de siempre
  (saludo, gracias y despedida en nombre del señor Paez).
- **Los recordatorios** y el **resumen del día** tienen su propio texto fijo.
- Jarvis **no bromea con cosas serias** (salud, accidentes, problemas graves).
- **No inventa datos para hacer el chiste.** La ironía sale solo de lo que usted dijo o de información real.
- En tono serio, si al modelo se le escapa una pregunta irónica al final (*"¿Ha pensado en…?"*),
  el código la borra antes de mostrarle la respuesta.

---

## 4. Si algo no le gusta

- **El humor salió forzado o pasado de tono:** es normal de vez en cuando con un modelo pequeño (8B).
  Mande la captura y se ajustan las instrucciones.
- **Le respondió en un tono que no correspondía:** probablemente una palabra activó una señal (por ejemplo,
  *"error"* lo pone serio). Si es una palabra que usted usa seguido, se puede agregar o quitar de las listas.
- **Cambiar de tono no hace más lento a Jarvis:** las instrucciones son siempre las mismas; el tono va
  como una nota corta en cada mensaje.

---

## 5. Para quien mantenga el código

- Todo está en `nucleo/personalidad.py`:
  - la descripción de cada tono (`TONOS`);
  - las palabras de afán y de charla relajada (`AFAN`, `RELAJADO`);
  - el horario laboral (en `tono_para`);
  - las coletillas irónicas que se borran en tono serio (`COLETILLA_IRONICA`).
- Las pruebas están en `tests/test_personalidad.py`: `python -m unittest tests.test_personalidad -v`
