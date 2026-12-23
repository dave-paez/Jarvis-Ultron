# ADR-0009: Todos los datos privados en `datos/`, con guardado atómico

**Fecha**: 2026-11-05 (registrado el 2026-11-06)
**Estado**: aceptada
**Decidieron**: señor Paez, con Claude (auditoría de arquitectura)

## Contexto

Los datos privados estaban repartidos en 8 lugares: la raíz, archivos ocultos dentro de las skills y dos
perfiles de Edge de 1 GB con cookies. Había tres listas distintas de "qué proteger" (`.gitignore`,
`git.py` y `sistema.py`) que se desincronizaban. Además, un JSON dañado se leía como vacío y el siguiente
guardado lo borraba.

## Decisión

- **Una sola carpeta**: todo lo privado o que cambia vive en `datos/`. Ahí están la memoria, la
  conversación, el directorio, los recordatorios, el registro de errores y los perfiles de Edge. El
  código usa una única constante, `skills.DATOS`.
- **Guardado seguro**: `guardar_json` escribe primero un archivo temporal y luego lo reemplaza, así nunca
  queda a medias. `leer_json` aparta los archivos dañados (`.danado-FECHA`) y lo anota en `jarvis.log`.
- **Fuera de Git**: `.gitignore` deja por fuera `datos/`.

## Alternativas consideradas

### Que cada skill guarde junto a su código
- **Pros**: cada skill queda autocontenida.
- **Contras**: no hay forma de proteger, respaldar ni excluir de Git todo de una vez.
- **Por qué no**: era la situación anterior.

### `%LOCALAPPDATA%\Jarvis`
- **Pros**: queda fuera de Descargas y de OneDrive.
- **Contras**: el usuario no lo ve, y respaldarlo es más difícil.
- **Por qué no**: queda como mejora opcional si Descargas llega a sincronizarse.

## Consecuencias

### Positivas
- Respaldar es copiar `datos/`. Compartir el código es todo menos `datos/`.

### Negativas
- Los perfiles de Edge pesan cerca de 1 GB dentro del proyecto.
