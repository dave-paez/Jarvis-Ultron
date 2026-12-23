"""Pruebas de la personalidad: Jarvis elige solo el tono (serio, normal o sarcástico) según el contexto.
Ejecutar desde la carpeta de Jarvis:  python -m unittest tests.test_personalidad -v
No abren Outlook: la reunión en curso se simula."""
import unittest
from datetime import datetime
from unittest import mock

from nucleo import personalidad as p

MIERCOLES_10AM = datetime(2026, 11, 4, 10, 0)
MIERCOLES_9PM = datetime(2026, 11, 4, 21, 0)
SABADO_11AM = datetime(2026, 11, 7, 11, 0)

class Tono(unittest.TestCase):
    def setUp(self):
        self.reunion = None
        parche = mock.patch.object(p, "_reunion_en_curso", lambda ahora: self.reunion)
        parche.start()
        self.addCleanup(parche.stop)

    def test_segun_el_contexto(self):
        casos = [("¿qué tengo en la agenda?", MIERCOLES_10AM, "normal"),
                 ("URGENTE necesito el informe", MIERCOLES_10AM, "serio"),
                 ("ayúdame que no funciona el Excel", MIERCOLES_10AM, "serio"),
                 ("NECESITO EL ARCHIVO DE FLOTA", MIERCOLES_10AM, "serio"),
                 ("jajaja qué más Jarvis", MIERCOLES_10AM, "sarcastico"),
                 ("¿cómo estás?", MIERCOLES_10AM, "sarcastico"),
                 ("¿qué tengo en la agenda?", MIERCOLES_9PM, "sarcastico"),
                 ("¿qué tengo en la agenda?", SABADO_11AM, "sarcastico"),
                 ("urgente, ¿qué tengo mañana?", MIERCOLES_9PM, "serio")]  # el afán gana al horario
        for texto, ahora, esperado in casos:
            with self.subTest(texto=texto, ahora=ahora):
                self.assertEqual(p.tono_para(texto, ahora)[0], esperado)

    def test_en_reunion_siempre_serio(self):
        self.reunion = "Comité de flota"
        self.assertEqual(p.tono_para("jajaja qué más", MIERCOLES_10AM),
                         ("serio", "está en la reunión «Comité de flota»"))

    def test_la_nota_va_en_cada_mensaje(self):
        self.assertTrue(p.nota("hola").startswith("\n[Tono: "))

    def test_no_hay_modos_que_cambiar(self):
        """El usuario decidió que Jarvis elija solo: "modo serio" no es un comando."""
        self.assertFalse(hasattr(p, "cambiar_si_lo_pide"))

    def test_las_instrucciones_no_cambian_con_el_tono(self):
        """Si cambiaran, Ollama tendría que releerlas en cada mensaje (~1 min más en CPU)."""
        antes = p.instrucciones()
        p.nota("URGENTE")
        p.nota("jaja")
        self.assertEqual(p.instrucciones(), antes)

    def test_los_mensajes_a_otros_siempre_formales(self):
        self.assertIn("OTRAS personas", p.instrucciones())

class Limpiar(unittest.TestCase):
    def setUp(self):
        parche = mock.patch.object(p, "_reunion_en_curso", lambda ahora: None)
        parche.start()
        self.addCleanup(parche.stop)

    def test_borra_la_nota_si_el_modelo_la_repite(self):
        """Casos reales del modelo: repetía la nota y hasta la hora con el mensaje del usuario."""
        p.nota("hola")
        self.assertEqual(p.limpiar("[Tono: sarcástico]  \nSeñor, todo va de maravilla."),
                         "Señor, todo va de maravilla.")
        self.assertEqual(p.limpiar("[Wednesday 04/11/2026 16:06] URGENTE necesito el resumen ya  \n"
                                   "[Tono: serio]  \n\nEnseguida, señor."), "Enseguida, señor.")
        self.assertEqual(p.limpiar("Hay [3] archivos, señor."), "Hay [3] archivos, señor.")

    def test_en_tono_serio_quita_la_coletilla_ironica(self):
        """Caso real: con 'URGENTE' dio la agenda y cerró con una broma."""
        p.nota("URGENTE dime qué tengo en la agenda hoy")
        self.assertEqual(p.limpiar('Señor, hoy tiene "Seguimiento Automatizaciones" a las 08:00. ¿Ha pensado en '
                                   "que podría haber algo más importante que hacer que asistir a reuniones?"),
                         'Señor, hoy tiene "Seguimiento Automatizaciones" a las 08:00.')
        self.assertEqual(p.limpiar("Listo, señor. ¿Desea que lo envíe?"), "Listo, señor. ¿Desea que lo envíe?")

    def test_en_tono_sarcastico_no_toca_la_ironia(self):
        p.nota("jajaja qué más")
        texto = "Todo en orden, señor. ¿Acaso esperaba otra cosa de mí?"
        self.assertEqual(p.limpiar(texto), texto)

if __name__ == "__main__":
    unittest.main()
