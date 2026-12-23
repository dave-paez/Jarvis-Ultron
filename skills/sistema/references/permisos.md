# Qué pide permiso y qué no

| Herramienta | ¿Pide permiso? | Por qué |
|---|---|---|
| abrir_app | No | Abrir algo no cambia datos |
| leer_archivo | No | Solo lee |
| escribir_archivo (archivo nuevo) | No | No pisa nada existente |
| escribir_archivo (archivo existente) | **Sí** | Sobrescribiría el contenido |
| ejecutar_comando | **Sí, siempre** | Un comando puede hacer cualquier cosa |
| excel: guardar_en (archivo existente) | **Sí** | Sobrescribiría el Excel |

## Dónde aparece la pregunta

- Terminal (`python main.py`): pregunta `¿Permitir? (s/n)`.
- App simple (`app.py`): ventana Sí / No.
- HUD (`jarvis_hud.py`): recuadro naranja "Jarvis solicita permiso".

Si el usuario no responde en 5 minutos en el HUD, se toma como "No".

## Para agregar una herramienta que pida permiso

```python
from skills.sistema.scripts.sistema import confirmar

if not confirmar("descripción clara de lo que se va a hacer"):
    return "El usuario rechazó la acción."
```
