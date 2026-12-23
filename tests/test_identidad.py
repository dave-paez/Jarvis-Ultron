"""Pruebas del cambio de asistente (Jarvis ↔ Ultron). Ejecutar desde la carpeta de Jarvis:
    python -m unittest tests.test_identidad -v"""
import unittest
from pathlib import Path
from unittest import mock

import skills
from nucleo import identidad, saludos
from skills import sin_tildes

RAIZ = Path(__file__).parents[1]

def _ultron():
    return mock.patch.dict("os.environ", {"JARVIS_IDENTIDAD": "ultron"})

class Ultron(unittest.TestCase):
    def test_adaptar_no_toca_mensajes_para_companeros(self):
        texto = ('Este es el mensaje para Paola por Teams:\n\n"Buenos días, Paola. Reciba una cordial despedida de '
                 'parte del señor Paez. Att: ULTRON"\n\n¿Desea que lo envíe, señor?')
        with _ultron():
            adaptado = identidad.adaptar(texto)
        self.assertIn("¿Desea que lo envíe, humano?", adaptado)
        self.assertIn('"Buenos días, Paola. Reciba una cordial despedida de parte del señor Paez. Att: ULTRON"', adaptado)
        self.assertEqual(identidad.adaptar(texto), texto)  # con Jarvis no cambia nada
        with _ultron():
            self.assertEqual(identidad.adaptar("Un placer, señor. Jarvis a su servicio."), "Un placer, humano. Ultron a su servicio.")
            aviso = "Protocolo ULTRON en línea. J.A.R.V.I.S. ha sido desactivado, humano."  # lo que dice "modo Ultron"
            self.assertEqual(identidad.adaptar(aviso), aviso)
            self.assertEqual(identidad.adaptar("Instructivo de J.A.R.V.I.S. y JARVIS"), "Instructivo de ULTRON y ULTRON")

    def test_pantalla_roja_y_con_su_nombre(self):
        html = (RAIZ / "web" / "index.html").read_text(encoding="utf-8")
        with _ultron():
            pagina = identidad.pagina(html)
        self.assertIn("<title>ULTRON</title>", pagina)
        self.assertNotIn("J.A.R.V.I.S.", pagina)
        self.assertNotIn("Jarvis", pagina)
        self.assertNotIn("0, 212, 255", pagina)  # sin el cian de Jarvis
        self.assertIn("255, 45, 45", pagina)
        self.assertEqual(identidad.pagina(html), html)  # Jarvis: la página tal cual

    def test_habla_como_ultron(self):
        with _ultron():
            self.assertIn(saludos.responder_llamado("Ultron, ¿estás en casa?"), saludos.LLAMADOS_ULTRON[0])
            self.assertIn(saludos.saludo(), saludos.GENERALES_ULTRON + sum(saludos.POR_HORA_ULTRON.values(), []))
        for frases in [saludos.GENERALES_ULTRON, *saludos.LLAMADOS_ULTRON]:
            for f in frases:
                with self.subTest(f=f):
                    self.assertNotIn("señor", f.lower())  # Ultron dice "humano"

    def test_el_nombre_no_rompe_el_si_ni_los_atajos(self):
        with mock.patch.dict(skills.pregunta, {"texto": "x", "si": lambda: "enviado", "no": lambda: "no",
                                               "hasta": 9e12, "nueva": False}):
            self.assertEqual(skills.responder_pregunta("sí, Ultron"), "enviado")
        activa = lambda f: [n for n, s in skills.SKILLS.items() if s["siempre_que"] and s["siempre_que"].search(sin_tildes(f))]
        self.assertIn("instructivo", activa("Ultron, ayuda"))
        self.assertIn("poner_cancion_elegida", activa("Ultron, pon la 2"))
        self.assertIn("responder_quiz", activa("Ultron, la b"))
        self.assertEqual(activa("modo Jarvis"), ["cambiar_asistente"])

    def test_cambiar_de_asistente_se_guarda(self):
        import tempfile
        with mock.patch.object(identidad, "ARCHIVO", Path(tempfile.mkdtemp()) / "identidad.json"), \
                mock.patch.dict("os.environ", {"JARVIS_IDENTIDAD": ""}), \
                mock.patch.dict(skills.usuario, {"texto": "modo Jarvis"}), \
                mock.patch("skills.sistema.scripts.modo.responder_directo"), \
                mock.patch("nucleo.brain.cambiar_asistente") as en_vivo:
            from skills.sistema.scripts import modo
            self.assertEqual(identidad.activa(), "ultron")  # sin elegir nada: Ultron (lo eligió el usuario)
            self.assertIn("J.A.R.V.I.S. de vuelta en línea", modo.cambiar_asistente())
            self.assertEqual(identidad.activa(), "jarvis")
            en_vivo.assert_called_once()  # el historial y las instrucciones del modelo cambian sin reabrir

    def test_en_vivo_cambian_instrucciones_tono_y_firma(self):
        from nucleo import brain, personalidad
        from skills.mensajes.scripts import mensajes
        self.assertIn("Eres JARVIS", brain._sistema())
        self.assertEqual(mensajes.firma(), "Att: J.A.R.V.I.S.")
        with _ultron():
            self.assertIn("Eres ULTRON", brain._sistema())
            self.assertIn("AMENAZANTE", personalidad.instrucciones())
            self.assertEqual(mensajes.firma(), "Att: ULTRON")
            self.assertTrue(str(brain._archivo_conversacion()).endswith("conversacion-ultron.json"))

if __name__ == "__main__":
    unittest.main()
