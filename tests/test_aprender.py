"""Pruebas de la skill aprender (inglés y datos curiosos). Ejecutar desde la carpeta de Jarvis:
    python -m unittest tests.test_aprender -v
No hablan en voz alta ni tocan el progreso real: todo va a una carpeta temporal."""
import json
import re
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

import skills
from skills import sin_tildes
from skills.aprender.scripts import aprender

def _activa(frase):
    """Qué herramientas activa el código con esta frase (como hace brain)."""
    return [n for n, s in skills.SKILLS.items() if s["siempre_que"] and s["siempre_que"].search(sin_tildes(frase))]

class Banco(unittest.TestCase):
    def test_banco_completo_y_sin_repetidas(self):
        palabras = aprender._palabras()
        self.assertGreaterEqual(len(palabras), 200)
        self.assertEqual(len({w["en"].lower() for w in palabras}), len(palabras))
        for w in palabras:
            with self.subTest(palabra=w["en"]):
                self.assertTrue(all(w.get(k) for k in ("en", "pron", "es", "ej", "ej_es")))
                self.assertIn(w["tema"], ("trabajo", "dia"))
        temas = [w["tema"] for w in palabras]
        self.assertGreater(temas.count("trabajo"), 80)  # mezcla de trabajo y día a día
        self.assertGreater(temas.count("dia"), 80)
        self.assertGreaterEqual(len(aprender._datos()), 50)

class Aprender(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        mock.patch.object(aprender, "PROGRESO", Path(tempfile.mkdtemp()) / "aprender.json").start()
        self.voz = mock.patch.object(aprender, "_pronunciar").start()
        self.directa = mock.patch.object(aprender, "responder_directo").start()
        self.texto = mock.patch.dict(skills.usuario, {"texto": ""}).start()
        aprender._quiz.update(preguntas=[], i=0, aciertos=0, hasta=0.0)

    def decir(self, frase):
        """Como brain: corre la herramienta que el código activa con esa frase."""
        skills.usuario["texto"] = frase
        nombres = _activa(frase)
        self.assertEqual(len(nombres), 1, f"{frase!r} activó {nombres}")
        return skills.SKILLS[nombres[0]]["fn"]()

    def test_frases(self):
        casos = {"Jarvis, ¿cuál es la palabra del día?": "palabra_del_dia",
                 "dame otra palabra en inglés": "palabra_del_dia",
                 "hazme un quiz de inglés": "quiz_ingles", "practiquemos inglés": "quiz_ingles",
                 "¿cómo voy en inglés?": "progreso_ingles", "cuéntame un dato curioso": "dato_curioso",
                 "b": "responder_quiz", "la c": "responder_quiz", "terminar el quiz": "responder_quiz"}
        for frase, herramienta in casos.items():
            with self.subTest(frase=frase):
                self.assertEqual(_activa(frase), [herramienta])
        for frase in ["agenda una reunión el viernes a las 3", "ponme salsa", "a las 3 pm"]:
            with self.subTest(frase=frase):
                self.assertEqual(_activa(frase), [])

    def test_palabra_del_dia_es_la_misma_todo_el_dia_y_se_pronuncia(self):
        primera = self.decir("palabra del día")
        self.assertIn("🇺🇸 Palabra del día: **", primera)
        self.assertIn("se pronuncia «", primera)
        self.assertEqual(self.decir("palabra del día"), primera)  # no cambia en el día
        self.assertEqual(self.voz.call_count, 2)                   # y Jarvis la pronuncia
        self.assertNotEqual(self.decir("dame otra palabra en inglés").split("**")[1], primera.split("**")[1])

    def test_quiz_completo_con_repaso(self):
        texto = self.decir("hazme un quiz de inglés")
        self.assertIn("📝 Pregunta 1 de 5", texto)
        for n in range(5):
            q = aprender._quiz["preguntas"][aprender._quiz["i"]]
            letra = "abcd"[q["correcta"]] if n < 3 else "abcd"[(q["correcta"] + 1) % 4]  # 3 bien, 2 mal
            texto = self.decir(letra)
            self.assertTrue(texto.startswith("✅" if n < 3 else "❌"), texto)
        self.assertIn("🏁 Resultado: 3 de 5", texto)
        p = json.loads(aprender.PROGRESO.read_text(encoding="utf-8"))
        cajas = sorted(e["caja"] for e in p["palabras"].values())
        self.assertEqual(cajas, [0, 0, 1, 1, 1])  # las falladas vuelven a la caja 0 (se repasan mañana)
        self.assertIn("No aplica", self.decir("b"))  # sin quiz en curso, la letra no hace nada

    def test_las_falladas_vuelven_primero(self):
        hoy = date.today()
        p = aprender._progreso()
        p["palabras"]["deadline"] = {"caja": 0, "proxima": hoy.isoformat(), "aciertos": 0, "fallos": 2}
        aprender.guardar_json(aprender.PROGRESO, p)
        self.decir("hazme un quiz de inglés")
        self.assertIn("deadline", [q["palabra"] for q in aprender._quiz["preguntas"]])

    def test_cada_pregunta_tiene_una_sola_respuesta_correcta(self):
        for w in aprender._palabras():
            q = aprender._pregunta(w)
            with self.subTest(palabra=w["en"]):
                self.assertEqual(len(q["opciones"]), 4)
                self.assertEqual(len(set(q["opciones"])), 4)  # sin opciones repetidas
                if q["enunciado"].startswith("Complete"):
                    self.assertIn("_____", q["enunciado"])
                    self.assertNotIn(q["opciones"][q["correcta"]].lower(),
                                     re.sub("_____", "", q["enunciado"]).lower().split("«")[1])

    def test_terminar_y_progreso(self):
        self.decir("hazme un quiz de inglés")
        q = aprender._quiz["preguntas"][0]
        self.decir("abcd"[q["correcta"]])
        self.assertIn("Quiz terminado, señor: 1 de 1", self.decir("terminar el quiz"))
        texto = self.decir("¿cómo voy en inglés?")
        self.assertIn("Quiz: 1 de 1 correctas (100 %)", texto)
        self.assertIn("Racha: 1 día(s)", texto)

    def test_racha(self):
        hoy = date.today()
        p = {"dias": [(hoy - timedelta(days=d)).isoformat() for d in (1, 2, 3, 5)]}
        self.assertEqual(aprender._racha(p, hoy), 3)  # ayer, antier y el anterior (hoy aún no practica)

    def test_dato_curioso_y_resumen(self):
        texto = self.decir("cuéntame un dato curioso")
        self.assertTrue(texto.startswith("💡 Dato curioso, señor: "))
        self.assertIn(texto.split("señor: ")[1], aprender._datos())
        resumen = aprender.para_el_resumen()
        self.assertIn("🇺🇸 Palabra del día", resumen)
        self.assertIn("💡 Dato curioso:", resumen)

if __name__ == "__main__":
    unittest.main()
