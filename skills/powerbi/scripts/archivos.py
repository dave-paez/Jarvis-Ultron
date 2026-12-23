"""Leer reportes de Power BI SIN abrirlos: páginas y visuales (de .pbix, .pbit y proyectos .pbip) y el
modelo (tablas, medidas, relaciones) de proyectos .pbip (formato TMDL o model.bim) y plantillas .pbit.
Un .pbix guarda el modelo comprimido en binario: para sus medidas hay que abrirlo en Power BI (ver vivo.py)."""
import json
import os
import re
import time
import zipfile
from pathlib import Path

INICIO = Path(os.path.expanduser("~"))
DONDE_BUSCAR = [INICIO / "Downloads", INICIO / "Desktop", INICIO / "Documents", INICIO / "OneDrive - CARGA S.A.S"]
EXTENSIONES = (".pbix", ".pbip", ".pbit")

# ---------- encontrar reportes ----------

_cache = {"hasta": 0.0, "lista": []}

def reportes():
    """Todos los reportes de Power BI en Descargas, Escritorio, Documentos y OneDrive (se recuerda 10 min)."""
    if time.time() < _cache["hasta"]:
        return _cache["lista"]
    lista = []
    for base in DONDE_BUSCAR:
        if not base.exists():
            continue
        for raiz, carpetas, archivos in os.walk(base):
            # no entrar en carpetas de proyectos .pbip, perfiles ni carpetas ocultas (más rápido)
            carpetas[:] = [c for c in carpetas if not c.startswith(".") and not c.endswith((".Report", ".SemanticModel",
                           ".Dataset")) and c not in ("node_modules", "__pycache__", "AppData")]
            for a in archivos:
                if a.lower().endswith(EXTENSIONES):
                    ruta = Path(raiz) / a
                    try:
                        info = ruta.stat()  # una sola lectura por archivo (OneDrive tiene miles)
                        lista.append({"ruta": ruta, "mb": info.st_size / 1e6, "fecha": info.st_mtime})
                    except OSError:
                        pass
    lista.sort(key=lambda r: r["fecha"], reverse=True)
    _cache.update(hasta=time.time() + 600, lista=lista)
    return lista

from skills import sin_tildes as _sin_tildes  # noqa: E402 (una sola versión en todo Jarvis)

def encontrar(nombre):
    """Ruta completa, o parte del nombre ('facturas' → Tablero Facturas.pbix). Prefiere .pbip (se puede editar)."""
    ruta = Path(nombre).expanduser()
    if ruta.exists() and ruta.suffix.lower() in EXTENSIONES:
        return ruta
    palabras = _sin_tildes(nombre).replace(".pbix", "").replace(".pbip", "").split()
    hallados = [r["ruta"] for r in reportes() if all(p in _sin_tildes(r["ruta"].stem) for p in palabras)]
    if not hallados:
        raise FileNotFoundError(f"no encontré un reporte de Power BI con '{nombre}'. Usa reportes_powerbi para ver la lista.")
    hallados.sort(key=lambda r: (r.suffix.lower() != ".pbip", len(r.stem)))
    return hallados[0]

# ---------- páginas y visuales ----------

NOMBRES_VISUAL = {
    "card": "tarjeta", "cardVisual": "tarjeta", "multiRowCard": "tarjeta de varias filas", "tableEx": "tabla",
    "pivotTable": "matriz", "clusteredColumnChart": "columnas", "columnChart": "columnas",
    "stackedColumnChart": "columnas apiladas", "clusteredBarChart": "barras", "barChart": "barras",
    "stackedBarChart": "barras apiladas", "lineChart": "líneas", "areaChart": "área", "pieChart": "torta",
    "donutChart": "anillo", "slicer": "segmentador", "advancedSlicerVisual": "segmentador", "map": "mapa",
    "filledMap": "mapa coropletas", "azureMap": "mapa", "gauge": "medidor", "kpi": "KPI", "textbox": "cuadro de texto",
    "image": "imagen", "shape": "forma", "actionButton": "botón", "lineClusteredColumnComboChart": "líneas y columnas",
    "lineStackedColumnComboChart": "líneas y columnas apiladas", "waterfallChart": "cascada", "funnel": "embudo",
    "scatterChart": "dispersión", "treemap": "mapa de árbol", "ribbonChart": "cinta", "decompositionTreeVisual":
    "árbol de descomposición", "keyDriversVisual": "influenciadores clave", "group": "grupo", "bookmarkNavigator":
    "navegador de marcadores", "pageNavigator": "navegador de páginas",
}
DECORATIVOS = {"textbox", "image", "shape", "actionButton", "group", "bookmarkNavigator", "pageNavigator"}

def _literal(objetos):
    """Título escrito a mano en un visual: objects.title[0].properties.text.expr.Literal.Value."""
    try:
        valor = objetos["title"][0]["properties"]["text"]["expr"]["Literal"]["Value"]
        return valor.strip("'")
    except (KeyError, IndexError, TypeError):
        return ""

def _campos_pbir(visual):
    campos = []
    for rol in (visual.get("query", {}).get("queryState") or {}).values():
        for p in rol.get("projections", []):
            if p.get("queryRef"):
                campos.append(p["queryRef"])
    return campos

def _campos_legado(config):
    seleccion = (config.get("singleVisual", {}).get("prototypeQuery") or {}).get("Select", [])
    return [s.get("Name", "") for s in seleccion if s.get("Name")]

def _visual(tipo, titulo, campos):
    return {"tipo": NOMBRES_VISUAL.get(tipo, tipo), "decorativo": tipo in DECORATIVOS, "titulo": titulo,
            "campos": list(dict.fromkeys(campos))}

def _paginas_layout(layout):
    """Formato clásico: Report/Layout (dentro del .pbix) o report.json con 'sections'."""
    paginas = []
    for seccion in layout.get("sections", []):
        visuales = []
        for vc in seccion.get("visualContainers", []):
            try:
                config = json.loads(vc.get("config", "{}"))
            except ValueError:
                continue
            sv = config.get("singleVisual", {})
            tipo = sv.get("visualType", "group" if "singleVisualGroup" in config else "?")
            titulo = _literal(sv.get("vcObjects", {})) or _literal(sv.get("objects", {}))
            visuales.append(_visual(tipo, titulo, _campos_legado(config)))
        paginas.append({"nombre": seccion.get("displayName", "?"), "visuales": visuales,
                        "orden": seccion.get("ordinal", 0)})
    return sorted(paginas, key=lambda p: p["orden"])

def paginas(ruta):
    """Páginas del reporte con sus visuales (tipo, título y campos que usa)."""
    ruta = Path(ruta)
    if ruta.suffix.lower() in (".pbix", ".pbit"):
        with zipfile.ZipFile(ruta) as z:
            nombres = z.namelist()
            if "Report/Layout" in nombres:
                return _paginas_layout(json.loads(z.read("Report/Layout").decode("utf-16-le")))
            return _paginas_carpeta(lambda r: z.read(r).decode("utf-8-sig"),
                                    [n for n in nombres if n.startswith("Report/definition/pages/")],
                                    "Report/definition/pages")
    carpeta = ruta.with_suffix(".Report")
    if (carpeta / "report.json").exists() and not (carpeta / "definition").exists():
        return _paginas_layout(json.loads((carpeta / "report.json").read_text(encoding="utf-8-sig")))
    base = carpeta / "definition" / "pages"
    archivos = [p.relative_to(carpeta).as_posix() for p in base.rglob("*.json")]
    return _paginas_carpeta(lambda r: (carpeta / r).read_text(encoding="utf-8-sig"), archivos, "definition/pages")

def _paginas_carpeta(leer, archivos, prefijo):
    """Formato nuevo (PBIR): pages/<id>/page.json y pages/<id>/visuals/<id>/visual.json.
    `leer(ruta_relativa)` devuelve el texto (sirve para la carpeta del .pbip y para el zip del .pbix)."""
    orden = []
    if f"{prefijo}/pages.json" in archivos:
        orden = json.loads(leer(f"{prefijo}/pages.json")).get("pageOrder", [])
    paginas = {}
    for a in archivos:
        partes = a[len(prefijo) + 1:].split("/")
        if len(partes) == 2 and partes[1] == "page.json":
            datos = json.loads(leer(a))
            paginas.setdefault(partes[0], {"visuales": []})["nombre"] = datos.get("displayName", partes[0])
        elif len(partes) == 4 and partes[1] == "visuals" and partes[3] == "visual.json":
            datos = json.loads(leer(a))
            v = datos.get("visual", {})
            tipo = v.get("visualType", "group" if "visualGroup" in datos else "?")
            titulo = _literal(v.get("visualContainerObjects", {})) or _literal(v.get("objects", {}))
            paginas.setdefault(partes[0], {"visuales": []})["visuales"].append(_visual(tipo, titulo, _campos_pbir(v)))
    ids = [i for i in orden if i in paginas] + [i for i in paginas if i not in orden]
    return [{"nombre": paginas[i].get("nombre", i), "visuales": paginas[i]["visuales"]} for i in ids]

# ---------- modelo de un proyecto .pbip (TMDL) o plantilla .pbit ----------

def _nombre_tmdl(texto):
    """'Gasto total' o Gasto → Gasto total / Gasto (sin comillas)."""
    texto = texto.strip()
    return texto[1:-1].replace("''", "'") if texto.startswith("'") and texto.endswith("'") else texto

def leer_tmdl(texto):
    """Una tabla TMDL → nombre, columnas y medidas (con DAX en una o varias líneas, o entre ```)."""
    tabla = {"nombre": "", "columnas": [], "medidas": [], "oculta": False}
    lineas = texto.splitlines()
    i = 0
    while i < len(lineas):
        linea = lineas[i]
        if m := re.match(r"^table (.+)$", linea):
            tabla["nombre"] = _nombre_tmdl(m[1])
        elif linea.strip() == "isHidden" and linea.startswith("\t") and not linea.startswith("\t\t"):
            tabla["oculta"] = True
        elif m := re.match(r"^\tcolumn (.+?)(\s*=.*)?$", linea):
            tabla["columnas"].append(_nombre_tmdl(m[1]))
        elif m := re.match(r"^\tmeasure ((?:'(?:[^']|'')+')|[^=]+?)\s*=\s*(.*)$", linea):
            medida = {"nombre": _nombre_tmdl(m[1]), "dax": m[2].strip(), "formato": "", "carpeta": "", "error": ""}
            expresion = [medida["dax"]] if medida["dax"] and medida["dax"] != "```" else []
            cercado = medida["dax"] == "```"
            propiedades = False  # tras la primera propiedad ya no hay DAX (extendedProperty trae JSON con sangría)
            i += 1
            while i < len(lineas):
                l = lineas[i]
                if cercado:
                    if l.strip() == "```":
                        cercado = False
                    else:
                        expresion.append(l.strip("\t").rstrip())
                elif not propiedades and l.startswith("\t\t\t"):
                    expresion.append(l.strip("\t").rstrip())  # continuación del DAX (más sangría)
                elif m2 := re.match(r"^\t\t(formatString|displayFolder):\s*(.*)$", l):
                    medida["formato" if m2[1] == "formatString" else "carpeta"] = m2[2].strip()
                    propiedades = True
                elif l.startswith("\t\t") or not l.strip():
                    propiedades = propiedades or bool(l.strip())  # otras propiedades (lineageTag…) o línea en blanco
                else:
                    i -= 1
                    break
                i += 1
            medida["dax"] = "\n".join(expresion).strip()
            tabla["medidas"].append(medida)
        i += 1
    return tabla

def carpeta_modelo(ruta):
    """Carpeta del modelo de un proyecto .pbip (X.SemanticModel o X.Dataset)."""
    ruta = Path(ruta)
    for sufijo in (".SemanticModel", ".Dataset"):
        if (c := ruta.with_suffix(sufijo)).is_dir():
            return c
    return None

def modelo(ruta):
    """Modelo de un .pbip (TMDL o model.bim) o de un .pbit. None si es un .pbix (hay que abrirlo)."""
    ruta = Path(ruta)
    if ruta.suffix.lower() == ".pbit":
        with zipfile.ZipFile(ruta) as z:
            return _modelo_bim(json.loads(z.read("DataModelSchema").decode("utf-16-le")))
    carpeta = carpeta_modelo(ruta) if ruta.suffix.lower() == ".pbip" else None
    if not carpeta:
        return None
    if (carpeta / "model.bim").exists():
        return _modelo_bim(json.loads((carpeta / "model.bim").read_text(encoding="utf-8-sig")))
    definicion = carpeta / "definition"
    tablas = [leer_tmdl(t.read_text(encoding="utf-8-sig")) for t in sorted((definicion / "tables").glob("*.tmdl"))]
    relaciones = []
    rel = definicion / "relationships.tmdl"
    if rel.exists():
        actual = None
        for linea in rel.read_text(encoding="utf-8-sig").splitlines():
            if linea.startswith("relationship "):
                actual = {"desde": "", "hacia": "", "activa": True}
                relaciones.append(actual)
            elif actual is not None and (m := re.match(r"^\t(fromColumn|toColumn):\s*(.+)$", linea)):
                actual["desde" if m[1] == "fromColumn" else "hacia"] = _columna_tmdl(m[2])
            elif actual is not None and linea.strip() == "isActive: false":
                actual["activa"] = False
    return {"tablas": tablas, "relaciones": relaciones}

def _columna_tmdl(texto):
    """'BD Ordenes'.'Fecha Cierre' → BD Ordenes[Fecha Cierre]."""
    m = re.match(r"^((?:'(?:[^']|'')+')|[^.]+)\.(.+)$", texto.strip())
    return f"{_nombre_tmdl(m[1])}[{_nombre_tmdl(m[2])}]" if m else texto.strip()

def _modelo_bim(bim):
    datos = bim.get("model", bim)
    tablas = []
    for t in datos.get("tables", []):
        tablas.append({"nombre": t.get("name", "?"), "oculta": t.get("isHidden", False),
                       "columnas": [c.get("name", "?") for c in t.get("columns", []) if c.get("type") != "rowNumber"],
                       "medidas": [{"nombre": m.get("name", "?"), "carpeta": m.get("displayFolder", ""), "error": "",
                                    "dax": "\n".join(m["expression"]) if isinstance(m.get("expression"), list)
                                    else (m.get("expression") or ""), "formato": m.get("formatString", "")}
                                   for m in t.get("measures", [])]})
    relaciones = [{"desde": f"{r.get('fromTable')}[{r.get('fromColumn')}]", "hacia": f"{r.get('toTable')}[{r.get('toColumn')}]",
                   "activa": r.get("isActive", True)} for r in datos.get("relationships", [])]
    return {"tablas": tablas, "relaciones": relaciones}

# ---------- escribir una medida en un proyecto .pbip ----------

def _nombre_para_tmdl(nombre):
    return nombre if re.fullmatch(r"[A-Za-z_][\w]*", nombre) else "'" + nombre.replace("'", "''") + "'"

def escribir_medida(ruta, tabla, nombre, dax, formato="", carpeta=""):
    """Agrega (o reemplaza) una medida en la tabla TMDL de un .pbip. Guarda copia del archivo antes.
    Devuelve (archivo_tmdl, texto_anterior_de_la_medida_o_None)."""
    definicion = carpeta_modelo(ruta) / "definition" / "tables"
    archivo = next((t for t in definicion.glob("*.tmdl")
                    if leer_tmdl(t.read_text(encoding="utf-8-sig"))["nombre"].lower() == tabla.lower()), None)
    if not archivo:
        raise FileNotFoundError(f"no existe la tabla '{tabla}' en el modelo.")
    texto = archivo.read_text(encoding="utf-8-sig")
    lineas_dax = dax.strip().splitlines()
    bloque = [f"\tmeasure {_nombre_para_tmdl(nombre)} =" + (f" {lineas_dax[0]}" if len(lineas_dax) == 1 else "")]
    if len(lineas_dax) > 1:
        bloque += [f"\t\t\t{l.strip()}" for l in lineas_dax]
    if formato:
        bloque.append(f"\t\tformatString: {formato}")
    if carpeta:
        bloque.append(f"\t\tdisplayFolder: {carpeta}")
    nuevo = "\n".join(bloque) + "\n"

    lineas = texto.splitlines(keepends=True)
    anterior = None
    for i, linea in enumerate(lineas):
        m = re.match(r"^\tmeasure ((?:'(?:[^']|'')+')|[^=]+?)\s*=", linea)
        if m and _nombre_tmdl(m[1]).lower() == nombre.lower():
            fin = i + 1
            while fin < len(lineas) and (lineas[fin].startswith("\t\t") or not lineas[fin].strip()):
                fin += 1
            anterior = "".join(lineas[i:fin]).rstrip()
            # se conservan las propiedades que no se cambian (lineageTag…), quitando las que se reemplazan
            extras = [l for l in lineas[i + 1:fin] if re.match(r"^\t\t\w[\w ]*:", l)
                      and not re.match(r"^\t\t(formatString|displayFolder):", l)]
            extras += [l for l in lineas[i + 1:fin] if re.match(r"^\t\t(formatString|displayFolder):", l)
                       and not (formato if "formatString" in l else carpeta)]
            lineas[i:fin] = [nuevo] + extras + ["\n"]
            break
    else:
        # nueva: después de la línea 'table …' y sus propiedades, antes de la primera columna o medida
        pos = next((i for i, l in enumerate(lineas) if re.match(r"^\t(column|measure|partition|hierarchy) ", l)),
                   len(lineas))
        lineas[pos:pos] = [nuevo, "\n"]
    # La copia va FUERA de la carpeta del modelo: Power BI podría intentar leer cualquier archivo de ahí
    respaldos = Path(ruta).parent / ".jarvis-respaldos"
    respaldos.mkdir(exist_ok=True)
    respaldo = respaldos / f"{archivo.stem} {time.strftime('%Y-%m-%d %H%M%S')}.tmdl"
    respaldo.write_text(texto, encoding="utf-8")
    archivo.write_text("".join(lineas), encoding="utf-8")
    return archivo, anterior, respaldo
