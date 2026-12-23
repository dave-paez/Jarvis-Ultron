---
name: git
description: Maneja proyectos con Git y GitHub. Úsala cuando pida subir una carpeta o proyecto a un repositorio de GitHub, ver qué cambió en un proyecto o guardar cambios (commit).
recordar-respuestas: no
palabras-clave: git, github, commit, repositorio, repo, sube el proyecto, sube la carpeta, subir a github, push
titulo: 🐙 Git y GitHub
comandos: Sube la carpeta C:\Proyectos\Tablero a https://github.com/usuario/tablero | ¿Cómo está el proyecto de la carpeta C:\Proyectos\Tablero? | Guarda los cambios del proyecto
---

# Git y GitHub

1. "Sube esta carpeta a este repositorio" → subir_a_github(carpeta=ruta, repositorio=dirección). Hace todo en un paso (iniciar Git, guardar cambios, conectar y subir) y le muestra el plan al usuario antes. No llames iniciar_git ni guardar_cambios_git antes.
2. Si no dio la dirección y la carpeta no está conectada, pídesela (ej. https://github.com/usuario/proyecto).
3. Para ver cómo está un proyecto: estado_git. Para guardar sin subir: guardar_cambios_git.
4. Nunca digas que se subió si no lo confirmó la herramienta. Si bloquea archivos privados o contraseñas, explícaselo; no intentes saltarlo.
