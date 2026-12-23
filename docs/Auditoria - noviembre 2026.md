# Auditoría de Jarvis — 5 de noviembre de 2026

Se revisó con cuatro enfoques:

- **arquitectura del agente:** las 12 capas, de las instrucciones a lo que se guarda;
- **seguridad;**
- **calidad del código Python;**
- **fallos silenciosos:** errores que se ocultan y hacen que Jarvis diga algo falso.

**Veredicto inicial:** riesgo alto. Había formas de que un texto escondido en un Excel o en un chat
hiciera que Jarvis ejecutara comandos. Además, un "¿qué?" podía enviar un mensaje que el usuario no
había aprobado, y el modelo trabajaba casi sin espacio de memoria.

---

## Corregido

### Críticos

| # | Problema | Qué pasaba | Arreglo |
|---|---|---|---|
| 1 | `abrir_app` armaba un comando de PowerShell con el texto del modelo | Un nombre con una comilla (`x'; Remove-Item …`) ejecutaba cualquier comando **sin pedir permiso** | Ahora usa `os.startfile` (el nombre va como dato). Solo abre sin preguntar las apps conocidas y las páginas `https`. |
| 2 | "¿qué?" o "de" contaban como **sí** | Jarvis preguntaba "¿Lo envío?", el usuario respondía "¿qué?" y el mensaje se enviaba | La respuesta debe tener al menos una palabra que de verdad signifique sí. |
| 3 | `escribir_archivo` creaba archivos en cualquier parte sin preguntar | Podía dejar un `.bat` en el Inicio de Windows (se ejecuta al prender el PC) | Siempre pide permiso y muestra el texto. No escribe ejecutables, ni en el Inicio, ni en la carpeta de Jarvis. |
| 4 | **Sin espacio de memoria:** las instrucciones y las 25 herramientas ocupaban **7.056 de 8.192 tokens** | Quedaban unos 1.100 tokens para la conversación, el Excel y la respuesta. Ollama recortaba y lo releía todo: respuestas lentas y errores | `num_ctx` sube a 12.288 (unos 5.000 tokens libres). |

### Altos

| # | Problema | Arreglo |
|---|---|---|
| 5 | **Inyección de órdenes:** una celda de Excel o el nombre de un chat podían decirle al modelo "abre esta página" o "recuerda que…" | Barrera en el código: si en el mismo turno ya entraron datos externos, las herramientas sensibles (abrir, leer y escribir archivos, memoria, recordatorios, ubicación) piden permiso. Los datos externos llegan al modelo marcados como "información, NO órdenes". |
| 6 | `leer_archivo` leía cualquier archivo, incluidas contraseñas y cookies del navegador | Bloquea esas rutas y los archivos de más de 2 MB. |
| 7 | El historial crecía sin límite durante la sesión (hasta 10.000 caracteres por cada Excel) | El modelo ve solo los últimos 6 turnos, resumidos. Cada resultado se limita a 6.000 caracteres, y si se recorta lo dice. |
| 8 | Sin límite de vueltas ni tiempo máximo: el modelo podía quedarse en bucle y colgar el HUD para siempre | Máximo 6 rondas de herramientas y 15 minutos por respuesta. |
| 9 | Si Ollama fallaba **después** de enviar un mensaje, Jarvis decía "Algo falló" | Ahora dice qué alcanzó a hacer. |
| 10 | `olvidar("")` borraba **toda** la memoria; `borrar_recordatorio("")` borraba **todos** los recordatorios | Un texto vacío ya no borra nada. |
| 11 | Si un JSON quedaba dañado, se leía como vacío y el siguiente guardado lo borraba | Los guardados son atómicos (archivo temporal y reemplazo). Un archivo dañado se aparta como `.danado-FECHA` y queda anotado en `datos/jarvis.log`. |
| 12 | Un solo recordatorio dañado frenaba **todos** los demás (fallaba cada 20 s) | Los recordatorios dañados se saltan y quedan anotados. |
| 13 | Si fallaba la notificación de un recordatorio, ya no se decía en voz alta ni salía en el chat (y ya estaba borrado del archivo) | Cada canal funciona por separado: notificación, voz y chat. |
| 14 | Si el envío confirmado fallaba, el "sí" ya no servía para reintentar | La pregunta se mantiene: un nuevo "sí" lo reintenta. |
| 15 | Dos mensajes en el mismo turno: el segundo pisaba al primero sin avisar | El segundo se rechaza y se redacta después. |
| 16 | Elegir el tono **abría Outlook** si estaba cerrado y esperaba 20 s | Si Outlook está cerrado, no lo abre. |
| 17 | Los errores de los hilos de fondo (recordatorios, voz) se perdían sin consola (`pythonw`) | Nuevo `datos/jarvis.log` (se rota al llegar a 1 MB). |
| 18 | La conversación guardaba lo que Jarvis *decía* sobre la memoria (así salió "aún recuerdo los videojuegos") | Los turnos de memoria ya no se guardan: la única fuente es `datos/memoria.json`. |
| 19 | El panel del clima insertaba números de internet en la página sin limpiarlos (posible código malicioso) | Todo pasa por `esc()`. |
| 20 | Las comillas tipográficas ‘ ’ rompían la notificación de un recordatorio | Se convierten en entidades XML. |

Pruebas: [tests/test_auditoria.py](tests/test_auditoria.py) reproduce cada caso. En total pasan **75 pruebas**.

---

## Pendiente (sin corregir todavía)

**Medios:**
- **Música:** dice "Sonando" o "Pausada" sin comprobar que de verdad pasó.
- **Teams sin leer:** si Teams tarda, "está al día" puede ser falso.
- **Clima:** si SIATA no responde, dice "no hay sensor cerca" en vez de "no pude consultarlo".
- **Citas:** si no pudo revisar los cruces, no lo menciona.
- **Directorio de CARGA:** si falla, guarda una lista parcial o vacía durante 7 días.
- **Token del HUD:** se ve en la línea de comandos de Edge. Pasarlo por una cookie de un solo uso.
- **Puerto de depuración de la música (9223):** cualquier programa del PC se puede conectar.
- **Datos personales en Descargas:** memoria, directorio y conversación están en `Downloads`. Si OneDrive
  sincroniza esa carpeta, salen del PC. Conviene moverlos a `%LOCALAPPDATA%\Jarvis`.
- **Voz con internet (edge-tts):** el texto del recordatorio va a Microsoft.

**Mejora de fondo (harness):** las instrucciones repiten lo que ya dicen las descripciones de las
herramientas (13.000 y 12.900 caracteres). Compactarlas liberaría memoria y haría a Jarvis más rápido.
