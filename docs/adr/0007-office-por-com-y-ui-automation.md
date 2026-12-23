# ADR-0007: Outlook por COM y Teams por UI Automation, en vez de Microsoft Graph

**Fecha**: 2026-10 (registrado el 2026-11-06)
**Estado**: aceptada
**Decidieron**: señor Paez, con Claude

## Contexto

La agenda, los correos, el directorio de CARGA y los mensajes de Teams están en Microsoft 365. La vía
oficial para usarlos desde un programa, Microsoft Graph, exige registrar una aplicación y que el
administrador de la empresa dé su consentimiento.

## Decisión

- **Outlook clásico por COM** (`win32com`): agenda (con citas en hora UTC para evitar el desfase de 5
  horas), correos, directorio (con listas de respaldo) y envío de correos.
- **Teams por UI Automation**: el enlace directo `msteams:/l/chat/0/0?users=` abre el chat, y Jarvis
  pega el texto y pulsa Enviar. Antes de enviar verifica el título del chat y el texto pegado.

## Alternativas consideradas

### Microsoft Graph
- **Pros**: es la vía oficial, estable y sin depender de la pantalla.
- **Contras**: necesita una aplicación registrada y la aprobación del administrador.
- **Por qué no**: no está disponible sin pasar por sistemas.

### Automatizar el Teams y el Outlook web
- **Pros**: no depende de Outlook clásico.
- **Contras**: la sesión, el inicio de sesión y los cambios de la página web lo hacen frágil.
- **Por qué no**: COM y UI Automation usan las aplicaciones que ya están abiertas.

## Consecuencias

### Positivas
- Funciona con la sesión del usuario, sin permisos extra.

### Negativas
- Teams por UI Automation es frágil: depende del idioma y de la versión de la aplicación.
- Outlook clásico tiene que estar instalado; la primera vez se abre solo.

### Riesgos
- Que el texto se pegue en otra ventana. Mitigación: se verifica antes de pulsar Enviar.
