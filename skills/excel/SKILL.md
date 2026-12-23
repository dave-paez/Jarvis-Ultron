---
name: excel
description: Busca y analiza archivos de Excel o CSV del usuario (por ejemplo consumos de flota, costos, kilómetros). Úsala cuando pida buscar un archivo, ver qué tiene un Excel, filtrar filas, sacar totales, promedios o conteos por grupo, o exportar un resultado a Excel.
recordar-respuestas: no
palabras-clave: excel, xlsx, csv, hoja de cálculo, columna, columnas
titulo: 📊 Excel
comandos: Busca el Excel de consumo de combustible | ¿Qué tiene el archivo de llantas? | ¿Cuánto consumió cada placa en octubre? | ¿Cuáles vehículos pasaron de 5.000 km?
---

# Análisis de Excel

1. Si el usuario da la ruta completa (C:\...\archivo.xlsx), usa ESA ruta tal cual, sin buscar_archivos. Si no sabes
   dónde está el archivo, búscalo con buscar_archivos y abre solo uno cuyo nombre coincida con el que pidió.
2. Antes de filtrar o agrupar, usa ver_excel para conocer los nombres EXACTOS de las columnas.
3. Para preguntas de "cuánto / quién más / quién menos" usa agrupar_excel; para "cuáles cumplen X" usa filtrar_excel.
4. Copia las cifras EXACTAMENTE como las da la herramienta (formato colombiano: 3.815.700).
5. Usa guardar_en SOLO si el usuario pidió guardar o exportar. Nunca crees archivos que no pidió.
6. Consulta sin pedir permiso: leer un Excel no cambia nada.
7. Operaciones y condiciones disponibles: skills/excel/references/operaciones.md.
