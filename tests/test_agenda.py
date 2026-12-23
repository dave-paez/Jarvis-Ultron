"""Pruebas de la agenda: invitaciones que aún no se han aceptado. Ejecutar desde la carpeta de Jarvis:
    python -m unittest tests.test_agenda -v
No usan Outlook: las citas se simulan."""
import unittest
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest import mock

from skills.agenda.scripts import agenda

def _cita(asunto, dias, estado=""):
    inicio = datetime.now().replace(hour=10, minute=0, second=0, microsecond=0) + timedelta(days=dias)
    return {"asunto": asunto, "inicio": inicio, "fin": inicio + timedelta(hours=1), "todo_el_dia": False,
            "libre": False, "lugar": "Microsoft Teams", "organizador": "Ana Pérez", "teams": True, "estado": estado}

class Invitaciones(unittest.TestCase):
    def test_reconoce_si_respondio(self):
        casos = [((3, 5), "sin responder"),  # le llegó y no ha respondido (Outlook la pone como provisional)
                 ((3, 0), "sin responder"),
                 ((3, 2), "provisional"),    # respondió "provisional"
                 ((3, 3), ""),               # aceptó
                 ((1, 1), ""),               # la organiza usted
                 ((0, 0), "")]               # cita propia, sin invitados
        for (reunion, respuesta), esperado in casos:
            with self.subTest(reunion=reunion, respuesta=respuesta):
                it = SimpleNamespace(MeetingStatus=reunion, ResponseStatus=respuesta)
                self.assertEqual(agenda._estado(it), esperado)

    def test_la_agenda_avisa_las_no_aceptadas(self):
        texto = agenda._listar([_cita("Indicadores", 1), _cita("Comité de flota", 2, "sin responder")])
        linea_aceptada, linea_pendiente = texto.splitlines()[1:3]
        self.assertNotIn("SIN ACEPTAR", linea_aceptada)
        self.assertIn("⏳ INVITACIÓN SIN ACEPTAR", linea_pendiente)

    def test_invitaciones_sin_responder(self):
        eventos = [_cita("Indicadores", 1), _cita("Revisión CPK", 2, "sin responder"), _cita("Comité de flota", 3, "sin responder")]
        with mock.patch.object(agenda, "_eventos", return_value=eventos), \
                mock.patch.object(agenda.skills, "preguntar") as preguntar:
            texto = agenda.invitaciones_sin_responder()
        self.assertIn("Señor, tiene 2 reuniones pendientes por aceptar", texto)
        self.assertIn("¿Desea aceptarlas?", texto)
        self.assertNotIn("Indicadores", texto)  # esa ya la aceptó
        preguntar.assert_called_once()  # espera el sí del usuario
        with mock.patch.object(agenda, "_eventos", return_value=[]):
            self.assertIn("No tiene invitaciones sin responder", agenda.invitaciones_sin_responder())

class _Invitacion:
    """Una invitación de Outlook simulada: guarda cómo se respondió y si la respuesta se envió."""
    def __init__(self, global_id, recurrente=False):
        self.GlobalAppointmentID, self.IsRecurring = global_id, recurrente
        self.RecurrenceState = 2 if recurrente else 0
        self.respuestas, self.enviadas = [], 0
        self.serie = None

    def Respond(self, codigo, sin_ventana):
        self.respuestas.append(codigo)
        return SimpleNamespace(Send=self._enviar)

    def _enviar(self):
        self.enviadas += 1

    def GetRecurrencePattern(self):
        return SimpleNamespace(Parent=self.serie)

def _pendiente(asunto, dias, item):
    return {**_cita(asunto, dias, "sin responder"), "item": item}

class AceptarInvitaciones(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        mock.patch.dict(agenda.skills.pregunta, {"texto": None, "si": None, "no": None, "hasta": 0, "nueva": False}).start()
        self.enviar = mock.patch.object(agenda, "_enviar_ya", return_value=True).start()  # sin Outlook real

    def test_si_la_respuesta_no_sale_no_dice_que_ya_acepto(self):
        """Caso real (13/11): las respuestas quedaron en la Bandeja de salida y Jarvis dijo 'Acepté'."""
        self.enviar.return_value = False
        self._calendario([_pendiente("Avances compras", 4, _Invitacion("A"))])
        agenda.invitaciones_sin_responder()
        texto = agenda.skills.responder_pregunta("sí")
        self.assertIn("sigue en la Bandeja de salida", texto)
        self.assertIn("Ana Pérez", texto)  # a quién no le ha llegado
        self.assertFalse(texto.startswith("Acepté 1"))

    def _calendario(self, *lecturas):
        """Simula Outlook: cada lectura de la agenda devuelve la siguiente lista (la última se repite)."""
        lecturas = list(lecturas)
        mock.patch.object(agenda, "_eventos", side_effect=lambda *a: lecturas.pop(0) if len(lecturas) > 1
                          else lecturas[0]).start()

    def test_si_las_acepta_y_la_respuesta_le_llega_al_organizador(self):
        a, b = _Invitacion("A"), _Invitacion("B")
        self._calendario([_pendiente("Avances compras", 4, a), _pendiente("Cierre combustible", 5, b)])
        agenda.invitaciones_sin_responder()
        self.assertEqual((a.respuestas, b.respuestas), ([], []))  # sin el sí no se responde nada
        texto = agenda.skills.responder_pregunta("sí, acéptalas")
        self.assertEqual((a.respuestas, a.enviadas, b.respuestas, b.enviadas), ([3], 1, [3], 1))  # 3 = aceptada
        self.assertIn("Acepté 2 invitación(es)", texto)

    def test_caso_real_13_11_otro_turno_y_acepta_ambas(self):
        """El sí llega en otro turno (otro hilo): las reuniones leídas antes ya no sirven y hay que volver a
        leerlas. Y "acepta ambas reuniones" es un sí para las dos (antes iba al modelo, que aceptó solo una)."""
        viejas = [_pendiente("Avances Proceso de compras", 4, _Invitacion("A")),
                  _pendiente("Cierre semanal Combustible", 5, _Invitacion("B"))]
        for v in viejas:  # "El objeto no está conectado al servidor"
            v["item"].Respond = mock.Mock(side_effect=AttributeError("<unknown>.Respond"))
        a, b = _Invitacion("A"), _Invitacion("B")
        self._calendario(viejas, [_pendiente("Avances Proceso de compras", 4, a),
                                  _pendiente("Cierre semanal Combustible", 5, b)])
        agenda.invitaciones_sin_responder()
        texto = agenda.skills.responder_pregunta("acepta ambas reuniones")
        self.assertEqual((a.respuestas, b.respuestas), ([3], [3]))
        self.assertIn("Acepté 2 invitación(es)", texto)
        self.assertNotIn("No pude", texto)

    def test_si_dice_que_no_no_se_responde_nada(self):
        a = _Invitacion("A")
        self._calendario([_pendiente("Avances compras", 4, a)])
        agenda.invitaciones_sin_responder()
        self.assertIn("Las dejo sin responder", agenda.skills.responder_pregunta("no"))
        self.assertEqual(a.respuestas, [])

    def test_solo_una_y_rechazar(self):
        a, b = _Invitacion("A"), _Invitacion("B")
        self._calendario([_pendiente("Avances compras", 4, a), _pendiente("Cierre combustible", 5, b)])
        texto = agenda.responder_invitaciones("rechazar", asunto="combustible")
        self.assertIn("Voy a rechazar esta invitación", texto)
        self.assertNotIn("Avances", texto)
        agenda.skills.responder_pregunta("sí")
        self.assertEqual((a.respuestas, b.respuestas), ([], [4]))  # 4 = rechazada

    def test_si_ya_la_respondio_en_teams_no_falla(self):
        a = _Invitacion("A")
        self._calendario([_pendiente("Avances compras", 4, a)], [])  # mientras tanto la aceptó en Teams
        agenda.invitaciones_sin_responder()
        self.assertIn("ya estaba respondida", agenda.skills.responder_pregunta("sí"))
        self.assertEqual(a.respuestas, [])

    def test_reunion_semanal_sale_una_vez_y_se_responde_la_serie(self):
        serie = _Invitacion("S")
        dias = []
        for d in (2, 9, 16):  # la misma reunión, tres semanas
            dia = _Invitacion("S", recurrente=True)
            dia.serie = serie
            dias.append(_pendiente("Comité semanal", d, dia))
        self._calendario(dias)
        texto = agenda.invitaciones_sin_responder()
        self.assertIn("tiene 1 reunión pendiente", texto)
        self.assertIn("se repite: 3 veces", texto)
        agenda.skills.responder_pregunta("dale")
        self.assertEqual(serie.respuestas, [3])  # se aceptó la serie completa, una sola vez

    def test_aviso_de_invitaciones_nuevas_una_sola_vez(self):
        import tempfile
        from pathlib import Path
        mock.patch.object(agenda, "AVISADAS", Path(tempfile.mkdtemp()) / "avisadas.json").start()
        mock.patch.object(agenda, "_outlook_abierto", return_value=True).start()
        mock.patch.object(agenda, "_eventos", return_value=[_pendiente("Avances compras", 4, _Invitacion("A"))]).start()
        avisos = []
        agenda.revisar_invitaciones_nuevas(avisos.append)
        self.assertEqual(len(avisos), 1)
        self.assertIn("📨 Le llegó 1 invitación nueva. Señor, tiene 1 reunión pendiente", avisos[0])
        self.assertFalse(agenda.skills.pregunta["nueva"])  # el aviso no estorba la siguiente pregunta
        agenda.skills.responder_pregunta("no")
        agenda.revisar_invitaciones_nuevas(avisos.append)
        self.assertEqual(len(avisos), 1)  # la misma invitación no se vuelve a avisar

    def test_aviso_no_abre_outlook_ni_pisa_otra_pregunta(self):
        with mock.patch.object(agenda, "_outlook_abierto", return_value=False), \
                mock.patch.object(agenda, "_eventos") as eventos:
            agenda.revisar_invitaciones_nuevas(print)
        eventos.assert_not_called()

class OutlookSinConexion(unittest.TestCase):
    """Caso real (23/11): Outlook en modo 400 (sin conexión) no bajó la reunión del 24 y Jarvis no la mostraba."""

    def _ns(self, modos):
        estado = {"modos": list(modos)}

        class Ns:
            SendAndReceive = mock.Mock()

            @property
            def ExchangeConnectionMode(self):
                return estado["modos"].pop(0) if len(estado["modos"]) > 1 else estado["modos"][0]
        return Ns()

    def setUp(self):
        agenda._reconexion["ultima"] = 0.0
        self.addCleanup(mock.patch.stopall)
        mock.patch("time.sleep").start()

    def test_sin_conexion_la_reconecta_antes_de_leer(self):
        ns = self._ns([400, 400, 700])
        agenda._al_dia(ns)
        ns.SendAndReceive.assert_called_once_with(False)

    def test_conectado_no_hace_nada(self):
        ns = self._ns([700])
        agenda._al_dia(ns)
        ns.SendAndReceive.assert_not_called()

    def test_no_insiste_en_cada_consulta(self):
        ns = self._ns([400])
        agenda._al_dia(ns)
        agenda._al_dia(ns)  # el panel consulta cada minuto: no frenarlo esperando otra vez
        ns.SendAndReceive.assert_called_once()

class _Items(list):
    IncludeRecurrences = False
    def Sort(self, campo):
        pass
    def Restrict(self, filtro):
        return list(self)

def _item(asunto, hora, reunion=3, respuesta=3):
    inicio = datetime.now().replace(hour=hora, minute=30, second=0, microsecond=0)
    return SimpleNamespace(Subject=asunto, Start=inicio, End=inicio + timedelta(hours=1), MeetingStatus=reunion,
                           ResponseStatus=respuesta, BusyStatus=2, AllDayEvent=False, Location="Microsoft Teams",
                           Organizer="Juan Felipe Mesa")

class OutlookRecienAbierto(unittest.TestCase):
    """Caso real (09/11): la invitación llegó con Outlook cerrado; Jarvis lo abrió en la mañana, leyó el
    calendario antes de que sincronizara y dijo 'No tiene reuniones hoy' (Teams sí la mostraba)."""

    def _agenda_de_hoy(self, calendario, invitaciones):
        bandeja = _Items(SimpleNamespace(GetAssociatedAppointment=lambda agregar, c=c: c) for c in invitaciones)
        outlook = SimpleNamespace(GetNamespace=lambda _: SimpleNamespace(
            GetDefaultFolder=lambda n: SimpleNamespace(Items=bandeja)))
        hoy = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        with mock.patch.object(agenda, "_calendario", return_value=SimpleNamespace(Items=_Items(calendario))),                 mock.patch.object(agenda, "_outlook", return_value=outlook):
            return agenda._eventos(hoy, hoy + timedelta(days=1))

    def test_la_invitacion_de_la_bandeja_cuenta_aunque_el_calendario_no_la_tenga(self):
        eventos = self._agenda_de_hoy(calendario=[], invitaciones=[_item("Indicadores compras", 15)])
        self.assertEqual([e["asunto"] for e in eventos], ["Indicadores compras"])

    def test_no_repite_la_que_ya_esta_en_el_calendario_y_ordena(self):
        en_calendario = _item("Indicadores compras", 15)
        eventos = self._agenda_de_hoy(calendario=[en_calendario],
                                      invitaciones=[_item("Indicadores compras", 15), _item("Comité", 9, respuesta=5),
                                                    _item("Cancelada", 11, reunion=5)])
        self.assertEqual([(e["asunto"], e["estado"]) for e in eventos],
                         [("Comité", "sin responder"), ("Indicadores compras", "")])  # sin la cancelada

if __name__ == "__main__":
    unittest.main()
