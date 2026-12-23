"""Crea documentos de Word y presentaciones de PowerPoint a partir de texto sencillo (estilo markdown).
El modelo escribe el contenido; el código arma el archivo con formato, lo guarda en Documentos\\Jarvis
y lo abre para que el usuario lo revise."""
import os
import re
from datetime import date
from pathlib import Path

from skills import skill

CARPETA = Path(os.path.expanduser("~/OneDrive - CARGA S.A.S/Documentos"))
if not CARPETA.exists():
    CARPETA = Path(os.path.expanduser("~/Documents"))
CARPETA = CARPETA / "Jarvis"
AZUL = (0x1F, 0x3A, 0x5F)  # títulos en azul oscuro, sobrio

def _destino(nombre, extension):
    """Nombre de archivo seguro y sin pisar otro: 'Informe flota (2).docx' si ya existe."""
    limpio = re.sub(r'[<>:"/\\|?*\n\r\t]', " ", nombre).strip(" .") or "Documento"
    CARPETA.mkdir(parents=True, exist_ok=True)
    ruta, n = CARPETA / f"{limpio[:80]}{extension}", 2
    while ruta.exists():
        ruta, n = CARPETA / f"{limpio[:80]} ({n}){extension}", n + 1
    return ruta

def _negritas(parrafo, texto):
    """'el **total** fue' → 'total' en negrita."""
    for i, trozo in enumerate(re.split(r"\*\*(.+?)\*\*", texto)):
        if trozo:
            parrafo.add_run(trozo).bold = i % 2 == 1

def _abrir(ruta):
    try:
        os.startfile(ruta)
    except OSError:
        pass  # quedó guardado; si no abre, el usuario lo busca en la carpeta

@skill("Crea un documento de Word (.docx) con formato y lo abre. Úsala cuando pida un informe, carta, "
       "acta, documento o resumen 'en Word'. El contenido va en texto simple: '# Título de sección', "
       "'## Subtítulo', '- viñeta', '1. lista numerada', '**negrita**' y tablas con filas '| a | b |'.",
       {"titulo": {"type": "string", "description": "Título del documento"},
        "contenido": {"type": "string", "description": "Texto del documento con el formato indicado"},
        "archivo": {"type": "string", "description": "Opcional: nombre del archivo, sin extensión"}},
       opcionales=("archivo",), aviso="Creando el documento de Word")
def crear_word(titulo, contenido, archivo=""):
    from docx import Document
    from docx.shared import Pt, RGBColor

    doc = Document()
    estilo = doc.styles["Normal"]
    estilo.font.name, estilo.font.size = "Calibri", Pt(11)
    t = doc.add_heading(titulo, level=0)
    for run in t.runs:
        run.font.color.rgb = RGBColor(*AZUL)
    fecha = doc.add_paragraph(f"{date.today():%d/%m/%Y}")
    fecha.runs[0].italic = True

    tabla = []
    def volcar_tabla():
        filas = [f for f in tabla if not re.fullmatch(r"\|?[\s:|-]+\|?", f)]  # sin la fila |---|---|
        if filas:
            celdas = [[c.strip() for c in f.strip("|").split("|")] for f in filas]
            ancho = max(len(c) for c in celdas)
            tb = doc.add_table(rows=len(celdas), cols=ancho, style="Light Grid Accent 1")
            for i, fila in enumerate(celdas):
                for j, valor in enumerate(fila):
                    tb.cell(i, j).text = valor.replace("**", "")
        tabla.clear()

    for linea in contenido.replace("\\n", "\n").splitlines():
        s = linea.strip()
        if s.startswith("|"):
            tabla.append(s)
            continue
        volcar_tabla()
        if not s:
            continue
        if m := re.match(r"(#{1,3})\s+(.*)", s):
            doc.add_heading(m[2], level=len(m[1]))
        elif m := re.match(r"[-*•]\s+(.*)", s):
            _negritas(doc.add_paragraph(style="List Bullet"), m[1])
        elif m := re.match(r"\d+[.)]\s+(.*)", s):
            _negritas(doc.add_paragraph(style="List Number"), m[1])
        else:
            _negritas(doc.add_paragraph(), s)
    volcar_tabla()

    ruta = _destino(archivo or titulo, ".docx")
    doc.save(ruta)
    _abrir(ruta)
    return f"Documento de Word creado y abierto: {ruta}"

@skill("Crea una presentación de PowerPoint (.pptx) y la abre. Úsala cuando pida diapositivas o una "
       "presentación. Cada diapositiva empieza con '## Título' y debajo sus viñetas '- punto' "
       "(máximo 6 por diapositiva, frases cortas).",
       {"titulo": {"type": "string", "description": "Título de la presentación (portada)"},
        "diapositivas": {"type": "string", "description": "Las diapositivas en el formato indicado"},
        "archivo": {"type": "string", "description": "Opcional: nombre del archivo, sin extensión"}},
       opcionales=("archivo",), aviso="Creando la presentación")
def crear_powerpoint(titulo, diapositivas, archivo=""):
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.util import Pt

    prs = Presentation()
    prs.slide_width, prs.slide_height = 12192000, 6858000  # 16:9
    portada = prs.slides.add_slide(prs.slide_layouts[0])
    portada.shapes.title.text = titulo
    portada.placeholders[1].text = f"{date.today():%d/%m/%Y}"

    hojas = []
    for linea in diapositivas.replace("\\n", "\n").splitlines():
        s = linea.strip()
        if m := re.match(r"#{1,3}\s+(.*)", s):
            hojas.append((m[1], []))
        elif s and hojas:
            hojas[-1][1].append(re.sub(r"^([-*•]|\d+[.)])\s+", "", s).replace("**", ""))
        elif s:
            hojas.append((s, []))  # sin '## ': la primera línea es el título
    if not hojas:
        return "Error: no encontré diapositivas. Cada una debe empezar con '## Título' y sus viñetas '- punto'."

    for nombre, puntos in hojas:
        hoja = prs.slides.add_slide(prs.slide_layouts[1])
        hoja.shapes.title.text = nombre
        hoja.shapes.title.text_frame.paragraphs[0].runs[0].font.color.rgb = RGBColor(*AZUL)
        cuerpo = hoja.placeholders[1].text_frame
        for i, punto in enumerate(puntos[:8]):
            p = cuerpo.paragraphs[0] if i == 0 else cuerpo.add_paragraph()
            p.text = punto
            p.font.size = Pt(22 if len(puntos) <= 5 else 18)

    ruta = _destino(archivo or titulo, ".pptx")
    prs.save(ruta)
    _abrir(ruta)
    return f"Presentación de {len(hojas) + 1} diapositivas creada y abierta: {ruta}"
