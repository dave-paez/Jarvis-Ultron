"""Pruebas de recordatorios y del resumen del día. Ejecutar desde la carpeta de Jarvis:
    python -m unittest tests.test_recordatorios -v
No muestran notificaciones ni abren Outlook o Teams: esas partes se simulan."""
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

import skills
from skills.recordatorios.scripts import recordatorios as r
from skills.resumen.scripts import resumen

MIERCOLES_11AM = datetime(2026, 11, 4, 11, 0)

class Horas(unittest.TestCase):
    def test_como_lo_dice_el_usuario(self):
        casos = [("15:00", "hoy", "04/11 15:00"), ("3 pm", "hoy", "04/11 15:00"), ("a las 3", "", "04/11 15:00"),
                 ("en 20 minutos", "", "04/11 11:20"), ("en una hora", "", "04/11 12:00"),
                 ("en hora y media", "", "04/11 12:30"), ("en una hora y media", "", "04/11 12:30"),
                 ("en media hora", "", "04/11 11:30"), ("dentro de 10 minutos", "", "04/11 11:10"),
                 ("9:00", "mañana", "05/11 09:00"), ("8", "viernes", "06/11 08:00"),
                 ("9", "miércoles", "11/11 09:00")]  # miércoles a las 9, dicho un miércoles a las 11 → el próximo
        for hora, dia, esperado in casos:
            with self.subTest(hora=hora, dia=dia):
                self.assertEqual(f"{r.cuando(hora, dia, ahora=MIERCOLES_11AM):%d/%m %H:%M}", esperado)

class Recordatorios(unittest.TestCase):
    def setUp(self):
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.avisos = []
        for parche in (mock.patch.object(r, "ARCHIVO", Path(carpeta.name) / "r.json"),
                       mock.patch.object(r, "notificar"),
                       mock.patch.object(r, "hablar"),
                       mock.patch.object(r, "avisar", self.avisos.append)):
            parche.start()
        self.addCleanup(mock.patch.stopall)

    def test_crear_ver_y_borrar(self):
        self.assertIn("anotado", r.crear_recordatorio("enviar el informe de flota", "en 30 minutos"))
        r.crear_recordatorio("llamar al taller", "en 2 horas")
        lista = r.ver_recordatorios()
        self.assertIn("2 recordatorios", lista)
        self.assertLess(lista.index("enviar el informe"), lista.index("llamar al taller"))  # en orden
        self.assertIn("Borrados", r.borrar_recordatorio("taller"))
        self.assertNotIn("taller", r.ver_recordatorios())
        r.borrar_recordatorio("todos")
        self.assertEqual(r.ver_recordatorios(), "No tiene recordatorios pendientes.")

    def test_no_anota_una_hora_que_ya_paso(self):
        hace_rato = (datetime.now() - timedelta(hours=1)).strftime("%H:%M")
        self.assertIn("ya pasó", r.crear_recordatorio("x", hace_rato, "hoy"))
        self.assertEqual(r.pendientes(), [])

    def test_avisa_a_la_hora_una_sola_vez(self):
        r.crear_recordatorio("enviar el informe", "en 10 minutos")
        self.assertEqual(r.revisar(), [])  # todavía no
        mas_tarde = datetime.now() + timedelta(minutes=11)
        self.assertEqual(r.revisar(mas_tarde), ["⏰ Señor, le recuerdo: enviar el informe."])
        r.notificar.assert_called_once()
        r.hablar.assert_called_once_with("⏰ Señor, le recuerdo: enviar el informe.")
        self.assertEqual(self.avisos, ["⏰ Señor, le recuerdo: enviar el informe."])
        self.assertEqual(r.revisar(mas_tarde + timedelta(minutes=1)), [])  # no se repite
        self.assertEqual(r._cargar(), [])  # y ya sonó: se borró del archivo

    def test_si_jarvis_estaba_cerrado_avisa_al_abrir_y_dice_para_cuando_era(self):
        r.crear_recordatorio("llamar al taller", "en 10 minutos")
        textos = r.revisar(datetime.now() + timedelta(hours=2))
        self.assertIn("Era para hoy a las", textos[0])

class Voz(unittest.TestCase):
    def test_no_lee_emojis_ni_parentesis(self):
        from skills.recordatorios.scripts.hablar import para_decir
        self.assertEqual(para_decir("⏰ Señor, le recuerdo: clases. (Era para hoy a las 17:00.)"),
                         "Señor, le recuerdo: clases. Era para hoy a las 17:00.")

class ResumenDelDia(unittest.TestCase):
    def _resumen(self, invitaciones=None):
        """El resumen sin Outlook ni internet: todo simulado."""
        with mock.patch.object(resumen, "_agenda", return_value="Le queda 1 reunión hoy:\n- 16:00-17:00: Indicadores"), \
                mock.patch.object(resumen, "_clima", return_value="En Medellín hay 22° y está nublado."), \
                mock.patch.object(resumen, "_teams", return_value="En Teams está al día."), \
                mock.patch.object(resumen, "_recordatorios", return_value="Recordatorios de hoy:\n- 15:00: informe"), \
                mock.patch.object(resumen, "_noticias", return_value="Noticias del sector que más pesan:\n- paro"), \
                mock.patch.object(resumen, "_fechas", return_value=""), \
                mock.patch.object(resumen, "_aprender", return_value="🇺🇸 Palabra del día: **deadline**"), \
                mock.patch("skills.agenda.scripts.agenda._pendientes", return_value=invitaciones or []), \
                mock.patch.dict(skills.pregunta, {"texto": None, "si": None, "no": None, "hasta": 0, "nueva": False}), \
                mock.patch.object(resumen, "_momento", return_value="mañana"):
            texto = resumen.resumen_del_dia()
            self.pregunta = dict(skills.pregunta)
        return texto

    def test_arma_todas_las_partes_y_se_dice_tal_cual(self):
        texto = self._resumen()
        for parte in ["Buenos días, señor", "📅 Le queda 1 reunión", "🌦 En Medellín", "💬 En Teams", "⏰ Recordatorios",
                      "📰 Noticias del sector", "¿Por dónde empezamos, señor?"]:
            self.assertIn(parte, texto)
        self.assertEqual(skills.respuesta_directa(), texto)  # Jarvis lo dice sin pasar por el modelo
        self.assertIsNone(skills.respuesta_directa())

    def test_con_invitaciones_pendientes_pregunta_si_las_acepta(self):
        lunes = datetime(2026, 11, 17, 16)
        pendientes = [{"asunto": "Avances Proceso de compras", "inicio": lunes, "fin": lunes.replace(hour=17),
                       "todo_el_dia": False, "organizador": "Jaime Quintero", "veces": 1, "item": None}]
        texto = self._resumen(pendientes)
        skills.respuesta_directa()
        self.assertIn("⏳ Señor, tiene 1 reunión pendiente por aceptar", texto)
        self.assertIn("Avances Proceso de compras", texto)
        self.assertTrue(texto.rstrip().endswith("o «rechaza la de …».)"))  # termina con la pregunta
        self.assertNotIn("¿Por dónde empezamos", texto)
        self.assertIsNotNone(self.pregunta["si"])     # un "sí" del usuario las acepta
        self.assertFalse(self.pregunta["nueva"])      # ya se dijo: no estorba la siguiente pregunta

    def test_si_algo_falla_el_resumen_sale_igual(self):
        with mock.patch("skills.agenda.scripts.agenda._eventos", side_effect=RuntimeError("Outlook cerrado")):
            self.assertIn("No pude leer su agenda", resumen._agenda(datetime.now()))
        with mock.patch.dict(skills.SKILLS["mensajes_sin_leer"], {"fn": mock.Mock(side_effect=RuntimeError("x"))}):
            self.assertIn("No pude revisar Teams", resumen._teams())
        with mock.patch("skills.noticias.scripts.noticias.importantes", side_effect=OSError("sin red")):
            self.assertEqual(resumen._noticias(), "")  # sin internet el resumen sale, solo que sin noticias

    def test_se_activa_con_las_frases_del_usuario(self):
        patron = skills.SKILLS["resumen_del_dia"]["siempre_que"]
        for frase in ["dame el resumen del dia", "jarvis, dame el resumen del dia", "como arranca mi dia",
                      "que hay para hoy", "ponme al dia"]:
            with self.subTest(frase):
                self.assertTrue(patron.search(frase))
        self.assertFalse(patron.search("que tengo en la agenda"))

if __name__ == "__main__":
    unittest.main()
