---
name: nombre-de-tu-skill
description: Qué hace la skill y CUÁNDO debe usarla Jarvis. Escribe las frases que diría el usuario, por ejemplo "cuando pregunte por X, pida Y o mencione Z". Jarvis decide con este texto.
recordar-respuestas: si
palabras-clave: palabra1, palabra2, frase corta
titulo: 🔧 Nombre para el instructivo (con un emoji)
comandos: Frase de ejemplo 1 | Frase de ejemplo 2 | Frase de ejemplo 3
---

# Título de la skill

Instrucciones para Jarvis, en pasos cortos (se leen en cada conversación, así que sé breve):

1. Qué herramienta usar primero y para qué.
2. Reglas importantes: qué NO hacer, cuándo pedir permiso.
3. Cómo responder (formato, cifras exactas, etc.).
4. Si hace falta más detalle: skills/nombre/references/archivo.md (Jarvis lo lee con leer_archivo).

<!--
CÓMO CREAR UNA SKILL NUEVA
1. Copia esta carpeta _plantilla y renómbrala (solo letras minúsculas y _, ej: correo, clima_bogota).
   Las carpetas que empiezan por "_" no se cargan.
2. Edita este SKILL.md: name, description y los pasos.
   recordar-respuestas: pon "no" si la skill consulta datos que cambian (agenda, archivos, precios):
   así esas respuestas no quedan en el historial y Jarvis no las repite desactualizadas.
   palabras-clave: si el mensaje del usuario contiene alguna (sin importar tildes ni mayúsculas),
   Jarvis recibe una pista para usar esta skill. Ayuda mucho al modelo local.
3. Escribe las herramientas en scripts/*.py con el decorador @skill (mira scripts/ejemplo.py).
4. Opcional: documentación en references/*.md y plantillas en assets/.
5. Cierra y vuelve a abrir Jarvis: la carga sola.
-->
