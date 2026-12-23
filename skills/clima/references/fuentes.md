# Fuentes de la skill clima

## SIATA (sensores reales)

Sistema de Alerta Temprana de Medellín y el Valle de Aburrá. Datos públicos que usa su app móvil.

| Archivo | Contenido | Actualización |
|---|---|---|
| `https://siata.gov.co/data/siata_app/Pluviometrica.json` | 228 pluviómetros: nombre, barrio, comuna, ciudad, latitud, longitud, `valor` | Cada pocos minutos (se ve en la cabecera `Last-Modified`) |

- `valor` es la lectura más reciente de lluvia del pluviómetro, en milímetros. `-999` = sensor sin dato (se ignora).
- Cobertura: Medellín, Bello, Itagüí, Envigado, Sabaneta, La Estrella, Caldas, Copacabana, Girardota y Barbosa.
- La skill usa el pluviómetro con dato más cercano a la ubicación y cuenta cuántos sensores marcan lluvia en 5 km a la redonda.

## Open-Meteo (modelo meteorológico)

API gratuita y sin clave: `https://api.open-meteo.com/v1/forecast`.

- Condiciones actuales: temperatura, sensación térmica, humedad, viento, estado del cielo. Se actualizan cada 15 minutos.
- Pronóstico por horas y por días (máxima, mínima, probabilidad de lluvia).
- Para lugares fuera del Valle de Aburrá, la ubicación se busca con `https://geocoding-api.open-meteo.com/v1/search`.

## Ubicación

1. Si el usuario nombra un lugar, se busca primero entre barrios, comunas y municipios de los sensores SIATA, y si no aparece, en el buscador de Open-Meteo.
2. Si no nombra ninguno, se usa la ubicación guardada con `fijar_ubicacion` (archivo `ubicacion.json` en la carpeta de Jarvis).
3. Si no hay nada guardado, se usa el centro de Medellín.

## Códigos del cielo (WMO)

0 despejado · 1-3 parcialmente nublado a cubierto · 45/48 niebla · 51-57 llovizna · 61-67 lluvia · 80-82 chubascos · 95-99 tormenta.
