# ADR-0013: Modo mini del HUD controlado por DevTools

**Fecha**: 2026-11-06
**Estado**: aceptada
**Decidieron**: señor Paez

## Contexto

Para usar "leer la pantalla", el usuario quería ir a la ventana del problema y seguir hablando con Jarvis
sin perderla de vista. El HUD abre en la pantalla completa de Edge, y esa pantalla no se deja achicar desde
afuera. Probamos `SetWindowPos`, `SC_RESTORE` y F11 enviado a la ventana: no funcionan cuando la ventana no
tiene el foco, y sin foco es justo cuando hace falta achicarla.

## Decisión

Edge abre el HUD con `--remote-debugging-port=0`, y `nucleo/ventana.py` usa `Browser.setWindowBounds` de
DevTools. Al perder el foco, la página pide `/api/ventana`: Edge sale de la pantalla completa, pone la
ventana de 430×640 abajo a la derecha, y Windows la deja encima de todo (`HWND_TOPMOST`). El botón ⤢
devuelve la pantalla completa y ◱ la achica a mano. El diseño compacto es CSS (`max-width: 700px`).

## Alternativas consideradas

### Ventana maximizada en vez de pantalla completa
- **Pros**: Windows la achica sin problema.
- **Contras**: queda la barra de título de Edge y se pierde el aspecto de HUD.
- **Por qué no**: el usuario quiere la pantalla completa.

### Ventana sin bordes hecha a mano (quitar `WS_CAPTION`)
- **Por qué no**: Edge dibuja su propia barra de título dentro de la ventana, así que igual se ve.

### Una segunda ventana solo para el chat mini
- **Por qué no**: habría dos copias del chat que sincronizar.

## Consecuencias

### Positivas
- El cambio tarda menos de 0,2 s y no le roba el foco a la ventana del usuario.
- Se usa el mismo mecanismo de la música (ADR-0011): no hay librerías nuevas.

### Negativas
- El HUD expone DevTools en un puerto local mientras está abierto.

### Riesgos
- Un programa del mismo PC podría manejar la ventana del HUD por ese puerto. Mitigación: Edge elige el puerto
  al azar, solo escucha en 127.0.0.1 y rechaza las conexiones que vienen de páginas web. Un programa local
  que corre como el usuario ya podría leer el perfil igualmente.
