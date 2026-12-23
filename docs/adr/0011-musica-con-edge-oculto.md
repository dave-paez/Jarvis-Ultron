# ADR-0011: Música por YouTube en un Edge oculto, controlado por CDP

**Fecha**: 2026-10 (registrado el 2026-11-06)
**Estado**: aceptada
**Decidieron**: señor Paez, con Claude

## Contexto

Se quería que la música sonara desde Jarvis, sin descargar archivos y con las canciones oficiales. El
reproductor embebido de YouTube bloquea los videos oficiales.

## Decisión

Jarvis abre la página normal de YouTube en un Edge **oculto**: fuera de la pantalla, sin suspensión en
segundo plano y con su propio perfil en `datos/perfil-musica/`. Lo controla con el Protocolo de
DevTools (CDP) por el puerto local 9223:

- **Elegir la canción**: busca en los resultados el título más parecido a lo que se pidió.
- **Controlar la reproducción**: usa la API del reproductor (`#movie_player`).
- **Anuncios**: los silencia y pulsa "Omitir" con clics del protocolo.

## Alternativas consideradas

### Reproductor embebido
- **Pros**: es simple.
- **Contras**: no reproduce los videos oficiales (error "auth").
- **Por qué no**: el usuario quería las canciones oficiales.

### Descargar el audio (yt-dlp)
- **Pros**: suena sin anuncios.
- **Contras**: ocupa espacio, va contra las condiciones de YouTube y el usuario pidió no descargar.
- **Por qué no**: lo descartó el usuario.

## Consecuencias

### Positivas
- Suenan las canciones oficiales, sin descargas.

### Negativas
- Los anuncios que no se pueden omitir suenan en silencio hasta que terminan. Está pendiente que el
  usuario elija entre YouTube Premium y un bloqueador.

### Riesgos
- El puerto 9223 no tiene contraseña. Cualquier programa del PC podría conectarse a él, aunque no desde
  la red.
