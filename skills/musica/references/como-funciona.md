# Cómo funciona la skill de música

- **Sin descargas:** busca en YouTube (la página de resultados, sin API ni cuenta) y reproduce en
  streaming. No guarda archivos ni ocupa espacio en disco.
- **Ventana oculta:** abre la página normal de YouTube en una ventana de Edge fuera de la pantalla,
  con un perfil aparte (`datos/perfil-musica/`). Se usa la página normal y no un
  reproductor incrustado porque YouTube bloquea los videos oficiales (VEVO, disqueras) fuera de su sitio.
- **No se congela:** Edge pausa las ventanas que no se ven; se abre con
  `--disable-backgrounding-occluded-windows`, `--disable-renderer-backgrounding`,
  `--disable-background-media-suspend` y sin `CalculateNativeWinOcclusion` para que siga sonando.
- **Control:** Jarvis le habla a esa ventana por el puerto de depuración 9223 (solo desde este PC,
  con la librería websocket-client) y usa el reproductor de la página (`#movie_player`): pausar,
  siguiente, volumen, y lee el título real, si está en pausa y si hay anuncio. El volumen es el del
  reproductor, no el del PC. El perfil `datos/perfil-musica/` no tiene cuentas iniciadas.
- **En el HUD:** el panel "Música" muestra el ecualizador, la canción y los botones ⏮ ⏸ ⏭ ⏹
  (`POST /api/musica`). Al cerrar Jarvis se cierra la música.
- **Suena sola:** `--autoplay-policy=no-user-gesture-required`.
- **Mix:** la URL lleva `list=RD<id>`, el mix automático de YouTube; luego siguen canciones parecidas.
- **Anuncios:** YouTube gratuito pone anuncios. Un hilo vigila mientras hay música: silencia el
  anuncio y, cuando aparece "Omitir", lo pulsa con un clic real del mouse (`Input.dispatchMouseEvent`;
  YouTube ignora los clics hechos con código en la página). Los anuncios sin "Omitir" siguen
  corriendo, pero mudos. El panel dice "ANUNCIO" mientras tanto. Quitarlos del todo exige
  YouTube Premium (iniciando sesión en el perfil `datos/perfil-musica/`) o un bloqueador de anuncios.
