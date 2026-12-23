# Guía de DAX para KPIs de flota

Fórmulas modelo para los indicadores típicos de flota de CARGA. Los nombres de tablas y columnas son
de ejemplo: cámbielos por los reales del reporte. Para verlos, use `medidas_powerbi` o `estructura_powerbi`.

## Reglas de oro

- **Dividir siempre con `DIVIDE(a, b)`**, nunca con `a / b`: si `b` es 0 o está en blanco, devuelve
  vacío en vez de error.
- **`VAR … RETURN`** para fórmulas largas: se leen mejor y cada parte se calcula una sola vez.
- **Medidas antes que columnas calculadas** para sumar, contar y promediar, porque respetan los filtros
  del reporte.
- **`CALCULATE(expresión, filtro…)`** cambia el contexto: es la base de comparar periodos, sedes o tipos.
- **Cada medida, con su formato:** `#,0` (enteros), `#,0.00` (decimales), `0.0%` (porcentajes) o
  `\$ #,0` (pesos).
- **Una tabla calendario marcada como tabla de fechas** (en el ejemplo, `Dim_Calendario`) para usar
  funciones de tiempo como `DATEADD` o `TOTALYTD`.

## Costos y consumo

```dax
Costo total = SUM ( Fact_Costos[Valor] )

Costo por km (CPK) =
VAR _costo = [Costo total]
VAR _km = SUM ( Fact_Kilometraje[Km recorridos] )
RETURN DIVIDE ( _costo, _km )

Galones = SUM ( Fact_Combustible[Galones] )

Rendimiento km/gal = DIVIDE ( SUM ( Fact_Kilometraje[Km recorridos] ), [Galones] )

Costo combustible por km = DIVIDE ( SUM ( Fact_Combustible[Valor] ), SUM ( Fact_Kilometraje[Km recorridos] ) )
```

## Mantenimiento y disponibilidad

```dax
Novedades = COUNTROWS ( Novedades )

Varadas = COUNTROWS ( Varadas )

Días varado = SUMX ( Varadas, DATEDIFF ( Varadas[Fecha inicio], COALESCE ( Varadas[Fecha fin], TODAY () ), DAY ) )

Disponibilidad % =
VAR _dias_flota = COUNTROWS ( Dim_Calendario ) * DISTINCTCOUNT ( MaestroEquipos[PLACA] )
RETURN DIVIDE ( _dias_flota - [Días varado], _dias_flota )

MTBF días (tiempo medio entre fallas) =
DIVIDE ( COUNTROWS ( Dim_Calendario ) * DISTINCTCOUNT ( MaestroEquipos[PLACA] ), [Varadas] )

% preventivo =
DIVIDE (
    CALCULATE ( COUNTROWS ( Ordenes ), Ordenes[Tipo] = "Preventivo" ),
    COUNTROWS ( Ordenes )
)
```

## Comparar periodos

```dax
Costo mes anterior = CALCULATE ( [Costo total], DATEADD ( Dim_Calendario[Fecha], -1, MONTH ) )

Variación vs mes anterior % = DIVIDE ( [Costo total] - [Costo mes anterior], [Costo mes anterior] )

Costo año a la fecha = TOTALYTD ( [Costo total], Dim_Calendario[Fecha] )

Costo mismo mes año anterior = CALCULATE ( [Costo total], SAMEPERIODLASTYEAR ( Dim_Calendario[Fecha] ) )
```

## Rankings y participación

```dax
Ranking placa por costo =
RANKX ( ALLSELECTED ( MaestroEquipos[PLACA] ), [Costo total], , DESC, DENSE )

% del total = DIVIDE ( [Costo total], CALCULATE ( [Costo total], ALLSELECTED ( MaestroEquipos[PLACA] ) ) )

Acumulado Pareto % =
VAR _actual = [Costo total]
VAR _acum =
    SUMX (
        FILTER ( ALLSELECTED ( MaestroEquipos[PLACA] ), [Costo total] >= _actual ),
        [Costo total]
    )
RETURN DIVIDE ( _acum, CALCULATE ( [Costo total], ALLSELECTED ( MaestroEquipos[PLACA] ) ) )
```

## Última actualización (tarjeta)

```dax
Última actualización = "Actualizado: " & FORMAT ( MAX ( Fact_Costos[Fecha carga] ), "dd/mm/yyyy hh:mm" )
```

## Consultas para preguntarle datos a un reporte abierto

```dax
EVALUATE ROW ( "CPK", [Costo por km (CPK)] )

EVALUATE TOPN ( 10, SUMMARIZECOLUMNS ( MaestroEquipos[PLACA], "Costo", [Costo total] ), [Costo], DESC )

EVALUATE
CALCULATETABLE (
    SUMMARIZECOLUMNS ( Dim_Calendario[Año-Mes], "Galones", [Galones], "Rendimiento", [Rendimiento km/gal] ),
    Dim_Calendario[Año] = 2026
)
```

## Errores comunes y cómo arreglarlos

| Error | Causa | Arreglo |
|---|---|---|
| *"The value for 'X' cannot be determined"* | Se escribió una columna como `[X]` en una medida, sin agregación | `SUM ( Tabla[X] )`, `MAX ( … )` o `SELECTEDVALUE ( Tabla[X] )` |
| *"A circular dependency was detected"* | La medida se usa a sí misma, o dos medidas se llaman entre sí | Revisar qué medida llama a cuál |
| *"Cannot find table/column"* | Nombre mal escrito; las tildes y los espacios cuentan | Copiar el nombre exacto con `medidas_powerbi` |
| La división da infinito o error | Se dividió por 0 | `DIVIDE ( a, b )` |
| El total no coincide con la suma de las filas | Es una medida no aditiva (promedio o porcentaje) | Es lo esperado; si se quiere sumar, usar `SUMX ( VALUES ( … ), [Medida] )` |
