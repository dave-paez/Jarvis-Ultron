"""Herramientas de Power BI para Jarvis: encontrar reportes, ver su estructura y medidas, consultar los
datos de un reporte abierto con DAX, crear o corregir medidas en proyectos .pbip y documentar un reporte
en Word. Lo que se lee de un reporte va marcado como datos externos."""
from datetime import datetime
from pathlib import Path

from skills import preguntar, skill
from skills.powerbi.scripts import archivos, vivo

OCULTAS = ("LocalDateTable_", "DateTableTemplate_")  # tablas de fechas automáticas de Power BI

from skills import sin_tildes as _sin_tildes  # noqa: E402 (una sola versión en todo Jarvis)

def _abierto(ruta):
    """Puerto del reporte si está abierto en Power BI Desktop, o None."""
    nombre = _sin_tildes(Path(ruta).stem)
    for r in vivo.abiertos():
        if _sin_tildes(r["reporte"]) == nombre:
            return r["puerto"]
    return None

def _resolver(reporte):
    """(ruta o None, puerto o None). Sin nombre: el único reporte abierto."""
    if not (reporte or "").strip():
        abiertos = vivo.abiertos()
        if len(abiertos) == 1:
            nombre = abiertos[0]["reporte"]
            try:
                return archivos.encontrar(nombre), abiertos[0]["puerto"]
            except FileNotFoundError:
                return None, abiertos[0]["puerto"]
        if not abiertos:
            raise RuntimeError("no hay ningún reporte abierto en Power BI y no se dijo cuál. Pregúntale al usuario.")
        raise RuntimeError("hay varios reportes abiertos: " + ", ".join(r["reporte"] for r in abiertos) +
                           ". Indica cuál.")
    for r in vivo.abiertos():  # un reporte abierto se reconoce por el título de su ventana
        if all(p in _sin_tildes(r["reporte"]) for p in _sin_tildes(reporte).split()):
            try:
                return archivos.encontrar(r["reporte"]), r["puerto"]
            except FileNotFoundError:
                return None, r["puerto"]
    ruta = archivos.encontrar(reporte)
    return ruta, _abierto(ruta)

def _abrir_y_esperar(ruta, minutos=4):
    """Abre el reporte en Power BI Desktop y espera a que su modelo responda. Devuelve el puerto o None."""
    import os
    import time
    os.startfile(ruta)
    limite = time.time() + minutos * 60
    while time.time() < limite:
        time.sleep(5)
        if puerto := _abierto(ruta):
            try:
                vivo.consultar(puerto, 'EVALUATE ROW("ok", 1)', max_filas=1)  # el modelo ya terminó de cargar
                return puerto
            except RuntimeError:
                pass
    return None

def _modelo(ruta, puerto):
    """Modelo en vivo (si está abierto: trae errores de las medidas) o leído del archivo (.pbip/.pbit)."""
    if puerto:
        return vivo.modelo(puerto), "en vivo"
    if ruta and (m := archivos.modelo(ruta)):
        return m, "del archivo"
    return None, ""

def _visibles(modelo):
    return [t for t in modelo["tablas"] if not t["nombre"].startswith(OCULTAS)]

@skill("Lista los reportes de Power BI del usuario (.pbix y proyectos .pbip) y cuáles están abiertos ahora.",
       {"buscar": {"type": "string", "description": "Opcional: parte del nombre, ej: 'flota'"}},
       opcionales=("buscar",), aviso="Buscando sus reportes de Power BI", datos_externos=True)
def reportes_powerbi(buscar=""):
    abiertos = {_sin_tildes(r["reporte"]) for r in vivo.abiertos()}
    lista = [r for r in archivos.reportes()
             if all(p in _sin_tildes(r["ruta"].stem) for p in _sin_tildes(buscar or "").split())]
    if not lista:
        return f"No encontré reportes de Power BI{f' con «{buscar}»' if buscar else ''}."
    lineas = []
    for r in lista[:15]:
        marca = " ← ABIERTO" if _sin_tildes(r["ruta"].stem) in abiertos else ""
        tipo = " (proyecto editable)" if r["ruta"].suffix.lower() == ".pbip" else ""
        lineas.append(f"- {r['ruta'].name}{tipo} · {r['mb']:.1f} MB · {datetime.fromtimestamp(r['fecha']):%d/%m/%Y}"
                      f"{marca}\n  {r['ruta'].parent}")
    extra = f"\n(y {len(lista) - 15} más)" if len(lista) > 15 else ""
    return f"{len(lista)} reporte(s):\n" + "\n".join(lineas) + extra

@skill("Muestra cómo está armado un reporte de Power BI: páginas, visuales (tipo, título y campos) y el modelo "
       "(tablas, medidas y relaciones). No hace falta abrirlo.",
       {"reporte": {"type": "string", "description": "Nombre (o parte) del reporte, o su ruta"}},
       aviso="Revisando el reporte", datos_externos=True)
def estructura_powerbi(reporte):
    ruta, puerto = _resolver(reporte)
    partes = [f"Reporte: {ruta.name if ruta else reporte}" + (" (abierto en Power BI)" if puerto else "")]
    if ruta:
        for p in archivos.paginas(ruta):
            datos = [v for v in p["visuales"] if not v["decorativo"]]
            partes.append(f"\nPágina «{p['nombre']}» ({len(datos)} visuales de datos):")
            for v in datos[:12]:
                titulo = f" «{v['titulo']}»" if v["titulo"] else ""
                partes.append(f"- {v['tipo']}{titulo}: {', '.join(v['campos'][:4]) or '(sin campos)'}")
            if len(datos) > 12:
                partes.append(f"- … y {len(datos) - 12} más")
    modelo, origen = _modelo(ruta, puerto)
    if not modelo:
        partes.append("\nModelo: es un .pbix; para ver tablas y medidas hay que abrirlo en Power BI "
                      "(con abrir_app y la ruta del archivo).")
        return "\n".join(partes)
    tablas = _visibles(modelo)
    partes.append(f"\nModelo ({origen}): {len(tablas)} tablas, "
                  f"{sum(len(t['medidas']) for t in tablas)} medidas, {len(modelo['relaciones'])} relaciones.")
    for t in tablas[:30]:
        oculta = " (oculta)" if t["oculta"] else ""
        partes.append(f"- {t['nombre']}{oculta}: {len(t['columnas'])} columnas"
                      + (f", medidas: {', '.join(m['nombre'] for m in t['medidas'][:8])}" if t["medidas"] else ""))
    relaciones = [r for r in modelo["relaciones"] if not any(o in r["desde"] + r["hacia"] for o in OCULTAS)]
    if relaciones:
        partes.append("Relaciones: " + "; ".join(f"{r['desde']} → {r['hacia']}" + ("" if r["activa"] else " (inactiva)")
                                                   for r in relaciones[:20]))
    return "\n".join(partes)

@skill("Muestra las medidas DAX de un reporte de Power BI (fórmula, formato y si tienen error). Si el reporte "
       "está abierto se leen en vivo. Úsala antes de consultar datos o de crear/corregir una medida.",
       {"reporte": {"type": "string", "description": "Opcional: nombre del reporte (por defecto, el abierto)"},
        "buscar": {"type": "string", "description": "Opcional: parte del nombre de la medida o de su tabla"}},
       opcionales=("reporte", "buscar"), aviso="Leyendo las medidas", datos_externos=True)
def medidas_powerbi(reporte="", buscar=""):
    ruta, puerto = _resolver(reporte)
    modelo, origen = _modelo(ruta, puerto)
    if not modelo:
        return f"{ruta.name} es un .pbix cerrado: ábralo en Power BI (abrir_app con su ruta) para leer sus medidas."
    filtro = _sin_tildes(buscar or "")
    lineas, errores, total = [], 0, 0
    for t in _visibles(modelo):
        for m in t["medidas"]:
            if filtro and filtro not in _sin_tildes(f"{t['nombre']} {m['nombre']}"):
                continue
            total += 1
            errores += bool(m["error"])
            if len(lineas) < 25:
                dax = m["dax"] if len(m["dax"]) <= 500 else m["dax"][:500] + " …"
                lineas.append(f"[{m['nombre']}] (tabla {t['nombre']}{', formato ' + m['formato'] if m['formato'] else ''})"
                              + (f"  ⚠ ERROR: {m['error']}" if m["error"] else "") + f"\n  = {dax}")
    if not total:
        return f"No hay medidas{f' con «{buscar}»' if buscar else ''} en {ruta.name if ruta else 'el reporte'}."
    cabeza = f"{total} medida(s) ({origen})" + (f", {errores} con error" if errores else "") + ":"
    return cabeza + "\n" + "\n".join(lineas) + (f"\n… y {total - 25} más (filtra con 'buscar')" if total > 25 else "")

def _tabla_texto(datos):
    cols = datos["columnas"]
    filas = datos["filas"]
    def celda(v):
        if isinstance(v, float):
            return f"{v:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
        if isinstance(v, int) and not isinstance(v, bool):
            return f"{v:,}".replace(",", ".")
        return "" if v is None else str(v)
    lineas = [" | ".join(c.split("[")[-1].rstrip("]") for c in cols)]
    lineas += [" | ".join(celda(v) for v in f) for f in filas]
    extra = f"\n(mostrando {len(filas)} de {datos['total']} filas)" if datos["total"] > len(filas) else ""
    return "\n".join(lineas) + extra

@skill("Consulta los DATOS de un reporte ABIERTO en Power BI con una consulta DAX y devuelve el resultado. "
       "Ej: 'EVALUATE ROW(\"Total\", [Total Pendientes])' o 'EVALUATE TOPN(10, SUMMARIZECOLUMNS(Dim_Proveedor"
       "[Proveedor], \"Pendientes\", [Total Pendientes]), [Pendientes], DESC) ORDER BY [Pendientes] DESC'. "
       "Usa nombres EXACTOS de tablas, "
       "columnas y medidas (míralos antes con medidas_powerbi o estructura_powerbi). Si da error, corrígela.",
       {"dax": {"type": "string", "description": "Consulta DAX que empieza con EVALUATE (o una medida/expresión)"},
        "reporte": {"type": "string", "description": "Opcional: nombre del reporte (si está cerrado, lo abre solo)"}},
       opcionales=("reporte",), aviso="Consultando Power BI", datos_externos=True)
def consultar_powerbi(dax, reporte=""):
    ruta, puerto = _resolver(reporte)
    if not puerto:  # se abre solo: el usuario pidió un dato, no abrir archivos a mano
        puerto = _abrir_y_esperar(ruta)
        if not puerto:
            return (f"Abrí {ruta.name} en Power BI pero no terminó de cargar en 4 minutos. Dígale al usuario que "
                    "espere a que cargue y vuelva a preguntar.")
    consulta = dax.strip().rstrip(";")
    if not consulta.upper().startswith(("EVALUATE", "DEFINE")):
        consulta = f'EVALUATE ROW("Resultado", {consulta})'  # una medida o expresión suelta
    try:
        datos = vivo.consultar(puerto, consulta, max_filas=50)
    except RuntimeError as e:
        return (f"Error de DAX: {str(e)[:500]}\nRevisa los nombres exactos con medidas_powerbi o "
                "estructura_powerbi y vuelve a intentar.")
    if not datos["filas"]:
        return "La consulta no devolvió filas (puede que no haya datos para ese filtro)."
    return _tabla_texto(datos)

@skill("Crea o corrige una medida DAX en un PROYECTO de Power BI (.pbip). Si el reporte está abierto, primero "
       "prueba la fórmula. Le muestra al usuario la medida y solo la guarda si dice que sí (con copia de respaldo).",
       {"reporte": {"type": "string", "description": "Nombre del proyecto .pbip"},
        "tabla": {"type": "string", "description": "Tabla donde va la medida (ej. la tabla de medidas)"},
        "nombre": {"type": "string", "description": "Nombre de la medida"},
        "dax": {"type": "string", "description": "Fórmula DAX, sin 'Nombre ='. Puede tener varias líneas (VAR/RETURN)"},
        "formato": {"type": "string", "description": "Opcional: formato, ej. '#,0', '0.0%', '\\$ #,0'"}},
       opcionales=("formato",), aviso="Preparando la medida", sensible=True)
def crear_medida_powerbi(reporte, tabla, nombre, dax, formato=""):
    ruta, puerto = _resolver(reporte)
    if not ruta or ruta.suffix.lower() != ".pbip":
        return ("Solo puedo escribir medidas en proyectos .pbip (los .pbix guardan el modelo cerrado). En Power BI: "
                "Archivo > Guardar como > Proyecto de Power BI (.pbip), y luego se la creo.")
    dax = dax.strip()
    if dax.lower().startswith(nombre.lower()) and "=" in dax.split("\n")[0]:
        dax = dax.split("=", 1)[1].strip()  # el modelo a veces escribe "Nombre = fórmula"
    modelo = archivos.modelo(ruta)
    t = next((t for t in modelo["tablas"] if t["nombre"].lower() == tabla.lower()), None)
    if not t:
        return f"Error: no existe la tabla '{tabla}'. Tablas: {', '.join(x['nombre'] for x in _visibles(modelo)[:25])}."
    existe = next((m for m in t["medidas"] if m["nombre"].lower() == nombre.lower()), None)
    prueba = ""
    if puerto:
        try:
            r = vivo.consultar(puerto, f'EVALUATE ROW("v", {dax})', max_filas=1)
            prueba = f"\nLa probé en el reporte abierto: da {_tabla_texto(r).splitlines()[-1]} (sin filtros)."
        except RuntimeError as e:
            return f"La fórmula tiene un error en Power BI, no la guardé: {str(e)[:400]}\nCorrígela y vuelve a intentar."

    def guardar():
        archivo, _, respaldo = archivos.escribir_medida(ruta, t["nombre"], nombre, dax, formato)
        aviso = (" Como el proyecto está abierto en Power BI, ciérrelo SIN guardar y vuelva a abrirlo para verla "
                 "(si guarda desde Power BI, se perdería el cambio).") if puerto else " Ábralo en Power BI para verla."
        return f"Listo, señor: medida «{nombre}» guardada en {t['nombre']}. Copia del archivo anterior en {respaldo}.{aviso}"

    accion = "CORREGIR la medida existente" if existe else "CREAR la medida"
    antes = f"\n\nAntes:\n{existe['dax']}" if existe else ""
    preguntar(f"Voy a {accion} «{nombre}» en la tabla {t['nombre']} de {ruta.name}:\n\n{nombre} =\n{dax}"
              f"{f'  (formato {formato})' if formato else ''}{antes}{prueba}\n\n¿La guardo, señor?",
              al_si=guardar, al_no=lambda: "Entendido, señor. No cambié nada en el reporte.")
    return "Se le mostró la medida al usuario y se le preguntó si guardarla."

@skill("Crea un documento de Word que documenta un reporte de Power BI: páginas y visuales, tablas, todas las "
       "medidas con su DAX y las relaciones. Úsala cuando pida documentar o explicar un reporte completo.",
       {"reporte": {"type": "string", "description": "Nombre (o parte) del reporte"}},
       aviso="Documentando el reporte")
def documentar_powerbi(reporte):
    from docx import Document
    from docx.shared import Pt, RGBColor
    from skills.office.scripts import office

    ruta, puerto = _resolver(reporte)
    nombre = ruta.stem if ruta else reporte
    modelo, origen = _modelo(ruta, puerto)
    doc = Document()
    doc.styles["Normal"].font.name, doc.styles["Normal"].font.size = "Calibri", Pt(10.5)
    titulo = doc.add_heading(f"Documentación – {nombre}", level=0)
    for run in titulo.runs:
        run.font.color.rgb = RGBColor(*office.AZUL)
    from nucleo import identidad
    doc.add_paragraph(f"Generado por {identidad.perfil()['nombre']} el {datetime.now():%d/%m/%Y %H:%M}. Archivo: {ruta or '(abierto en Power BI)'}"
                      ).runs[0].italic = True

    def tabla(encabezados, filas):
        tb = doc.add_table(rows=1, cols=len(encabezados), style="Light Grid Accent 1")
        for i, e in enumerate(encabezados):
            tb.rows[0].cells[i].text = e
        for f in filas:
            celdas = tb.add_row().cells
            for i, v in enumerate(f):
                celdas[i].text = str(v)

    paginas = archivos.paginas(ruta) if ruta else []
    if paginas:
        doc.add_heading("Páginas y visuales", level=1)
        for p in paginas:
            datos = [v for v in p["visuales"] if not v["decorativo"]]
            doc.add_heading(p["nombre"], level=2)
            if datos:
                tabla(["Visual", "Título", "Campos"], [(v["tipo"], v["titulo"], ", ".join(v["campos"])) for v in datos])
    if modelo:
        tablas = _visibles(modelo)
        doc.add_heading(f"Modelo de datos ({origen})", level=1)
        tabla(["Tabla", "Columnas", "Medidas"], [(t["nombre"], len(t["columnas"]), len(t["medidas"])) for t in tablas])
        doc.add_heading("Medidas", level=1)
        for t in tablas:
            if not t["medidas"]:
                continue
            doc.add_heading(t["nombre"], level=2)
            for m in t["medidas"]:
                p = doc.add_paragraph()
                p.add_run(m["nombre"]).bold = True
                if m["formato"]:
                    p.add_run(f"   formato: {m['formato']}").italic = True
                if m["error"]:
                    p.add_run(f"   ⚠ {m['error']}").font.color.rgb = RGBColor(0xC0, 0x00, 0x00)
                codigo = doc.add_paragraph()
                run = codigo.add_run(m["dax"])
                run.font.name, run.font.size = "Consolas", Pt(9)
        relaciones = [r for r in modelo["relaciones"] if not any(o in r["desde"] + r["hacia"] for o in OCULTAS)]
        if relaciones:
            doc.add_heading("Relaciones", level=1)
            tabla(["Desde", "Hacia", "Activa"], [(r["desde"], r["hacia"], "sí" if r["activa"] else "no") for r in relaciones])
    else:
        doc.add_paragraph("El modelo (tablas y medidas) no se incluyó: es un .pbix cerrado. Ábralo en Power BI y "
                          "vuelva a pedir la documentación para incluirlo.")
    destino = office._destino(f"Documentación {nombre}", ".docx")
    doc.save(destino)
    office._abrir(destino)
    medidas = sum(len(t["medidas"]) for t in _visibles(modelo)) if modelo else 0
    return (f"Documentación creada y abierta: {destino} ({len(paginas)} páginas, {medidas} medidas"
            f"{'' if modelo else ', sin el modelo porque el .pbix está cerrado'}).")
