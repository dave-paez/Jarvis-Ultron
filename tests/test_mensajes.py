"""Pruebas de la plantilla de mensajes. Ejecutar desde la carpeta de Jarvis:
    python -m unittest tests.test_mensajes -v
No abren Teams ni Outlook ni envían nada: esas partes se simulan."""
import itertools
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import skills
from skills.mensajes.scripts import mensajes as m

DATOS = {"hola": "Buenos días", "nombre": "Wesly", "senor": m.SENOR,
         "remitente": m.REMITENTE, "del_remitente": "del señor Paez"}
SALUDOS = [s.format(**DATOS) for s in m.SALUDOS]
GRACIAS = [s.format(**DATOS) for s in m.GRACIAS]
DESPEDIDAS = [s.format(**DATOS) for s in m.DESPEDIDAS]
FIRMA = m.firma()
CUERPO = "Le escribo para solicitarle el reporte de combustible de octubre."

def cuantas(texto, frases):
    return sum(texto.count(f) for f in frases)

class Plantilla(unittest.TestCase):
    def setUp(self):
        reloj = mock.patch.object(m, "_momento", return_value="mañana")
        reloj.start()
        self.addCleanup(reloj.stop)

    def test_cada_parte_va_una_sola_vez_en_todas_las_combinaciones(self):
        for s, g, d in itertools.product(range(3), repeat=3):
            elegir = iter([m.SALUDOS[s], m.GRACIAS[g], m.DESPEDIDAS[d]])
            with self.subTest(saludo=s, gracias=g, despedida=d), \
                    mock.patch.object(m.random, "choice", lambda _: next(elegir)):
                partes = m.componer("Wesly", CUERPO)
                texto = " ".join(partes)
                self.assertEqual(cuantas(texto, SALUDOS), 1, texto)
                self.assertEqual(cuantas(texto, GRACIAS), 1, texto)
                self.assertEqual(cuantas(texto, DESPEDIDAS), 1, texto)
                self.assertEqual(texto.count(FIRMA), 1, texto)
                self.assertEqual(texto.count(CUERPO), 1, texto)
                self.assertNotIn("{", texto)
                self.assertEqual(texto.count("señor Paez"), 1, texto)  # solo en la despedida
                self.assertIn("señor Paez", partes[3])

    def test_orden_saludo_cuerpo_gracias_despedida_firma(self):
        partes = m.componer("Wesly", CUERPO)
        self.assertEqual(len(partes), 5)
        self.assertIn(partes[0], SALUDOS)
        self.assertEqual(partes[1], CUERPO)
        self.assertIn(partes[2], GRACIAS)
        self.assertIn(partes[3], DESPEDIDAS)
        self.assertEqual(partes[4], FIRMA)

    def test_sin_cuerpo_quedan_las_tres_partes_fijas(self):
        texto = " ".join(m.componer("Wesly"))
        self.assertEqual((cuantas(texto, SALUDOS), cuantas(texto, GRACIAS), cuantas(texto, DESPEDIDAS)), (1, 1, 1))

    def test_si_el_cuerpo_ya_agradece_no_se_agradece_dos_veces(self):
        partes = m.componer("Wesly", "Le escribo para agradecerle su ayuda con los indicadores.")
        self.assertEqual(cuantas(" ".join(partes), GRACIAS), 0)
        self.assertEqual(sum("agradec" in p for p in partes), 1)

    def test_sin_nombre_de_la_persona_el_saludo_queda_bien(self):
        self.assertNotIn(", .", m.componer("")[0])

    def test_saludo_segun_la_hora(self):
        for momento, saludo in [("mañana", "buenos días"), ("tarde", "buenas tardes"), ("noche", "buenas noches")]:
            with self.subTest(momento), mock.patch.object(m, "_momento", return_value=momento):
                self.assertIn(saludo, m.componer("Wesly")[0].lower())

class PreguntarAntesDeEnviar(unittest.TestCase):
    """redactar_mensaje no envía: muestra el texto entre comillas y pregunta. Solo un "sí" envía."""
    PERSONA = {"nombre": "Wesly Johan Gonzalez Garcia", "correo": "wesly@carga.com.co", "cargo": ""}

    def redactar(self, **kwargs):
        carpeta = tempfile.TemporaryDirectory()  # el registro de conversaciones va a un archivo de prueba
        self.addCleanup(carpeta.cleanup)
        for parche in (mock.patch.object(m, "buscar", return_value=self.PERSONA),
                       mock.patch.object(m, "_momento", return_value="mañana"),
                       mock.patch.object(m, "CONVERSACIONES", Path(carpeta.name) / "c.json")):
            parche.start()
        self.envio = mock.patch.object(m, "_enviar_teams", return_value="Enviado, señor.").start()
        self.addCleanup(mock.patch.stopall)
        m.redactar_mensaje("Wesly", CUERPO, **kwargs)
        return skills.pregunta_hecha()

    def test_muestra_el_mensaje_entre_comillas_y_pregunta(self):
        pregunta = self.redactar()
        texto = pregunta.split('"')[1]
        self.assertTrue(pregunta.startswith("Este es el mensaje para Wesly Johan Gonzalez Garcia por Teams"))
        self.assertTrue(pregunta.endswith("¿Desea que lo envíe, señor?"))
        # primer mensaje: saludo + cuerpo; las gracias y la despedida van al terminar
        self.assertEqual((cuantas(texto, SALUDOS), cuantas(texto, GRACIAS), cuantas(texto, DESPEDIDAS),
                          texto.count(FIRMA), texto.count(CUERPO)), (1, 0, 0, 1, 1), texto)
        self.envio.assert_not_called()  # todavía no se envía nada
        self.assertIsNone(skills.pregunta_hecha())  # la pregunta se muestra una sola vez

    def test_si_envia_una_sola_vez(self):
        for respuesta in ["sí", "Sí, envíalo", "dale", "ok Jarvis"]:
            with self.subTest(respuesta):
                self.redactar()
                self.assertEqual(skills.responder_pregunta(respuesta), "Enviado, señor.")
                self.envio.assert_called_once()
                self.assertIsNone(skills.responder_pregunta("sí"))  # un segundo "sí" ya no envía nada

    def test_no_cancela_sin_enviar(self):
        for respuesta in ["no", "No, cancela", "mejor no"]:
            with self.subTest(respuesta):
                self.redactar()
                self.assertIn("No lo envío", skills.responder_pregunta(respuesta))
                self.envio.assert_not_called()

    def test_otra_cosa_descarta_la_pregunta_y_va_al_modelo(self):
        self.redactar()
        self.assertIsNone(skills.responder_pregunta("cámbiale el jueves por el viernes"))
        self.assertIsNone(skills.responder_pregunta("sí"))
        self.envio.assert_not_called()

class EtapasDeLaConversacion(unittest.TestCase):
    """Saludo al empezar, solo el mensaje mientras sigue, gracias y despedida al terminar."""
    PERSONA = {"nombre": "Kevin Uribe Alvarez", "correo": "kevin@carga.com.co", "cargo": ""}

    def setUp(self):
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        for parche in (mock.patch.object(m, "buscar", return_value=self.PERSONA),
                       mock.patch.object(m, "_momento", return_value="mañana"),
                       mock.patch.object(m, "CONVERSACIONES", Path(carpeta.name) / "c.json"),
                       mock.patch.object(m, "_enviar_teams", return_value="Enviado, señor.")):
            parche.start()
        self.addCleanup(mock.patch.stopall)

    def enviar(self, cuerpo="", despedirse=False):
        """Redacta, responde "sí" y devuelve el texto que se envió."""
        respuesta = m.redactar_mensaje("Kevin", cuerpo, despedirse=despedirse)
        pregunta = skills.pregunta_hecha()
        if pregunta is None:
            return respuesta  # no redactó: la herramienta pidió más datos
        skills.responder_pregunta("sí")
        return pregunta.split('"')[1]

    def partes(self, texto):
        texto = texto.replace("Kevin", "Wesly")  # las frases de referencia están armadas con "Wesly"
        return (cuantas(texto, SALUDOS), cuantas(texto, GRACIAS), cuantas(texto, DESPEDIDAS), texto.count(FIRMA))

    def test_saludo_seguimiento_y_despedida(self):
        primero = self.enviar("Necesito el reporte de combustible de octubre.")
        self.assertEqual(self.partes(primero), (1, 0, 0, 1), primero)
        segundo = self.enviar("También necesito el de septiembre.")
        self.assertEqual(segundo, "También necesito el de septiembre. Att: J.A.R.V.I.S.")  # sin saludo de nuevo
        ultimo = self.enviar(despedirse=True)
        self.assertEqual(self.partes(ultimo), (0, 1, 1, 1), ultimo)
        otra = self.enviar("Una cosa más.")  # después de despedirse, vuelve a empezar con saludo
        self.assertEqual(self.partes(otra), (1, 0, 0, 1), otra)

    def test_al_dia_siguiente_vuelve_a_saludar(self):
        self.enviar("Necesito el reporte.")
        with mock.patch.object(m, "date") as fecha:
            fecha.today.return_value = "2099-01-01"
            texto = self.enviar("¿Ya lo tiene?")
        self.assertEqual(self.partes(texto), (1, 0, 0, 1), texto)

    def test_despedirse_sin_haber_saludado_va_completo(self):
        texto = self.enviar("Necesito el reporte.", despedirse=True)
        self.assertEqual(self.partes(texto), (1, 1, 1, 1), texto)

    def test_seguimiento_sin_nada_que_decir_pregunta(self):
        self.enviar("Necesito el reporte.")
        self.assertIn("qué quiere decirle", self.enviar(""))

    def test_si_no_lo_envia_no_cambia_la_etapa(self):
        m.redactar_mensaje("Kevin", "Necesito el reporte.")
        skills.pregunta_hecha()
        skills.responder_pregunta("no")
        texto = self.enviar("Necesito el reporte.")
        self.assertEqual(self.partes(texto), (1, 0, 0, 1), texto)  # sigue tocando el saludo (y la firma, siempre)

    def test_quita_saludos_y_despedidas_que_el_modelo_mete_en_el_cuerpo(self):
        cuerpo = ("Le escribo para saludarle cordialmente. Espero que se encuentre muy bien. Necesito el "
                  "reporte. El señor Paez se despide cordialmente de usted. Su ayuda es muy valiosa; "
                  "muchas gracias de antemano.")
        self.assertEqual(m.limpiar_cuerpo(cuerpo), "Necesito el reporte.")
        self.assertEqual(m.limpiar_cuerpo("Le escribo para agradecerle su ayuda con los indicadores."),
                         "Le escribo para agradecerle su ayuda con los indicadores.")

class MensajeAMiMismo(unittest.TestCase):
    """'Envíame…', 'a mí mismo', 'al señor Paez' → su propio chat, con saludo y despedida para él."""

    def test_reconoce_al_propio_usuario(self):
        from skills.mensajes.scripts import personas
        for texto in ["yo", "mí", "a mí mismo", "para el señor Paez", "el señor Paez", "señor Paez", "Paez"]:
            with self.subTest(texto):
                self.assertTrue(personas._es_yo(texto))
        for texto in ["Wesly", "señor Gómez", "Andrés", "para Wesly"]:
            with self.subTest(texto):
                self.assertFalse(personas._es_yo(texto))

    def test_le_habla_al_senor_sin_gracias_ni_despedida_de_parte_suya(self):
        with mock.patch.object(m, "_momento", return_value="tarde"):
            partes = m.componer("Dave", "Le recuerdo enviar el informe de flota a las 3.", a_mi=True)
        texto = " ".join(partes)
        self.assertTrue(partes[0].startswith("Buenas tardes, señor Paez."), texto)
        self.assertIn(partes[2], m.DESPEDIDAS_A_MI)
        self.assertEqual(partes[3], m.firma())
        self.assertEqual(cuantas(texto, GRACIAS), 0)
        self.assertNotIn("se despide", texto)
        self.assertEqual(texto.count("señor Paez"), 1)

class RespuestasSiNo(unittest.TestCase):
    """Cómo se interpreta la respuesta a "¿Desea que lo envíe?"."""

    def respuesta(self, texto):
        skills.preguntar("¿Lo envío?", lambda: "SI", lambda: "NO")
        skills.pregunta_hecha()  # como brain: la pregunta se le muestra al usuario
        return skills.responder_pregunta(texto)

    def test_afirmaciones(self):
        for texto in ["sí", "Sí, envíalo", "dale", "dale pues", "hágale", "de una", "ok Jarvis", "sí señor",
                      "sí, porque no?", "porque no", "¿por qué no?", "está bien, porque no?", "bueno, porque no",
                      "cómo no", "claro que sí", "por supuesto", "sin problema", "así está bien", "me parece bien",
                      "vale", "listo, envíalo por favor"]:
            with self.subTest(texto):
                self.assertEqual(self.respuesta(texto), "SI")

    def test_negaciones(self):
        for texto in ["no", "No, cancela", "mejor no", "no lo envíes", "no, así no", "todavía no", "no gracias"]:
            with self.subTest(texto):
                self.assertEqual(self.respuesta(texto), "NO")

    def test_otra_cosa_va_al_modelo_con_contexto(self):
        for texto in ["sí, pero cámbiale el jueves por el viernes", "no, mejor mándaselo a Andrés", "qué hora es"]:
            with self.subTest(texto):
                self.assertIsNone(self.respuesta(texto))
                self.assertIn("NO se envió nada", skills.contexto_pregunta())
                self.assertEqual(skills.contexto_pregunta(), "")  # la nota va una sola vez

if __name__ == "__main__":
    unittest.main()
