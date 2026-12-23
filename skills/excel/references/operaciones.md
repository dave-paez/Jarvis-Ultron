# Operaciones de la skill excel

## Dónde busca archivos

Escritorio, Documentos, Descargas y OneDrive (con subcarpetas). Basta con el nombre del archivo: si no es una ruta completa, se busca ahí.

## filtrar_excel: condiciones

| condicion | Ejemplo | Nota |
|---|---|---|
| igual | Placa igual ABC123 | Sin distinguir mayúsculas |
| distinto | Conductor distinto Pedro | |
| mayor | Km recorridos mayor 400 | Solo números |
| menor | Galones menor 5 | Solo números |
| contiene | Conductor contiene "an" | Parte del texto |

## agrupar_excel: operaciones

| operacion | Calcula |
|---|---|
| suma | Total por grupo (ej. costo de combustible por placa) |
| promedio | Promedio por grupo |
| conteo | Cuántas filas hay por grupo (ej. viajes por conductor) |
| maximo / minimo | Valor más alto / más bajo por grupo |

El resultado sale ordenado de mayor a menor, con el total general arriba.

## Formato de números

Se muestran en formato colombiano (3.815.700 y 1.234,56) para que el modelo no se equivoque al copiarlos. El Excel exportado conserva los números reales.

## Límites

- Al modelo se le muestran máximo 20 filas por resultado.
- Los nombres de columna no distinguen mayúsculas ni espacios al inicio o final.
