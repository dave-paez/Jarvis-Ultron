"""Pruebas de crear_cita con varios días y sin duplicados. Ejecutar desde la carpeta de Jarvis:
    python -m unittest tests.test_agenda_varios_dias -v
Caso real (09/11): "agenda una reunión con Kevin de 10 a 11 a partir de mañana hasta el viernes" fallaba
('No entendí la fecha') y, al repetir la orden, quedaron dos reuniones iguales el martes."""
import unittest
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest import mock

from skills.agenda.scripts import agenda

LUNES = datetime(2026, 11, 9)          # lunes 09/11/2026
AHORA = LUNES.replace(hour=11, minute=9)

class _Reloj(datetime):
    @classmethod
    def now(cls, tz=None):
        return AHORA

def _dias(texto):
    return [f"{d:%a %d}" for d in agenda._dias(texto, LUNES)]

class VariosDias(unittest.TestCase):
    def test_rangos_y_listas(self):
        casos = {
            "mañana": ["Tue 10"],
            "a partir de mañana hasta el viernes": ["Tue 10", "Wed 11", "Thu 12", "Fri 13"],
            "de mañana al viernes": ["Tue 10", "Wed 11", "Thu 12", "Fri 13"],
            "miércoles, jueves y viernes": ["Wed 11", "Thu 12", "Fri 13"],
            "el miercoles y el viernes": ["Wed 11", "Fri 13"],
            "de lunes a viernes": ["Mon 09", "Tue 10", "Wed 11", "Thu 12", "Fri 13"],
            "del 10/11 al 13/11": ["Tue 10", "Wed 11", "Thu 12", "Fri 13"],
            "esta semana": ["Mon 09", "Tue 10", "Wed 11", "Thu 12", "Fri 13"],
            "la próxima semana": ["Mon 16", "Tue 17", "Wed 18", "Thu 19", "Fri 20"],
            "del jueves al martes": ["Thu 12", "Fri 13", "Mon 16", "Tue 17"],   # salta sábado y domingo
            "2026-11-12": ["Thu 12"],
        }
        for texto, esperado in casos.items():
            with self.subTest(texto=texto):
                self.assertEqual(_dias(texto), esperado)

    def test_desde_sin_fin_pregunta(self):
        with self.assertRaisesRegex(ValueError, "hasta qué día"):
            agenda._dias("a partir de mañana", LUNES)

DIA_DE_MASCARA = {2: 0, 4: 1, 8: 2, 16: 3, 32: 4, 64: 5, 1: 6}

def _fechas_creadas(cita):
    """Los días en que quedó una cita: uno, o todos los de su reunión periódica."""
    inicio = cita.Start.replace(tzinfo=None)
    patron = getattr(cita, "patron", None)
    if not patron:
        return [inicio]
    dias = {d for bit, d in DIA_DE_MASCARA.items() if patron.DayOfWeekMask & bit}
    desde, hasta = patron.PatternStartDate.replace(tzinfo=None), patron.PatternEndDate.replace(tzinfo=None)
    return [desde.replace(hour=inicio.hour, minute=inicio.minute) + timedelta(days=i)
            for i in range((hasta - desde).days + 1) if (desde + timedelta(days=i)).weekday() in dias]

class _Cita(SimpleNamespace):
    def __init__(self):
        super().__init__(Recipients=SimpleNamespace(Add=lambda x: None, ResolveAll=lambda: None),
                         guardada=False, patron=None, Body="")
    def Save(self):
        self.guardada = True
    def Display(self, _):
        pass
    def Close(self, _):
        pass
    def GetRecurrencePattern(self):
        self.patron = SimpleNamespace()
        return self.patron

def _poner(objeto, propiedad, valor):
    setattr(objeto, propiedad, valor)  # el simulador no es COM: se asigna directo

class CrearCita(unittest.TestCase):
    def _crear(self, dia, existentes=(), autoriza=True, dijo="", asunto="Reunión con Kevin", hora="10:00",
               invitados=""):
        """Devuelve (texto, días creados, confirmaciones, citas de Outlook, a cuáles se les puso Teams)."""
        citas, preguntas, con_teams = [], [], []
        def eventos(ini, fin):
            return [e for e in existentes if e["inicio"] < fin and ini < e["fin"]]
        def item(_):
            citas.append(_Cita())
            return citas[-1]
        def teams(cita, abiertas):
            con_teams.append(cita.Subject)
            cita.Body = "Unirse: https://teams.microsoft.com/l/meetup-join/x"
            return True, None
        outlook = SimpleNamespace(CreateItem=item)
        personas = {"Kevin": {"nombre": "Kevin Uribe", "correo": "kevin@carga.com.co"}}
        with mock.patch.object(agenda, "datetime", _Reloj), \
             mock.patch.object(agenda, "_eventos", side_effect=eventos), \
             mock.patch.object(agenda, "_outlook", return_value=outlook), \
             mock.patch.object(agenda, "_agregar_teams", side_effect=teams), \
             mock.patch.object(agenda, "_poner", side_effect=_poner), \
             mock.patch("skills.mensajes.scripts.personas.buscar", side_effect=lambda n: personas[n.strip()]), \
             mock.patch.object(agenda, "confirmar", side_effect=lambda t: preguntas.append(t) or autoriza), \
             mock.patch.object(agenda.skills, "responder_directo") as directa, \
             mock.patch.dict(agenda.skills.usuario, {"texto": dijo}):
            texto = agenda.crear_cita(asunto, dia, hora=hora, duracion_minutos=60, invitados=invitados)
            self.directa = directa
        creadas = [f for c in citas for f in _fechas_creadas(c)]
        return texto, creadas, preguntas, citas, con_teams

    def test_de_manana_al_viernes_una_sola_confirmacion(self):
        texto, creadas, preguntas, *_ = self._crear("a partir de mañana hasta el viernes")
        self.assertEqual([f"{d:%d %H:%M}" for d in creadas], ["10 10:00", "11 10:00", "12 10:00", "13 10:00"])
        self.assertEqual(len(preguntas), 1)
        self.assertIn("crear 4 citas", preguntas[0])
        self.assertIn("Creé 4 cita(s)", texto)

    def test_no_duplica_la_que_ya_existe(self):
        martes = {"asunto": "Reunión con Kevin", "inicio": datetime(2026, 11, 10, 10), "fin": datetime(2026, 11, 10, 11),
                  "todo_el_dia": False, "libre": False}
        texto, creadas, *_ = self._crear("de mañana al viernes", existentes=[martes])
        self.assertEqual([f"{d:%d}" for d in creadas], ["11", "12", "13"])
        self.assertIn("ya estaba en su calendario", texto)
        texto, creadas, preguntas, *_ = self._crear("mañana", existentes=[martes])
        self.assertEqual((creadas, preguntas), ([], []))
        self.assertIn("No creé ninguna cita", texto)

    def test_los_dias_que_ya_pasaron_no_se_crean(self):
        texto, creadas, *_ = self._crear("de lunes a viernes")          # el lunes a las 10 ya pasó (son las 11:09)
        self.assertEqual([f"{d:%d}" for d in creadas], ["10", "11", "12", "13"])
        self.assertIn("ya pasó", texto)

    def test_si_no_autoriza_no_crea_nada(self):
        texto, creadas, *_ = self._crear("miércoles, jueves y viernes", autoriza=False)
        self.assertEqual(creadas, [])
        self.assertIn("no autorizó", texto)

    def test_mandan_los_dias_que_dijo_el_usuario(self):
        """Caso real (09/11 11:42): el usuario dijo 'desde el miércoles al viernes' y el modelo pasó
        'miércoles y viernes': faltó el jueves."""
        dijo = "agenda desde el miercoles al viernes una reunion de 10 a 11 am con Kevin Uribe"
        texto, creadas, *_ = self._crear("miércoles y viernes", dijo=dijo)
        self.assertEqual([f"{d:%a %d}" for d in creadas], ["Wed 11", "Thu 12", "Fri 13"])

    def test_las_horas_no_se_confunden_con_dias(self):
        dijo = "agenda una reunion de 10 a 11 el jueves con Kevin"     # "de 10 a 11" son horas
        texto, creadas, *_ = self._crear("jueves", dijo=dijo)
        self.assertEqual([f"{d:%a %d}" for d in creadas], ["Thu 12"])

    def test_dias_del_usuario(self):
        casos = {"agenda desde el miercoles al viernes una reunion de 10 a 11": ["Wed 11", "Thu 12", "Fri 13"],
                 "agenda la misma reunion para el miercoles, jueves y viernes": ["Wed 11", "Thu 12", "Fri 13"],
                 "reunion con Kevin de 10 a 11 a partir de mañana hasta el viernes": ["Tue 10", "Wed 11", "Thu 12", "Fri 13"],
                 "agenda para mañana una reunion de 10 a 11": None,
                 "agenda el jueves a las 3": None}
        for texto, esperado in casos.items():
            with self.subTest(texto=texto):
                r = agenda._dias_del_usuario(texto, [datetime(2026, 11, 11)], LUNES)  # el modelo pasó el miércoles
                self.assertEqual(r and [f"{d:%a %d}" for d in r], esperado)

if __name__ == "__main__":
    unittest.main()
