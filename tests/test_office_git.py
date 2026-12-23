"""Pruebas de las skills de Office (Word y PowerPoint) y de Git/GitHub. Ejecutar desde la carpeta de Jarvis:
    python -m unittest tests.test_office_git -v
Usan carpetas temporales y un "GitHub" local de mentira: no abren archivos ni suben nada a internet."""
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import skills
from skills.git.scripts import git as g
from skills.office.scripts import office

class Temporal(unittest.TestCase):
    def setUp(self):
        carpeta = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(carpeta.cleanup)
        self.dir = Path(carpeta.name)
        self.addCleanup(mock.patch.stopall)
        mock.patch.dict(skills.pregunta).start()

class Office(Temporal):
    def setUp(self):
        super().setUp()
        mock.patch.object(office, "CARPETA", self.dir).start()
        self.abrir = mock.patch.object(office, "_abrir").start()

    def test_word_con_titulos_viñetas_y_tabla(self):
        from docx import Document
        texto = ("# Resumen\nEl consumo total fue **1.250 galones**.\n- Vehículo ABC123\n- Vehículo XYZ789\n"
                 "## Detalle\n| Placa | Galones |\n|---|---|\n| ABC123 | 700 |\n| XYZ789 | 550 |")
        respuesta = office.crear_word("Informe de combustible", texto)
        ruta = self.dir / "Informe de combustible.docx"
        self.assertIn(str(ruta), respuesta)
        doc = Document(ruta)
        parrafos = [p.text for p in doc.paragraphs]
        self.assertIn("Resumen", parrafos)
        self.assertIn("Vehículo ABC123", parrafos)
        self.assertEqual(doc.tables[0].cell(1, 1).text, "700")
        negrita = [r.text for p in doc.paragraphs for r in p.runs if r.bold]
        self.assertIn("1.250 galones", negrita)
        self.abrir.assert_called_once()

    def test_no_pisa_un_archivo_existente(self):
        office.crear_word("Acta", "Hola")
        self.assertIn("Acta (2).docx", office.crear_word("Acta", "Hola"))

    def test_nombre_de_archivo_seguro(self):
        self.assertIn("Informe  octubre.docx", office.crear_word("Informe: octubre", "x"))

    def test_powerpoint(self):
        from pptx import Presentation
        texto = "## Consumo\n- Total: 1.250 galones\n- Meta: 1.300\n## Próximos pasos\n- Revisar ABC123"
        self.assertIn("3 diapositivas", office.crear_powerpoint("Indicadores de flota", texto))
        prs = Presentation(self.dir / "Indicadores de flota.pptx")
        self.assertEqual([s.shapes.title.text for s in prs.slides],
                         ["Indicadores de flota", "Consumo", "Próximos pasos"])


class Correo(unittest.TestCase):
    """Outlook simulado: correos con remitente, asunto, cuerpo y fecha."""

    def correo(self, quien, asunto, cuerpo, minutos=10, adjuntos=0):
        from datetime import datetime, timedelta
        return SimpleNamespace(SenderName=quien, Subject=asunto, Body=cuerpo, Class=43,
                               ReceivedTime=datetime.now() - timedelta(minutes=minutos),
                               Attachments=SimpleNamespace(Count=adjuntos))

    def bandeja(self, correos):
        class Items(list):
            Count = property(len)
            def Restrict(self, filtro):
                return Items(c for c in self if "UnRead" not in filtro or getattr(c, "UnRead", True))
            def Sort(self, *a):
                pass
        return SimpleNamespace(Items=Items(correos))

    def setUp(self):
        from skills.office.scripts import correo
        self.c = correo
        self.addCleanup(mock.patch.stopall)
        mock.patch.object(correo, "_formato_fecha", return_value="%d/%m/%Y %H:%M").start()

    def test_sin_leer(self):
        correos = [self.correo("Wesly Gonzalez", "Reporte de combustible",
                               "Hola, le comparto el reporte.\n\nDe: Paez\nEnviado: ayer", adjuntos=1)]
        with mock.patch.object(self.c, "_bandeja", return_value=self.bandeja(correos)):
            texto = self.c.correos_sin_leer()
        self.assertIn("1 correo(s) sin leer", texto)
        self.assertIn("Wesly Gonzalez · «Reporte de combustible» 📎1: Hola, le comparto el reporte.", texto)
        self.assertNotIn("Enviado: ayer", texto)  # el historial citado no se repite

    def test_buscar_uno_da_el_contenido(self):
        correos = [self.correo("Kevin Uribe", "Indicadores", "Adjunto los indicadores de compras."),
                   self.correo("Jaime Quintero", "Automatizaciones", "Revisemos el avance del bot el jueves.")]
        with mock.patch.object(self.c, "_bandeja", return_value=self.bandeja(correos)):
            texto = self.c.buscar_correos("jaime")
            self.assertIn("Revisemos el avance del bot el jueves.", texto)
            self.assertIn("No encontré", self.c.buscar_correos("factura"))
            self.assertIn("Error", self.c.buscar_correos("  "))

class Git(Temporal):
    def setUp(self):
        super().setUp()
        self.proyecto = self.dir / "proyecto"
        self.proyecto.mkdir()
        (self.proyecto / "app.py").write_text("print('hola')\n", encoding="utf-8")

    def test_iniciar_crea_gitignore_que_protege_datos(self):
        self.assertIn("Git listo", g.iniciar_git(str(self.proyecto)))
        self.assertIn("memoria.json", (self.proyecto / ".gitignore").read_text(encoding="utf-8"))
        self.assertIn("Rama: main", g.estado_git(str(self.proyecto)))

    def test_no_guarda_datos_privados_ni_contrasenas(self):
        g.iniciar_git(str(self.proyecto))
        (self.proyecto / ".gitignore").write_text("", encoding="utf-8")  # alguien borró las protecciones
        (self.proyecto / "memoria.json").write_text("[]", encoding="utf-8")
        (self.proyecto / "config.py").write_text("API_KEY = 'sk-abc123456789'\n", encoding="utf-8")
        respuesta = g.guardar_cambios_git(str(self.proyecto), "primera versión")
        self.assertIn("No guardé nada", respuesta)
        self.assertIn("memoria.json (datos privados)", respuesta)
        self.assertIn("config.py (parece tener una contraseña o llave)", respuesta)
        self.assertEqual(g._git(self.proyecto, "diff", "--cached", "--name-only"), "")  # nada quedó preparado

    def bare(self, nombre="github.git"):
        """Un "GitHub" local vacío (no se sube nada a internet)."""
        remoto = self.dir / nombre
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(remoto)], check=True)
        return remoto

    def log(self, remoto):
        return subprocess.run(["git", "-C", str(remoto), "log", "--oneline"], capture_output=True, text=True,
                              encoding="utf-8").stdout

    def test_carpeta_sin_git_a_un_repositorio_en_un_paso(self):
        """'Sube esta carpeta a este repositorio': inicia Git, guarda, conecta y sube, solo tras el sí."""
        remoto = self.bare()
        (self.proyecto / "datos").mkdir()
        (self.proyecto / "datos" / "memoria.json").write_text("[]", encoding="utf-8")  # lo deja fuera el .gitignore
        with mock.patch.object(g, "_visibilidad", return_value="pública"):
            self.assertIn("se le preguntó", g.subir_a_github(str(self.proyecto), str(remoto), "versión inicial"))
        pregunta = skills.pregunta_hecha()
        for paso in ["1. Empezar a usar Git", "2. Guardar 2 archivo(s) con el mensaje «versión inicial»",
                     f"3. Conectar la carpeta a {remoto}", "4. Subir la rama main", "es PÚBLICO"]:
            self.assertIn(paso, pregunta)
        self.assertNotIn("memoria.json", pregunta)
        self.assertFalse((self.proyecto / ".git").exists())  # antes del sí, la carpeta no se toca

        self.assertIn("No subí nada", skills.responder_pregunta("no"))
        self.assertFalse((self.proyecto / ".git").exists())

        with mock.patch.object(g, "_visibilidad", return_value=""):
            g.subir_a_github(str(self.proyecto), str(remoto), "versión inicial")
        skills.pregunta_hecha()
        self.assertIn("Listo, señor", skills.responder_pregunta("sí"))
        self.assertIn("versión inicial", self.log(remoto))
        subidos = subprocess.run(["git", "-C", str(remoto), "ls-tree", "-r", "--name-only", "main"],
                                 capture_output=True, text=True).stdout.split()
        self.assertEqual(sorted(subidos), [".gitignore", "app.py"])  # sin datos/
        self.assertIn("No hay nada nuevo", g.subir_a_github(str(self.proyecto)))

    def test_cambios_nuevos_se_guardan_y_suben(self):
        remoto = self.bare()
        with mock.patch.object(g, "_visibilidad", return_value=""):
            g.subir_a_github(str(self.proyecto), str(remoto))
            skills.pregunta_hecha()
            skills.responder_pregunta("sí")
            (self.proyecto / "app.py").write_text("print('hola, señor')\n", encoding="utf-8")
            g.subir_a_github(str(self.proyecto), mensaje="saludo formal")  # ya conectada: sin dirección
        pregunta = skills.pregunta_hecha()
        self.assertIn("Guardar 1 archivo(s) con el mensaje «saludo formal»", pregunta)
        self.assertNotIn("Conectar", pregunta)
        skills.responder_pregunta("sí")
        self.assertIn("saludo formal", self.log(remoto))

    def test_no_sube_contrasenas(self):
        (self.proyecto / "config.py").write_text("API_KEY = 'sk-abc123456789'\n", encoding="utf-8")
        respuesta = g.subir_a_github(str(self.proyecto), str(self.bare()))
        self.assertIn("config.py (parece tener una contraseña o llave)", respuesta)
        self.assertIsNone(skills.pregunta_hecha())  # ni siquiera pregunta

    def test_repositorio_con_archivos_explica_que_crearlo_vacio(self):
        remoto = self.bare()
        otro = self.dir / "otro"
        subprocess.run(["git", "clone", "-q", str(remoto), str(otro)], check=True, capture_output=True)
        (otro / "README.md").write_text("hola", encoding="utf-8")
        for args in (["add", "-A"], ["commit", "-q", "-m", "README"], ["push", "-q", "origin", "main"]):
            subprocess.run(["git", "-C", str(otro), *args], check=True, capture_output=True)
        with mock.patch.object(g, "_visibilidad", return_value=""):
            g.subir_a_github(str(self.proyecto), str(remoto))
        skills.pregunta_hecha()
        self.assertIn("crear el repositorio VACÍO", skills.responder_pregunta("sí"))

    def test_sin_direccion_la_pide(self):
        self.assertIn("Pídele al usuario la dirección", g.subir_a_github(str(self.proyecto)))
        self.assertIn("no es la dirección", g.subir_a_github(str(self.proyecto), "--upload-pack=calc"))

if __name__ == "__main__":
    unittest.main()
