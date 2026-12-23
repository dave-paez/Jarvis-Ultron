# J.A.R.V.I.S.

Asistente personal local para el equipo de flota de CARGA. Funciona con un modelo de IA que corre
en este PC (Ollama + qwen3:8b), así que la información no sale a internet.

## Cómo abrirlo

| Para… | Use |
|---|---|
| El HUD de pantalla completa (lo normal) | El acceso directo **Jarvis** del Escritorio, o `pythonw jarvis_hud.py` |
| Una ventana sencilla | `python app.py` |
| La terminal (y la voz, en pausa) | `python main.py` |
| Recrear el acceso directo | `python herramientas/crear_acceso_directo.py` |

## Qué hay en cada carpeta

```
Jarvis/
├── jarvis_hud.py, app.py, main.py   formas de abrir Jarvis (HUD, ventana, terminal)
├── requirements.txt                 librerías:  python -m pip install -r requirements.txt
├── nucleo/                          el cerebro
│   ├── brain.py                     conversa con el modelo y usa las herramientas (con sus barreras de seguridad)
│   ├── personalidad.py              elige el tono de cada respuesta (serio, normal o sarcástico)
│   ├── saludos.py                   saludos, despertar a Jarvis y corrección de "buenos días / tardes / noches"
│   └── ventana.py                   modo mini del HUD: chat pequeño encima de todo al cambiar de ventana
├── skills/                          lo que Jarvis sabe hacer: una carpeta por skill
│   ├── agenda, aprender, clima, excel, git, memoria, mensajes, musica, noticias,
│   │   office, pantalla, powerbi, recordatorios, resumen, sistema, web
│   ├── segundo_plano.py             trabajar en Teams/Outlook sin sacar al usuario del HUD
│   ├── _voz/                        voz por micrófono (en pausa)
│   └── _plantilla/                  cómo crear una skill nueva
├── web/                             la pantalla del HUD (index.html)
├── recursos/                        ícono y muestras de voz
├── docs/                            instructivos e informes (auditoría)
├── herramientas/                    utilidades para instalar (acceso directo)
├── tests/                           pruebas automáticas:  python -m unittest discover tests
└── datos/                           🔒 PRIVADO, nunca se sube a Git ni se comparte
    ├── memoria.json                 lo que Jarvis recuerda de usted
    ├── conversacion.json            últimas conversaciones
    ├── directorio.json              directorio de CARGA (de Outlook)
    ├── conversaciones.json          con quién ya se saludó hoy por Teams
    ├── recordatorios.json           recordatorios pendientes
    ├── jarvis.log                   registro de errores
    ├── perfil-hud/                  perfil de Edge de la pantalla del HUD
    └── perfil-musica/               perfil de Edge de la música (YouTube)
```

**Regla:** el código va en `nucleo/` y `skills/`; todo lo que es suyo o cambia solo va en `datos/`.
Para respaldar a Jarvis, basta con copiar la carpeta `datos/`. Para compartir el código, todo menos `datos/`.

## Cada skill por dentro

```
skills/<nombre>/
├── SKILL.md        cuándo usarla e instrucciones para Jarvis (se leen en cada pregunta: deben ser cortas)
├── scripts/*.py    las herramientas, marcadas con @skill
└── references/     documentación detallada (Jarvis la lee solo si la necesita)
```
