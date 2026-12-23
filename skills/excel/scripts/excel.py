from pathlib import Path
class _PandasAlUsarlo:
    """pandas tarda ~0,9 s en cargarse: se importa la primera vez que se lee un Excel, no al abrir Jarvis."""
    def __getattr__(self, nombre):
        import pandas
        return getattr(pandas, nombre)

pd = _PandasAlUsarlo()
from skills import skill
from skills.sistema.scripts.sistema import confirmar

CARPETAS = [Path.home() / d for d in ("Desktop", "Documents", "Downloads", "OneDrive")]
MAX_FILAS = 20  # filas que se le muestran al modelo (para no saturarlo)

HOJA = {"type": "string", "description": "Nombre de la hoja (opcional; por defecto la primera)"}
GUARDAR = {"type": "string",
           "description": "SOLO si el usuario pide guardar o exportar: ruta .xlsx "
                          "(ej: Documents/reporte.xlsx). Si no lo pidió, no incluyas este campo."}

def _encontrar(ruta):
    """Acepta ruta completa o solo el nombre del archivo (lo busca en las carpetas habituales)."""
    p = Path(ruta).expanduser()
    if p.exists():
        return p
    for carpeta in CARPETAS:
        if carpeta.exists():
            hallado = next(carpeta.rglob(p.name), None)
            if hallado:
                return hallado
    raise FileNotFoundError(f"No encontré '{ruta}'. Usa buscar_archivos para ubicarlo.")

def _fila_encabezado(abrir):
    """Reportes con título arriba ('REPORTE OCTUBRE' en la fila 1): el encabezado real es
    la primera fila casi llena y con texto, entre las primeras 20."""
    muestra = abrir(header=None, nrows=20)
    llenas = muestra.notna().sum(axis=1)
    for i, fila in muestra.iterrows():
        valores = fila.dropna()
        if llenas[i] >= max(2, 0.8 * llenas.max()) and \
                sum(isinstance(v, str) for v in valores) >= len(valores) / 2:
            return i
    return 0

_cache = {}  # (ruta, hoja) → (fecha de modificación, tabla): no releer un Excel grande (~10 s)

def _leer(ruta, hoja=None):
    p = _encontrar(ruta)
    clave, modificado = (str(p), hoja), p.stat().st_mtime
    if clave in _cache and _cache[clave][0] == modificado:
        return _cache[clave][1]
    if p.suffix.lower() == ".csv":
        abrir = lambda **kw: pd.read_csv(p, sep=None, engine="python", **kw)
    else:
        abrir = lambda **kw: pd.read_excel(p, sheet_name=hoja or 0, **kw)
    df = abrir(header=_fila_encabezado(abrir)).dropna(how="all").dropna(how="all", axis=1)
    _cache.clear()  # solo el último archivo, para no llenar la RAM
    _cache[clave] = (modificado, df)
    return df

def _tabla(df, max_filas, limite=6000):
    """Primeras filas como texto, con menos filas si hay muchas columnas: el modelo
    recibe máximo 10.000 caracteres por herramienta y una tabla cortada lo confunde."""
    for n in range(min(max_filas, len(df)), 0, -1):
        texto = df.head(n).to_string()
        if len(texto) <= limite:
            return texto, n
    return f"(Demasiadas columnas para mostrar filas de ejemplo; hay {len(df.columns)}.)", 0

def _columna(df, nombre):
    """Busca la columna sin importar mayúsculas ni espacios."""
    for c in df.columns:
        if str(c).strip().lower() == nombre.strip().lower():
            return c
    raise KeyError(f"No existe la columna '{nombre}'. Columnas: {', '.join(map(str, df.columns))}")

def _num(x):
    """Número en formato colombiano: 3.815.700 o 1.234,56 (menos errores al copiarlo)."""
    texto = f"{x:,.0f}" if float(x).is_integer() else f"{x:,.2f}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")

def _mostrar(df, guardar_en=None):
    vista = df.head(MAX_FILAS).copy()  # solo para mostrar; el Excel guardado conserva los números
    for c in vista.select_dtypes("number").columns:
        vista[c] = vista[c].map(_num)
    texto, n = _tabla(vista, MAX_FILAS)
    if len(df) > n:
        texto += f"\n... ({len(df)} filas en total, se muestran {n})"
    if guardar_en:
        destino = Path(guardar_en).expanduser()
        if not destino.is_absolute():
            destino = Path.home() / destino
        destino = destino.with_suffix(".xlsx")
        if destino.exists() and not confirmar(f"sobrescribir {destino}"):
            return texto + "\nNo se guardó: el usuario rechazó sobrescribir."
        destino.parent.mkdir(parents=True, exist_ok=True)
        df.to_excel(destino, index=False)
        texto += f"\nGuardado en {destino}"
    return texto

@skill("Busca archivos por nombre en Escritorio, Documentos, Descargas y OneDrive. "
       "Devuelve las rutas completas, los más recientes primero.",
       {"nombre": {"type": "string", "description": "Parte del nombre, ej: 'flota' o '.xlsx'"}}, aviso="Buscando archivos", datos_externos=True)
def buscar_archivos(nombre):
    patron = nombre if "*" in nombre else f"*{nombre}*"
    hallados = {f for c in CARPETAS if c.exists() for f in c.rglob(patron) if f.is_file()}
    if not hallados:
        return f"No encontré archivos con '{nombre}'."
    recientes = sorted(hallados, key=lambda f: f.stat().st_mtime, reverse=True)[:15]
    return "\n".join(str(f) for f in recientes)

@skill("Muestra las hojas, columnas, cantidad de filas y primeras filas de un Excel o CSV. "
       "Úsala SIEMPRE antes de filtrar o agrupar, para conocer los nombres exactos de las columnas.",
       {"ruta": {"type": "string", "description": "Ruta o nombre del archivo"}, "hoja": HOJA},
       opcionales=("hoja",), aviso="Leyendo el Excel", datos_externos=True)
def ver_excel(ruta, hoja=None):
    p = _encontrar(ruta)
    texto = f"Archivo: {p}\n"
    if p.suffix.lower() != ".csv":
        texto += f"Hojas: {', '.join(pd.ExcelFile(p).sheet_names)}\n"
    df = _leer(p, hoja)
    columnas = ", ".join(f"{c} ({t})" for c, t in df.dtypes.astype(str).items())
    filas, _ = _tabla(df, 10)
    texto += f"Filas: {len(df)}\nColumnas: {columnas}\n\nPrimeras filas:\n{filas}"
    return texto

OPERADORES = {
    "igual": lambda s, v: s.astype(str).str.lower() == str(v).lower() if isinstance(v, str) else s == v,
    "distinto": lambda s, v: s.astype(str).str.lower() != str(v).lower() if isinstance(v, str) else s != v,
    "mayor": lambda s, v: s > v,
    "menor": lambda s, v: s < v,
    "contiene": lambda s, v: s.astype(str).str.contains(str(v), case=False, na=False),
}

@skill("Filtra las filas de un Excel o CSV según una condición sobre una columna.",
       {"ruta": {"type": "string"},
        "columna": {"type": "string"},
        "condicion": {"type": "string", "enum": list(OPERADORES)},
        "valor": {"type": "string", "description": "Valor a comparar (número o texto)"},
        "hoja": HOJA, "guardar_en": GUARDAR},
       opcionales=("hoja", "guardar_en"), aviso="Filtrando los datos", datos_externos=True)
def filtrar_excel(ruta, columna, condicion, valor, hoja=None, guardar_en=None):
    df = _leer(ruta, hoja)
    col = _columna(df, columna)
    try:
        valor = float(valor)
    except ValueError:
        pass
    resultado = df[OPERADORES[condicion](df[col], valor)]
    return f"{len(resultado)} filas cumplen la condición.\n" + _mostrar(resultado, guardar_en)

OPERACIONES = {"suma": "sum", "promedio": "mean", "conteo": "count", "maximo": "max", "minimo": "min"}

@skill("Agrupa un Excel o CSV por una columna y calcula suma, promedio, conteo, máximo o mínimo "
       "de otra (ej: costo total de combustible por vehículo). Ordena de mayor a menor.",
       {"ruta": {"type": "string"},
        "agrupar_por": {"type": "string", "description": "Columna para agrupar (ej: Placa)"},
        "columna_valor": {"type": "string", "description": "Columna a calcular (ej: Costo)"},
        "operacion": {"type": "string", "enum": list(OPERACIONES)},
        "hoja": HOJA, "guardar_en": GUARDAR},
       opcionales=("hoja", "guardar_en"), aviso="Calculando totales", datos_externos=True)
def agrupar_excel(ruta, agrupar_por, columna_valor, operacion, hoja=None, guardar_en=None):
    df = _leer(ruta, hoja)
    grupo, valor = _columna(df, agrupar_por), _columna(df, columna_valor)
    resultado = (df.groupby(grupo)[valor].agg(OPERACIONES[operacion])
                   .sort_values(ascending=False).reset_index())
    resultado.columns = [grupo, f"{operacion} de {valor}"]
    total = f"Total general ({operacion}): {_num(df[valor].agg(OPERACIONES[operacion]))}\n"
    return total + _mostrar(resultado, guardar_en)
