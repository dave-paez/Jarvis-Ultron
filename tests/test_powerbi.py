"""Pruebas de la skill de Power BI. Ejecutar desde la carpeta de Jarvis:
    python -m unittest tests.test_powerbi -v
Usan un proyecto .pbip y un .pbix de mentira en una carpeta temporal: no abren Power BI ni tocan reportes reales."""
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import skills
from skills.powerbi.scripts import archivos, powerbi

TABLA_MEDIDAS = """table 'medidas Flota'
\tlineageTag: 111

\tmeasure 'Costo total' = SUM ( Costos[Valor] )
\t\tformatString: \\$ #,0
\t\tdisplayFolder: Costos
\t\tlineageTag: 222

\tmeasure CPK =
\t\t\tVAR _km = SUM ( Km[Recorridos] )
\t\t\tRETURN DIVIDE ( [Costo total], _km )
\t\tformatString: #,0.00
\t\tlineageTag: 333

\t\textendedProperty Plantilla =
\t\t\t\t{ "version": 0 }

\tcolumn Valor
\t\tisHidden
\t\tsourceColumn: [Valor]
"""
TABLA_COSTOS = "table Costos\n\tlineageTag: 444\n\n\tcolumn Valor\n\t\tdataType: double\n\n\tcolumn Placa\n\t\tdataType: string\n"
RELACIONES = "relationship abc\n\tfromColumn: Costos.Placa\n\ttoColumn: 'Maestro Equipos'.PLACA\n"

class Proyecto(unittest.TestCase):
    def setUp(self):
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.dir = Path(carpeta.name)
        self.pbip = self.dir / "Flota.pbip"
        self.pbip.write_text("{}", encoding="utf-8")
        tablas = self.dir / "Flota.SemanticModel" / "definition" / "tables"
        tablas.mkdir(parents=True)
        (tablas / "medidas Flota.tmdl").write_text(TABLA_MEDIDAS, encoding="utf-8")
        (tablas / "Costos.tmdl").write_text(TABLA_COSTOS, encoding="utf-8")
        (tablas.parent / "relationships.tmdl").write_text(RELACIONES, encoding="utf-8")
        paginas = self.dir / "Flota.Report" / "definition" / "pages"
        visual = paginas / "p1" / "visuals" / "v1"
        visual.mkdir(parents=True)
        (paginas / "pages.json").write_text(json.dumps({"pageOrder": ["p1"]}), encoding="utf-8")
        (paginas / "p1" / "page.json").write_text(json.dumps({"displayName": "Costos"}), encoding="utf-8")
        (visual / "visual.json").write_text(json.dumps({"visual": {
            "visualType": "clusteredBarChart",
            "query": {"queryState": {"Category": {"projections": [{"queryRef": "Costos.Placa"}]},
                                     "Y": {"projections": [{"queryRef": "medidas Flota.Costo total"}]}}},
            "visualContainerObjects": {"title": [{"properties": {"text": {"expr": {"Literal": {"Value": "'Costo por placa'"}}}}}]}}}),
            encoding="utf-8")
        self.addCleanup(mock.patch.stopall)
        mock.patch.object(powerbi.vivo, "abiertos", return_value=[]).start()
        mock.patch.dict(skills.pregunta).start()

    def test_lee_medidas_de_una_y_varias_lineas(self):
        m = archivos.modelo(self.pbip)
        medidas = {md["nombre"]: md for t in m["tablas"] for md in t["medidas"]}
        self.assertEqual(medidas["Costo total"]["dax"], "SUM ( Costos[Valor] )")
        self.assertEqual(medidas["Costo total"]["formato"], "\\$ #,0")
        self.assertEqual(medidas["CPK"]["dax"], "VAR _km = SUM ( Km[Recorridos] )\nRETURN DIVIDE ( [Costo total], _km )")
        self.assertNotIn("version", medidas["CPK"]["dax"])  # el JSON de extendedProperty no es DAX
        self.assertEqual(m["relaciones"][0], {"desde": "Costos[Placa]", "hacia": "Maestro Equipos[PLACA]", "activa": True})

    def test_estructura(self):
        texto = powerbi.estructura_powerbi(str(self.pbip))
        self.assertIn("Página «Costos»", texto)
        self.assertIn("barras «Costo por placa»: Costos.Placa, medidas Flota.Costo total", texto)
        self.assertIn("2 tablas, 2 medidas, 1 relaciones", texto)

    def test_crear_medida_solo_con_el_si_y_con_respaldo(self):
        powerbi.crear_medida_powerbi(str(self.pbip), "medidas Flota", "Galones",
                                     "Galones = SUM ( Combustible[Galones] )", "#,0")
        pregunta = skills.pregunta_hecha()
        self.assertIn("Voy a CREAR la medida «Galones»", pregunta)
        self.assertNotIn("Galones", self.tmdl())  # todavía no se escribió
        self.assertIn("Listo, señor", skills.responder_pregunta("sí"))
        m = {md["nombre"]: md for t in archivos.modelo(self.pbip)["tablas"] for md in t["medidas"]}
        self.assertEqual(m["Galones"]["dax"], "SUM ( Combustible[Galones] )")  # sin el "Galones =" que puso el modelo
        self.assertEqual(m["CPK"]["dax"].splitlines()[0], "VAR _km = SUM ( Km[Recorridos] )")  # lo demás intacto
        self.assertEqual(len(list((self.dir / ".jarvis-respaldos").glob("*.tmdl"))), 1)

    def test_corregir_medida_conserva_propiedades(self):
        powerbi.crear_medida_powerbi(str(self.pbip), "medidas Flota", "CPK",
                                     "VAR _km = SUM ( Km[Recorridos] )\nRETURN DIVIDE ( [Costo total], _km, 0 )")
        self.assertIn("CORREGIR la medida existente", skills.pregunta_hecha())
        skills.responder_pregunta("sí")
        texto = self.tmdl()
        self.assertIn("DIVIDE ( [Costo total], _km, 0 )", texto)
        self.assertEqual(texto.count("measure CPK"), 1)
        self.assertIn("lineageTag: 333", texto)
        self.assertIn("formatString: #,0.00", texto)  # sin formato nuevo: se conserva el anterior
        self.assertIn("SUM ( Costos[Valor] )", texto)

    def test_no_escribe_en_pbix_ni_en_tablas_que_no_existen(self):
        pbix = self.dir / "Viejo.pbix"
        with zipfile.ZipFile(pbix, "w") as z:
            z.writestr("Report/Layout", json.dumps({"sections": []}).encode("utf-16-le"))
        self.assertIn("Solo puedo escribir medidas en proyectos .pbip", powerbi.crear_medida_powerbi(str(pbix), "x", "y", "1"))
        self.assertIn("no existe la tabla", powerbi.crear_medida_powerbi(str(self.pbip), "Inventada", "y", "1"))

    def test_consultar_abre_el_reporte_si_esta_cerrado(self):
        with mock.patch.object(powerbi, "_abrir_y_esperar", return_value=None) as abrir:
            self.assertIn("no terminó de cargar", powerbi.consultar_powerbi("[Costo total]", str(self.pbip)))
        abrir.assert_called_once_with(self.pbip)

    def test_consultar_arma_la_consulta_y_formatea(self):
        with mock.patch.object(powerbi, "_resolver", return_value=(self.pbip, 5555)), \
                mock.patch.object(powerbi.vivo, "consultar", return_value={
                    "columnas": ["Costos[Placa]", "[Costo]"], "filas": [["ABC123", 1250000.5]], "total": 1}) as c:
            texto = powerbi.consultar_powerbi("[Costo total]")
        self.assertEqual(c.call_args[0][1], 'EVALUATE ROW("Resultado", [Costo total])')
        self.assertIn("ABC123 | 1.250.000,50", texto)

    def test_documentar(self):
        from docx import Document
        from skills.office.scripts import office
        with mock.patch.object(office, "CARPETA", self.dir), mock.patch.object(office, "_abrir"):
            texto = powerbi.documentar_powerbi(str(self.pbip))
        self.assertIn("1 páginas, 2 medidas", texto)
        doc = Document(self.dir / "Documentación Flota.docx")
        cuerpo = "\n".join(p.text for p in doc.paragraphs)
        self.assertIn("RETURN DIVIDE ( [Costo total], _km )", cuerpo)

    def test_modelo_en_vivo_con_una_sola_llamada(self):
        """Las 4 consultas del modelo van en UNA ejecución de PowerShell (antes eran 4, de 1,5 a 3 s cada una)."""
        import json as js
        from skills.powerbi.scripts import vivo
        respuesta = [{"columnas": ["[ID]", "[Name]", "[IsHidden]"], "filas": [1, "Costos", False], "total": 1},
                     {"columnas": ["[ID]", "[TableID]", "[ExplicitName]", "[Type]"], "filas": [[10, 1, "Placa", 1]], "total": 1},
                     {"columnas": ["c"] * 7, "filas": [[1, "Costo total", "SUM(Costos[Valor])", "#,0", 1, None, ""]], "total": 1},
                     {"columnas": ["[FromColumnID]", "[ToColumnID]", "[IsActive]"], "filas": [], "total": 0}]
        salida = mock.Mock(stdout=js.dumps(respuesta), stderr="")
        with mock.patch.object(vivo, "ruta_dll", return_value="x.dll"), \
                mock.patch.object(vivo.subprocess, "run", return_value=salida) as run:
            m = vivo.modelo(5555)
        run.assert_called_once()
        self.assertEqual(len(js.loads(run.call_args.kwargs["env"]["JARVIS_CONSULTAS"])), 4)
        self.assertEqual(m["tablas"][0]["nombre"], "Costos")  # la fila única que PowerShell aplanó se rearma
        self.assertEqual(m["tablas"][0]["columnas"], ["Placa"])
        self.assertEqual(m["tablas"][0]["medidas"][0]["dax"], "SUM(Costos[Valor])")

    def test_error_de_una_consulta_en_vivo(self):
        from skills.powerbi.scripts import vivo
        salida = mock.Mock(stdout='[{"error":"The value for \'X\' cannot be determined"}]', stderr="")
        with mock.patch.object(vivo, "ruta_dll", return_value="x.dll"), \
                mock.patch.object(vivo.subprocess, "run", return_value=salida):
            with self.assertRaisesRegex(RuntimeError, "cannot be determined"):
                vivo.consultar(5555, 'EVALUATE ROW("x", [X])')

    def tmdl(self):
        return (self.dir / "Flota.SemanticModel" / "definition" / "tables" / "medidas Flota.tmdl").read_text(encoding="utf-8")

if __name__ == "__main__":
    unittest.main()
