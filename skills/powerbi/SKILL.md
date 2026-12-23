---
name: powerbi
description: Trabaja con los reportes de Power BI del usuario. Úsala cuando pregunte por sus reportes o tableros, qué tiene un reporte, sus medidas o DAX, un dato o cifra de un reporte abierto, pida crear o corregir una medida, o documentar un reporte.
recordar-respuestas: no
palabras-clave: power bi, powerbi, pbix, pbip, tablero, reporte, dashboard, dax, medida, medidas, visual, visuales
titulo: 📈 Power BI
comandos: ¿Qué reportes de Power BI tengo? | ¿Qué medidas tiene el tablero de flota? | ¿Cuál es el top 10 de placas por costo en el tablero de flota? | Documenta el reporte de combustible
---

# Power BI

1. Para saber qué reportes hay o cuál está abierto: reportes_powerbi. Para ver uno por dentro: estructura_powerbi; sus fórmulas: medidas_powerbi.
2. Para responder una cifra ("¿cuánto…?", "¿cuál es el top…?"): mira los nombres exactos con medidas_powerbi y luego usa consultar_powerbi (si el reporte está cerrado, lo abre solo; no uses abrir_app). Copia las cifras tal cual. Si da error de DAX, corrige y reintenta (máx. 2 veces).
3. Patrones de consulta DAX:
   - Un valor: EVALUATE ROW("Total", [Medida])
   - Por categoría: EVALUATE SUMMARIZECOLUMNS(Tabla[Columna], "Valor", [Medida])
   - Top 10: EVALUATE TOPN(10, SUMMARIZECOLUMNS(Tabla[Columna], "Valor", [Medida]), [Valor], DESC) ORDER BY [Valor] DESC
   - Con filtro: EVALUATE CALCULATETABLE(SUMMARIZECOLUMNS(...), Tabla[Columna] = "valor")
4. Medidas nuevas o corregidas: solo en proyectos .pbip, con crear_medida_powerbi (el usuario confirma). Usa DIVIDE en vez de "/", VAR/RETURN para fórmulas largas, y nombres exactos.
5. Guía de DAX para KPIs de flota: skills/powerbi/references/dax-flota.md (léela solo si necesitas escribir una medida difícil).
