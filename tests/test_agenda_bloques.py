"""Pruebas de agendar por bloques ("hoy y mañana revisión de Power BI, jueves y viernes automatización"),
nombre obligatorio y reuniones de Teams por defecto. Ejecutar desde la carpeta de Jarvis:
    python -m unittest tests.test_agenda_bloques -v
No usan Outlook: todo se simula."""
import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest import mock

from skills.agenda.scripts import agenda
from tests.test_agenda_varios_dias import _Cita, _fechas_creadas, _poner

LUNES = datetime(2026, 11, 9)
AHORA = datetime(2026, 11, 9, 7, 0)  # lunes 09/11, 7:00 a. m.

class _Reloj(datetime):
    @classmethod
    def now(cls, tz=None):
        return AHORA

def _dias(fechas):
    return [f"{d:%a %d}" for d in fechas]

class EntenderLaFrase(unittest.TestCase):
    def test_bloques_con_su_nombre(self):
        casos = {
            "agéndame hoy y mañana revisión de powerbi, jueves y vernes automatización":
                [("Revisión de powerbi", ["Mon 09", "Tue 10"]), ("Automatización", ["Thu 12", "Fri 13"])],
            "de lunes a miércoles power bi, y de miércoles a viernes automatización":
                [("Power bi", ["Mon 09", "Tue 10", "Wed 11"]), ("Automatización", ["Wed 11", "Thu 12", "Fri 13"])],
            "toda la semana automatización y la próxima semana power bi":
                [("Automatización", ["Mon 09", "Tue 10", "Wed 11", "Thu 12", "Fri 13"]),
                 ("Power bi", ["Mon 16", "Tue 17", "Wed 18", "Thu 19", "Fri 20"])],
        }
        for frase, esperado in casos.items():
            with self.subTest(frase=frase):
                bloques = agenda._bloques_del_usuario(frase, LUNES)
                self.assertEqual([(b["asunto"], _dias(b["fechas"])) for b in bloques], esperado)

    def test_cada_bloque_con_su_horario(self):
        bloques = agenda._bloques_del_usuario(
            "hoy y mañana revisión de power bi de 8 a 10, jueves y viernes automatización de 2 a 4 pm", LUNES)
        self.assertEqual([(b["asunto"], b["hora"], b["minutos"]) for b in bloques],
                         [("Revisión de power bi", (8, 0), 120), ("Automatización", (14, 0), 120)])

    def test_el_nombre_antes_de_los_dias(self):
        bloques = agenda._bloques_del_usuario(
            "agenda revisión de power bi hoy y mañana de 8 a 10, y automatización el jueves a las 3", LUNES)
        self.assertEqual([(b["asunto"], _dias(b["fechas"]), b["hora"]) for b in bloques],
                         [("Revisión de power bi", ["Mon 09", "Tue 10"], (8, 0)), ("Automatización", ["Thu 12"], (15, 0))])

    def test_un_solo_bloque_no_se_separa(self):
        for frase in ["toda la semana automatización a las 3", "hoy y mañana revisión de power bi",
                      "hoy revisión a las 10 de la mañana"]:  # "de la mañana" es la jornada, no el día siguiente
            with self.subTest(frase=frase):
                self.assertIsNone(agenda._bloques_del_usuario(frase, LUNES))

    def test_dias_mal_escritos(self):
        self.assertEqual(agenda.corregir_dias("jueves y vernes, el mierocles"), "jueves y viernes, el miércoles")
        self.assertEqual(agenda.corregir_dias("las luces del martes"), "las luces del martes")

    def test_horas(self):
        casos = {"de 8 a 10": ((8, 0), 120), "de 2 a 4 pm": ((14, 0), 120), "de 11 a 1": ((11, 0), 120),
                 "a las 3": ((15, 0), None), "a las 3:30 p. m.": ((15, 30), None), "a las 9 am": ((9, 0), None)}
        for texto, esperado in casos.items():
            with self.subTest(texto=texto):
                self.assertEqual(agenda._tiempo(texto)[:2], esperado)
        self.assertIsNone(agenda._tiempo("del 10/11 al 14/11"))  # son días, no horas

class CrearReuniones(unittest.TestCase):
    def _crear(self, dijo, asunto, dia, hora="8:00", invitados="", lugar=""):
        citas, preguntas, con_teams = [], [], []
        outlook = SimpleNamespace(CreateItem=lambda _: citas.append(_Cita()) or citas[-1])

        def teams(cita, abiertas):
            con_teams.append(cita.Subject)
            cita.Body = "Unirse: https://teams.microsoft.com/l/meetup-join/x"
            return True, None
        personas = {"Kevin": {"nombre": "Kevin Uribe", "correo": "kevin@carga.com.co"}}
        with mock.patch.object(agenda, "datetime", _Reloj), \
             mock.patch.object(agenda, "_eventos", return_value=[]), \
             mock.patch.object(agenda, "_outlook", return_value=outlook), \
             mock.patch.object(agenda, "_agregar_teams", side_effect=teams), \
             mock.patch.object(agenda, "_poner", side_effect=_poner), \
             mock.patch("skills.mensajes.scripts.personas.buscar", side_effect=lambda n: personas[n.strip()]), \
             mock.patch.object(agenda, "confirmar", side_effect=lambda t: preguntas.append(t) or True), \
             mock.patch.object(agenda.skills, "responder_directo") as directa, \
             mock.patch.dict(agenda.skills.usuario, {"texto": dijo}):
            texto = agenda.crear_cita(asunto, dia, hora=hora, invitados=invitados, lugar=lugar)
        return SimpleNamespace(texto=texto, citas=citas, preguntas=preguntas, teams=con_teams, directa=directa)

    def test_varios_bloques_una_sola_confirmacion_y_teams(self):
        r = self._crear("hoy y mañana revisión de power bi, jueves y viernes automatización de 8 a 9",
                        asunto="Revisión de Power BI", dia="hoy y mañana")
        self.assertEqual(len(r.preguntas), 1)  # una sola ventana de permiso para todo
        self.assertIn("por Teams", r.preguntas[0])
        self.assertEqual([(c.Subject, _dias(_fechas_creadas(c))) for c in r.citas],
                         [("Revisión de power bi", ["Mon 09", "Tue 10"]), ("Automatización", ["Thu 12", "Fri 13"])])
        self.assertEqual(r.teams, ["Revisión de power bi", "Automatización"])  # un enlace por bloque (reunión periódica)
        self.assertTrue(all(c.guardada and c.MeetingStatus == 0 for c in r.citas))  # sin invitados: cita propia
        self.assertIn("Creé 4 cita(s)", r.texto)

    def test_sin_nombre_pregunta_con_ejemplos(self):
        for asunto in ["", "Reunión", "Reunión de seguimiento"]:  # vacío o inventado por el modelo
            with self.subTest(asunto=asunto):
                r = self._crear("agéndame una reunión mañana a las 3", asunto=asunto, dia="mañana")
                r.directa.assert_called_once_with(agenda.PREGUNTA_NOMBRE)
                self.assertEqual((r.citas, r.preguntas), ([], []))  # no se crea ni se pide permiso
        self.assertIn("hoy y mañana revisión de Power BI, jueves y viernes automatización", agenda.PREGUNTA_NOMBRE)

    def test_con_nombre_dicho_por_el_usuario(self):
        r = self._crear("agenda mañana revisión de power bi de 8 a 10", asunto="Revisión de Power BI", dia="mañana",
                        hora="8:00")
        self.assertEqual(len(r.citas), 1)
        self.assertEqual(r.citas[0].Duration, 120)  # "de 8 a 10" lo dijo el usuario: manda sobre los 60 min
        r = self._crear("agenda una reunión con Kevin mañana a las 3", asunto="Reunión con Kevin", dia="mañana",
                        invitados="Kevin")
        self.assertEqual(len(r.citas), 1)

    def test_bloquear_tiempo_o_presencial_no_lleva_teams(self):
        r = self._crear("bloquea el viernes de 8 a 10 para el informe de llantas", asunto="Informe de llantas",
                        dia="viernes")
        self.assertEqual(r.teams, [])
        self.assertNotIn("por Teams", r.preguntas[0])
        r = self._crear("mañana a las 3 visita al taller", asunto="Visita al taller", dia="mañana", lugar="Taller")
        self.assertEqual(r.teams, [])

    def test_con_invitados_queda_abierta_para_enviar(self):
        r = self._crear("de mañana al viernes seguimiento de combustible con Kevin a las 9",
                        asunto="Seguimiento de combustible", dia="de mañana al viernes", invitados="Kevin")
        self.assertEqual(len(r.citas), 1)  # UNA invitación periódica, no cuatro
        self.assertEqual(r.citas[0].MeetingStatus, 1)
        self.assertIn("NO se han enviado", r.texto)

    def test_avisa_si_dos_bloques_se_cruzan(self):
        r = self._crear("de lunes a miércoles power bi y de miércoles a viernes automatización",
                        asunto="Power BI", dia="de lunes a miércoles", hora="8:00")
        self.assertIn("se cruza con 'Power bi'", r.preguntas[0])  # el miércoles a las 8 quedan las dos

if __name__ == "__main__":
    unittest.main()
