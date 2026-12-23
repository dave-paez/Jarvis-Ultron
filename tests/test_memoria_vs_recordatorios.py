"""Memoria vs. recordatorios: lo decide la palabra del usuario. Ejecutar desde la carpeta de Jarvis:
    python -m unittest tests.test_memoria_vs_recordatorios -v
Regla: "recuérdame" (exactamente) → recordatorio. "Recuerda", "acuérdate", "ten en cuenta"… → memoria."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import skills
from nucleo import brain, personalidad

MEMORIA = ["recuerda que mi cumpleaños es el 26 de septiembre", "Jarvis, acuérdate de que mi jefe es Diego",
           "ten en cuenta que los viernes salgo a las 4", "tenga en cuenta que no tomo café",
           "toma nota: la placa ABC123 es la mía", "no olvides que estudio los martes", "recuerde que me llamo Dave"]
RECORDATORIO = ["recuérdame a las 3 enviar el informe", "Jarvis, recuerdame mañana llamar al taller",
                "en 20 minutos recuérdame revisar el correo", "Jarvis, recuérdeme a las 5 la clase",
                "recuerdeme mañana el pico y placa"]

class PorPalabras(unittest.TestCase):
    def decide(self, texto, herramienta):
        with mock.patch.dict(skills.usuario, {"texto": texto}):
            return skills.herramienta_equivocada(herramienta)

    def test_palabras_de_memoria_no_crean_recordatorios(self):
        for texto in MEMORIA:
            with self.subTest(texto):
                self.assertIn("usa recordar", self.decide(texto, "crear_recordatorio").replace("Guárdalo con recordar", "usa recordar"))
                self.assertIsNone(self.decide(texto, "recordar"))

    def test_recuerdame_no_va_a_la_memoria(self):
        for texto in RECORDATORIO:
            with self.subTest(texto):
                self.assertIn("usa crear_recordatorio", self.decide(texto, "recordar"))
                self.assertIsNone(self.decide(texto, "crear_recordatorio"))

    def test_sin_recuerdame_no_hay_recordatorio(self):
        """Antes también los creaban 'avísame', 'alarma' o 'recordarme'."""
        for texto in ["avísame a las 3 del informe", "ponme una alarma a las 5", "puedes recordarme lo del taller"]:
            with self.subTest(texto):
                self.assertIn("solo se crean cuando el usuario dice 'recuérdame'", self.decide(texto, "crear_recordatorio"))

    def test_otras_herramientas_no_se_afectan(self):
        self.assertIsNone(self.decide("recuerda que mi jefe es Diego", "ver_agenda"))
        self.assertIsNone(self.decide("mi nombre es Dave", "recordar"))  # dato personal sin palabra clave: memoria

    def test_las_pistas_no_se_cruzan(self):
        self.assertIn("memoria", skills.pista("recuerda que mi jefe es Diego"))
        self.assertNotIn("recordatorios", skills.pista("recuerda que mi jefe es Diego"))
        self.assertIn("recordatorios", skills.pista("recuérdame a las 3 el informe"))
        self.assertNotIn("skill memoria", skills.pista("recuérdame a las 3 el informe"))

def _respuesta(texto="", llamadas=()):
    tool_calls = [SimpleNamespace(function=SimpleNamespace(name=n, arguments=a)) for n, a in llamadas]
    return SimpleNamespace(message=SimpleNamespace(content=texto, tool_calls=tool_calls or None))

class EnJarvis(unittest.TestCase):
    """El modelo se equivoca de herramienta: el código no la ejecuta y le dice cuál era."""

    def setUp(self):
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.addCleanup(mock.patch.stopall)
        for parche in (mock.patch.object(brain, "CONVERSACION", Path(carpeta.name) / "c.json"),
                       mock.patch.object(brain, "conversacion", []), mock.patch.object(brain, "recientes", []),
                       mock.patch.object(brain, "aviso", lambda m: None), mock.patch.object(brain, "registrar"),
                       mock.patch.object(brain, "cargar_memoria", return_value=[]),
                       mock.patch.object(personalidad, "_reunion_en_curso", lambda ahora: None),
                       mock.patch.dict(skills.usuario, {"texto": ""}), mock.patch.dict(skills.pregunta)):
            parche.start()
        self.chat = mock.patch.object(brain.cliente, "chat").start()
        self.recordar = mock.Mock(return_value="Guardado en memoria")
        self.crear = mock.Mock(return_value="Recordatorio anotado")
        mock.patch.dict(skills.SKILLS["recordar"], {"fn": self.recordar}).start()
        mock.patch.dict(skills.SKILLS["crear_recordatorio"], {"fn": self.crear}).start()

    def test_recuerda_con_hora_va_a_memoria_aunque_el_modelo_quiera_recordatorio(self):
        self.chat.side_effect = [
            _respuesta(llamadas=[("crear_recordatorio", {"que": "médico", "hora": "9", "dia": "mañana"})]),
            _respuesta(llamadas=[("recordar", {"dato": "Mañana tiene cita médica a las 9"})]),
            _respuesta("Anotado en mi memoria, señor.")]
        brain.pensar("recuerda que mañana tengo médico a las 9")
        self.crear.assert_not_called()
        self.recordar.assert_called_once()
        aviso_al_modelo = self.chat.call_args_list[1].kwargs["messages"][-1]["content"]
        self.assertIn("Guárdalo con recordar", aviso_al_modelo)

    def test_recuerdame_va_a_recordatorio_aunque_el_modelo_quiera_memoria(self):
        self.chat.side_effect = [
            _respuesta(llamadas=[("recordar", {"dato": "Debe enviar el informe a las 3"})]),
            _respuesta(llamadas=[("crear_recordatorio", {"que": "enviar el informe", "hora": "3 pm"})]),
            _respuesta("Listo, señor: a las 15:00.")]
        brain.pensar("recuérdame a las 3 enviar el informe")
        self.recordar.assert_not_called()
        self.crear.assert_called_once()

if __name__ == "__main__":
    unittest.main()
