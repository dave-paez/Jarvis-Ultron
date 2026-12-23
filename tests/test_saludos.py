"""Pruebas de saludos y llamados. Ejecutar desde la carpeta de Jarvis:
    python -m unittest tests.test_saludos -v
Simulan la hora del día, así que dan lo mismo a cualquier hora."""
import unittest
from datetime import datetime
from unittest import mock

from nucleo import saludos

CORRIGE = ("en realidad", "Si me permite la precisión")
DESPIERTO = [r for c, rs in saludos.LLAMADOS if "despierto" in c for r in rs]
COMO_ESTA = [r for c, rs in saludos.LLAMADOS if "como estas" in c for r in rs]


class RelojFalso(datetime):
    hora, minuto = 9, 15

    @classmethod
    def now(cls, tz=None):
        return datetime(2026, 10, 30, cls.hora, cls.minuto)


class Base(unittest.TestCase):
    hora = 9

    def setUp(self):
        RelojFalso.hora, RelojFalso.minuto = self.hora, 15
        parche = mock.patch.object(saludos, "datetime", RelojFalso)
        parche.start()
        self.addCleanup(parche.stop)

    def corrige(self, texto, saludo_correcto):
        r = saludos.responder_llamado(texto)
        self.assertIsNotNone(r, f"{texto!r} no obtuvo respuesta")
        self.assertTrue(any(c in r for c in CORRIGE), f"{texto!r} no corrigió la hora: {r!r}")
        self.assertIn(saludo_correcto, r)
        return r

    def saluda_normal(self, texto, saludo_correcto):
        r = saludos.responder_llamado(texto)
        self.assertIsNotNone(r, f"{texto!r} no obtuvo respuesta")
        self.assertFalse(any(c in r for c in CORRIGE), f"{texto!r} corrigió sin motivo: {r!r}")
        self.assertIn(saludo_correcto, r)

    def va_al_modelo(self, texto):
        self.assertIsNone(saludos.responder_llamado(texto), f"{texto!r} no debió responderse al instante")


class Manana(Base):  # 9:15 a. m.
    hora = 9

    def test_buenas_tardes_en_la_manana_se_corrige(self):
        for t in ["buenas tardes", "buenas tardes?", "¿Buenas tardes?", "Buenas tardes, Jarvis",
                  "buenas tardes jarvis!", "Jarvis, buenas tardes", "hola jarvis, buenas tardes",
                  "BUENAS TARDES SEÑOR", "buenas noches"]:
            with self.subTest(t):
                self.corrige(t, "Buenos días")

    def test_saludos_correctos_no_se_corrigen(self):
        for t in ["buenos días", "Buenos dias Jarvis", "buen día", "hola", "Hola, Jarvis", "buenas"]:
            with self.subTest(t):
                self.saluda_normal(t, "Buenos días")

    def test_saludo_equivocado_mas_llamado_responde_ambos(self):
        r = self.corrige("Jarvis, buenas tardes, ¿cómo estás?", "Buenos días")
        self.assertTrue(any(c in r for c in COMO_ESTA), r)
        r = self.corrige("buenas tardes, ¿estás despierto?", "Buenos días")
        self.assertTrue(any(c in r for c in DESPIERTO), r)

    def test_saludo_equivocado_mas_orden_el_codigo_corrige_y_el_modelo_recibe_la_orden(self):
        for t, orden in [("buenas tardes, ¿qué tengo hoy?", "qué tengo hoy?"),
                         ("Buenas noches, abre la calculadora", "abre la calculadora"),
                         ("¿Buenas tardes Jarvis, analiza flota_octubre.xlsx?", "Jarvis, analiza flota_octubre.xlsx?")]:
            with self.subTest(t):
                self.va_al_modelo(t)
                correccion, para_modelo = saludos.preparar_para_modelo(t)
                self.assertEqual(correccion, "Buenos días, en realidad, señor.")
                self.assertEqual(para_modelo, orden)

    def test_sin_saludo_equivocado_el_mensaje_llega_intacto(self):
        for t in ["hola, abre Chrome", "buenos días, ¿qué tengo hoy?", "Gracias, ahora abre Chrome",
                  "abre la calculadora", "¿Va a llover esta tarde?", "llegaré tarde a la reunión"]:
            with self.subTest(t):
                self.va_al_modelo(t)
                self.assertEqual(saludos.preparar_para_modelo(t), ("", t))

    def test_llamados_sin_saludo(self):
        for t, esperadas in [("¿Estás despierto?", DESPIERTO), ("Jarvis, ¿aún estás despierto?", DESPIERTO),
                             ("jarvis estas en casa?", DESPIERTO),  # caso real 23/11: iba al modelo (minutos)
                             ("¿Hay alguien ahí?", DESPIERTO), ("¿Cómo estás?", COMO_ESTA)]:
            with self.subTest(t):
                self.assertIn(saludos.responder_llamado(t), esperadas)


class Tarde(Base):  # 3:15 p. m.
    hora = 15

    def test_buenas_tardes_en_la_tarde_es_normal(self):
        for t in ["buenas tardes", "buenas tardes?", "¿Buenas tardes?", "hola jarvis, buenas tardes"]:
            with self.subTest(t):
                self.saluda_normal(t, "Buenas tardes")

    def test_buenos_dias_en_la_tarde_se_corrige(self):
        for t in ["buenos días", "buen día", "buenas noches"]:
            with self.subTest(t):
                self.corrige(t, "Buenas tardes")

    def test_buenas_tardes_mas_como_estas(self):
        r = saludos.responder_llamado("Buenas tardes, ¿cómo estás?")
        self.assertTrue(r.startswith("Buenas tardes, señor."), r)
        self.assertTrue(any(c in r for c in COMO_ESTA), r)


class Noche(Base):  # 9:15 p. m.
    hora = 21

    def test_buenas_tardes_en_la_noche_se_corrige(self):
        for t in ["buenas tardes", "buenos días"]:
            with self.subTest(t):
                self.corrige(t, "Buenas noches")

    def test_buenas_noches_es_normal(self):
        self.saluda_normal("buenas noches", "Buenas noches")


class Limites(unittest.TestCase):
    def test_cambios_de_momento(self):
        casos = [(4, 59, "noche"), (5, 0, "mañana"), (11, 59, "mañana"), (12, 0, "tarde"),
                 (18, 59, "tarde"), (19, 0, "noche"), (23, 59, "noche")]
        for hora, minuto, esperado in casos:
            with self.subTest(f"{hora}:{minuto:02d}"), mock.patch.object(saludos, "datetime", RelojFalso):
                RelojFalso.hora, RelojFalso.minuto = hora, minuto
                self.assertEqual(saludos._momento(), esperado)


if __name__ == "__main__":
    unittest.main()
