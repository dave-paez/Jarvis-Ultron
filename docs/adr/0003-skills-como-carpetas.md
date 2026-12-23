# ADR-0003: Las capacidades como "skills", una carpeta por skill

**Fecha**: 2026-10 (registrado el 2026-11-06)
**Estado**: aceptada
**Decidieron**: señor Paez, con Claude

## Contexto

Jarvis fue sumando capacidades: agenda, Excel, mensajes, música, Power BI… Hacía falta una forma de
agregar una sin tocar el núcleo, y de que el modelo supiera cuándo usarla.

## Decisión

Cada skill vive en `skills/<nombre>/` con esta estructura:

- `SKILL.md`: un encabezado (`description`, `palabras-clave`, `recordar-respuestas`) y las instrucciones.
- `scripts/*.py`: las herramientas, marcadas con `@skill(...)`.
- `references/`: documentación que se lee solo si hace falta.

`skills/__init__.py` carga todas al arrancar. Las carpetas que empiezan por `_` (`_voz`, `_plantilla`) no
se cargan.

## Alternativas consideradas

### Todas las herramientas en un solo archivo
- **Pros**: es más simple al principio.
- **Contras**: el archivo crece sin orden y no hay dónde poner instrucciones ni documentación.
- **Por qué no**: no escala más allá de cinco herramientas.

### Servidores MCP, uno por integración
- **Pros**: es un estándar y otros agentes podrían usarlos.
- **Contras**: un proceso por integración y más complejidad para un solo usuario.
- **Por qué no**: más trabajo sin ganancia mientras Jarvis tenga un solo cliente.

## Consecuencias

### Positivas
- Una skill nueva se agrega copiando `_plantilla`.
- Las `palabras-clave` le dan una pista al modelo, y `recordar-respuestas: no` evita repetir datos viejos.

### Negativas
- **Todos los `SKILL.md` y los esquemas de las 39 herramientas van en cada pregunta**: son unos 10.000
  tokens de 16.384. Cada skill nueva hace a Jarvis algo más lento.

### Riesgos
- El espacio del modelo se llena. Mitigación pendiente: compactar las descripciones o cargar solo las
  skills relevantes.
