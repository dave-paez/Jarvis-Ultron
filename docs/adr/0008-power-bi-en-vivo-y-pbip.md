# ADR-0008: Power BI en vivo (ADOMD) y edición solo en proyectos .pbip

**Fecha**: 2026-11-05 (registrado el 2026-11-06)
**Estado**: aceptada
**Decidieron**: señor Paez, con Claude

## Contexto

El usuario tiene 26 reportes de Power BI. Se quería consultar sus cifras, ver sus medidas, crear medidas
DAX y documentarlos. Un `.pbix` guarda el modelo comprimido y cerrado. Power BI Service (la nube) exige
permisos de inquilino.

## Decisión

- **En vivo**: cada reporte abierto en Power BI Desktop tiene un motor local (`msmdsrv`). Jarvis lo
  consulta con DAX y con las vistas del sistema usando `Microsoft.PowerBI.AdomdClient.dll`, la librería
  que trae Power BI Desktop. La consulta corre en Windows PowerShell, y el texto viaja en variables de
  entorno para que no se pueda inyectar nada. Si el reporte está cerrado, Jarvis lo abre y espera.
- **Sin abrir Power BI**: Jarvis lee páginas y visuales de `.pbix`, `.pbit` y `.pbip` (formatos clásico y
  PBIR), y el modelo de los `.pbip` (TMDL o `model.bim`).
- **Escritura**: solo en `.pbip`, previa prueba de la fórmula en vivo si el reporte está abierto. Se pide
  confirmación y se guarda un respaldo en `.jarvis-respaldos/`, fuera del modelo.

## Alternativas consideradas

### API REST de Power BI Service
- **Pros**: daría acceso a los reportes publicados.
- **Contras**: exige una aplicación de Azure AD y permisos del administrador.
- **Por qué no**: no está disponible en el PC de la empresa.

### `pythonnet` o `pyadomd` dentro de Python
- **Pros**: se evita lanzar PowerShell en cada consulta.
- **Contras**: `pythonnet` todavía no es compatible con Python 3.14 y habría que instalar más librerías.
- **Por qué no**: PowerShell ya está y la consulta tarda menos de 1 segundo.

### Editar un `.pbix` (TOM o AMO)
- **Pros**: no obligaría a convertir los reportes a `.pbip`.
- **Contras**: es complejo y arriesga el archivo del usuario.
- **Por qué no**: los `.pbip` son texto, se pueden revisar y tienen respaldo.

## Consecuencias

### Positivas
- Se probó de punta a punta: una medida escrita por Jarvis cargó en Power BI y se calculó en vivo.

### Negativas
- Para ver las medidas de un `.pbix` hay que abrirlo, y Power BI consume mucha RAM.

### Riesgos
- Si el usuario guarda desde Power BI, puede sobrescribir la medida. Mitigación: Jarvis avisa que se
  cierre sin guardar y se vuelva a abrir.
