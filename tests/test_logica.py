"""Auditoría, capa 1: huecos de LÓGICA sin el modelo (segundos). Ejecutar desde la carpeta de Jarvis:
    python -m unittest tests.test_logica -v

Revisa las reglas que decide el código, no el modelo:
  1. Qué skill se activa sola con cada frase (siempre_que): la que debe, y ninguna otra.
  2. Frases parecidas a una orden que NO deben activar nada (los falsos disparos de antes:
     "¿correos sin leer?" abría Teams, "¿cuántas canciones…?" ponía música).
  3. El sí / no de las confirmaciones: nada se envía con un sí dudoso, viejo o negado.
  4. Que un saludo ("¿estás ahí?") no se trague una orden que venga en la misma frase.
  5. Reglas que deben cumplirse siempre (invariantes), aunque alguien edite las listas de palabras.
Para agregar un caso: una línea en la tabla que corresponda. Cada fila falla por separado (subTest)."""
import time
import unittest
from unittest import mock

import skills
from nucleo.saludos import preparar_para_modelo, responder_llamado
from skills import sin_tildes

def activadas(frase):
    """Las skills que el código activa con esta frase, igual que brain.pensar."""
    _, texto = preparar_para_modelo(frase)
    return {n for n, s in skills.SKILLS.items() if s["siempre_que"] and s["siempre_que"].search(sin_tildes(texto))}

# ---------- 1 y 2: frase → skills que el código activa solo (set() = ninguna, la decide el modelo) ----------
RUTAS = [
    # inglés
    ("Jarvis, palabra del día", {"palabra_del_dia"}),
    ("enséñame una palabra en inglés", {"palabra_del_dia"}),
    ("cuéntame un dato curioso", {"dato_curioso"}),
    ("Ultron, ¿sabías que?", {"dato_curioso"}),
    ("hazme un quiz de inglés", {"quiz_ingles"}),
    ("ponme a prueba", {"quiz_ingles"}),
    ("Jarvis, quiz", {"quiz_ingles"}),
    ("dame otro quiz", {"quiz_ingles"}),
    ("ponme al día", {"resumen_del_dia"}),
    ("ponme al día de hoy", {"resumen_del_dia"}),
    ("estoy cansado de trabajar", {"musica_para_relajarse"}),
    ("muéstrame la lista de relajarme", {"ver_musica_relajarse"}),
    ("la b", {"responder_quiz"}),
    ("es la c", {"responder_quiz"}),
    ("terminar el quiz", {"responder_quiz"}),
    ("¿cómo voy en inglés?", {"progreso_ingles"}),
    # ayuda, resumen, modo
    ("ayuda", {"instructivo"}),
    ("Jarvis, ayuda con la agenda", {"instructivo"}),
    ("dame el resumen del día", {"resumen_del_dia"}),
    ("Jarvis, dame el resumen del día", {"resumen_del_dia"}),  # el botón del HUD
    ("¿qué hay para hoy?", {"resumen_del_dia"}),
    ("modo Ultron", {"cambiar_asistente"}),
    ("vuelve a ser Jarvis", {"cambiar_asistente"}),
    # Teams y música
    ("¿tengo mensajes sin leer?", {"mensajes_sin_leer"}),
    ("¿quién me escribió?", {"mensajes_sin_leer"}),
    ("Jarvis, estoy cansado", {"musica_para_relajarse"}),
    ("quiero relajarme", {"musica_para_relajarse"}),
    ("¿cuántas canciones tengo para relajarme?", {"ver_musica_relajarse"}),
    ("pon la 2", {"poner_cancion_elegida"}),
    # --- falsos disparos: parecen órdenes de una skill, pero no lo son ---
    ("¿tengo correos sin leer?", set()),                      # Outlook, no Teams
    ("¿quién me escribió el correo de ayer?", set()),
    ("tengo un quiz mañana en la universidad", set()),        # no pide un quiz de inglés
    ("necesito ayuda con el Excel de flota", set()),          # pide ayuda con Excel, no el instructivo
    ("pon la 2 en el Excel", set()),
    ("la reunión es a las 3", set()),
    ("no sé qué hacer con el reporte", set()),
    ("¿sabías que mañana hay pico y placa?", set()),
    ("cancelar la reunión de las 3", set()),
    ("recuérdame descansar a las 3", set()),
    ("muéstrame la lista de reuniones", set()),
    ("estoy cansado de este Excel, ábralo", set()),           # una orden, no pide música
    ("ponme al día con el proyecto de flota", set()),         # el estado de un proyecto, no el resumen del día
    ("el modo oscuro de Power BI", set()),
    ("agrega la canción Yesterday a la lista de relajarme", set()),  # lo hace el modelo con lista_relajarse
]

# ---------- 3: respuesta a "¿Lo envío?" → "si" / "no" / None (no decide: se descarta y no se envía) ----------
SI_NO = [
    ("sí", "si"), ("Sí, envíalo", "si"), ("dale", "si"), ("claro que sí", "si"), ("de una", "si"),
    ("¿por qué no?", "si"), ("sí, Ultron", "si"), ("ok, gracias", None), ("acepta ambas reuniones", "si"),
    ("no", "no"), ("no, gracias", "no"), ("mejor no", "no"), ("no lo envíes", "no"), ("cancela", "no"),
    ("no, así está bien", "no"),
    # dudosos: nunca son sí
    ("¿qué?", None), ("de", None), ("todas", None), ("sí, pero cámbiale el jueves", None),
    ("claro que no", None), ("sí, no", None), ("no sé", None), ("envíalo mañana", None),
    ("ya no", None), ("ok pero no", None), ("bueno, no", None), ("sí, no lo envíes", None),
]

# ---------- 4: un saludo con una orden detrás no debe quedarse en el saludo ----------
SALUDO_CON_ORDEN = [
    "Jarvis, ¿estás ahí? abre Excel",
    "Ultron, ¿estás conectado? dame el resumen del día",
    "¿me copias? envíale un mensaje a Paola",
    "¿estás en casa? ¿qué reuniones tengo hoy?",
]


class Rutas(unittest.TestCase):
    def test_cada_frase_activa_solo_lo_que_debe(self):
        for frase, esperado in RUTAS:
            with self.subTest(frase=frase):
                self.assertEqual(activadas(frase), esperado)

    def test_ninguna_frase_activa_dos_skills(self):
        for frase, _ in RUTAS:
            with self.subTest(frase=frase):
                self.assertLessEqual(len(activadas(frase)), 1, activadas(frase))


class SiNo(unittest.TestCase):
    def setUp(self):
        parche = mock.patch.dict(skills.pregunta)  # deja la pregunta pendiente como estaba al terminar
        parche.start()
        self.addCleanup(parche.stop)

    def responder(self, texto, minutos=5):
        skills.pregunta.update(texto="¿Lo envío?", si=lambda: "si", no=lambda: "no",
                               hasta=time.time() + minutos * 60, nueva=False)
        return skills.responder_pregunta(texto)

    def test_tabla_de_respuestas(self):
        for texto, esperado in SI_NO:
            with self.subTest(texto=texto):
                self.assertEqual(self.responder(texto), esperado)

    def test_un_si_viejo_no_envia(self):
        self.assertIsNone(self.responder("sí", minutos=-1))

    def test_sin_pregunta_un_si_no_hace_nada(self):
        skills.pregunta.update(texto=None, si=None, no=None)
        self.assertIsNone(skills.responder_pregunta("sí"))

    def test_un_si_solo_sirve_una_vez(self):
        self.assertEqual(self.responder("sí"), "si")
        self.assertIsNone(skills.responder_pregunta("sí"))  # el segundo "sí" no repite el envío


class Saludos(unittest.TestCase):
    def test_un_saludo_no_se_traga_la_orden(self):
        for frase in SALUDO_CON_ORDEN:
            with self.subTest(frase=frase):
                self.assertIsNone(responder_llamado(frase), "respondió el saludo y la orden se perdió")


class HallazgosCapa2(unittest.TestCase):
    """Lo que encontró la capa 2 con el modelo real (24/11), corregido en el código."""

    def test_el_tuteo_se_pasa_a_usted(self):
        from nucleo.personalidad import a_usted
        casos = {
            "Si deseas controlar la música, puedes decirme «pausar».": "Si desea controlar la música, puede decirme «pausar».",
            "Dime cuál y te proporcionaré la cifra exacta.": "Dígame cuál y le proporcionaré la cifra exacta.",
            "¿Quieres que te lo envíe?": "¿Quiere que se lo envíe?",
            "Tu reunión es a las 3. ¿Tienes algo más?": "Su reunión es a las 3. ¿Tiene algo más?",
            "¿Desea que lo envíe, señor? Estas son sus reuniones.": "¿Desea que lo envíe, señor? Estas son sus reuniones.",
        }
        for antes, despues in casos.items():
            with self.subTest(antes=antes):
                self.assertEqual(a_usted(antes), despues)
        # lo que va para otra persona (entre comillas) no se toca
        borrador = '¿Lo envío? "Paola, te mando el reporte."'
        self.assertEqual(a_usted(borrador), borrador)

    def test_si_el_modelo_responde_vacio_se_muestra_lo_que_hizo(self):
        from types import SimpleNamespace as N
        from nucleo import brain
        pide = N(message=N(content="", tool_calls=[N(function=N(name="ver_recordatorios", arguments={}))]))
        vacia = N(message=N(content="", tool_calls=None))
        with mock.patch.object(brain.cliente, "chat", side_effect=[pide, vacia, vacia]), \
                mock.patch.dict(skills.SKILLS["ver_recordatorios"], {"fn": lambda: "Tiene 1 recordatorio: llamar a Jaime."}), \
                mock.patch.object(brain, "recientes", []), mock.patch.object(brain, "conversacion", []), \
                mock.patch.object(brain, "_guardar_turno"), mock.patch.object(brain, "aviso"), \
                mock.patch.object(brain, "cargar_memoria", return_value=[]), \
                mock.patch.dict(skills.usuario), mock.patch.dict(skills.pregunta):
            self.assertIn("llamar a Jaime", brain.pensar("¿qué recordatorios tengo?"))

    def test_si_responde_vacio_se_le_pregunta_otra_vez(self):
        # Capa 3: "¿Cuánto es 15 por 12?" salió vacío 1 de 5 veces, sin herramientas de por medio
        from types import SimpleNamespace as N
        from nucleo import brain
        vacia = N(message=N(content="", tool_calls=None))
        buena = N(message=N(content="15 por 12 es 180.", tool_calls=None))
        with mock.patch.object(brain.cliente, "chat", side_effect=[vacia, buena]) as chat, \
                mock.patch.object(brain, "recientes", []), mock.patch.object(brain, "conversacion", []), \
                mock.patch.object(brain, "_guardar_turno"), mock.patch.object(brain, "aviso"), \
                mock.patch.object(brain, "cargar_memoria", return_value=[]), \
                mock.patch.dict(skills.usuario), mock.patch.dict(skills.pregunta):
            self.assertIn("180", brain.pensar("¿cuánto es 15 por 12?"))
        self.assertEqual(chat.call_count, 2)
        # lo vacío no se le vuelve a mandar al modelo (lo confundiría)
        self.assertFalse([m for m in chat.call_args.kwargs["messages"]
                          if m["role"] == "assistant" and not m["content"] and not m.get("tool_calls")])


class Invariantes(unittest.TestCase):
    """Reglas que deben seguir siendo ciertas aunque alguien edite las listas."""

    def test_ninguna_negacion_cuenta_como_si(self):
        self.assertFalse(skills.PALABRAS_SI & skills.NEGACIONES)

    def test_las_palabras_fuertes_estan_en_la_lista_de_si(self):
        self.assertLessEqual(skills.SI_FUERTES, skills.PALABRAS_SI)

    def test_lo_sensible_nunca_se_activa_solo(self):
        # una skill sensible (escribir, git, recordatorios…) la pide el modelo y pasa por la barrera de permisos
        solas = [n for n, s in skills.SKILLS.items() if s["sensible"] and s["siempre_que"]]
        self.assertEqual(solas, [])

    def test_lo_que_el_codigo_ya_consulto_no_se_repite_en_el_mismo_turno(self):
        # El código revisa Teams ("¿mensajes sin leer?") y el modelo, que también ve la herramienta, la pedía
        # otra vez: Teams se automatizaba dos veces en la misma pregunta.
        from types import SimpleNamespace as N
        from nucleo import brain
        pide_teams = N(message=N(content="", tool_calls=[N(function=N(name="mensajes_sin_leer", arguments={}))]))
        final = N(message=N(content="Tiene 2 chats sin leer, señor.", tool_calls=None))
        teams = mock.Mock(return_value="2 chats con mensajes sin leer")
        with mock.patch.object(brain.cliente, "chat", side_effect=[pide_teams, final]), \
                mock.patch.dict(skills.SKILLS["mensajes_sin_leer"], {"fn": teams}), \
                mock.patch.object(brain, "recientes", []), mock.patch.object(brain, "conversacion", []), \
                mock.patch.object(brain, "_guardar_turno"), mock.patch.object(brain, "aviso"), \
                mock.patch.object(brain, "cargar_memoria", return_value=[]), \
                mock.patch.dict(skills.usuario), mock.patch.dict(skills.pregunta):
            self.assertIn("2 chats", brain.pensar("¿tengo mensajes sin leer?"))
        teams.assert_called_once()

if __name__ == "__main__":
    unittest.main()
