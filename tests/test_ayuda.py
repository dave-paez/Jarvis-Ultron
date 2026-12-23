"""Pruebas del instructivo (skill ayuda). Ejecutar desde la carpeta de Jarvis:
    python -m unittest tests.test_ayuda -v"""
import unittest
from unittest import mock

import skills
from skills import PAQUETES, SKILLS, sin_tildes
from skills.ayuda.scripts import ayuda

def _activa(frase):
    return [n for n, s in SKILLS.items() if s["siempre_que"] and s["siempre_que"].search(sin_tildes(frase))]

def _pedir(frase):
    with mock.patch.dict(skills.usuario, {"texto": frase}), mock.patch.object(ayuda, "responder_directo"):
        return ayuda.instructivo()

class Instructivo(unittest.TestCase):
    def test_cada_skill_trae_titulo_y_comandos(self):
        for nombre, p in PAQUETES.items():
            if nombre == "_voz" or not p["herramientas"]:
                continue
            with self.subTest(skill=nombre):
                self.assertNotEqual(p["titulo"], nombre, "falta 'titulo:' en su SKILL.md")
                self.assertGreaterEqual(len(p["comandos"]), 2, "faltan 'comandos:' en su SKILL.md")

    def test_frases_que_lo_piden(self):
        for frase in ["Jarvis, ¿qué puedes hacer?", "instructivo", "Ayuda", "ayuda de agenda", "comandos de música",
                      "¿qué puedes hacer con el clima?", "¿cuáles son tus comandos?", "dame la lista de comandos"]:
            with self.subTest(frase=frase):
                self.assertEqual(_activa(frase), ["instructivo"])
        for frase in ["necesito ayuda con el excel del consumo de octubre", "ayúdame a redactar un mensaje para Kevin"]:
            with self.subTest(frase=frase):
                self.assertNotIn("instructivo", _activa(frase))  # eso es una tarea, no pedir el instructivo

    def test_general_trae_todas_las_skills(self):
        texto = _pedir("Jarvis, ¿qué puedes hacer?")
        for nombre, p in PAQUETES.items():
            if p.get("comandos") and nombre != "ayuda":
                with self.subTest(skill=nombre):
                    self.assertIn(p["titulo"], texto)
        self.assertIn("«ayuda de agenda»", texto)

    def test_detalle_de_una_skill(self):
        casos = {"ayuda de agenda": "agenda", "comandos de música": "musica", "¿qué puedes hacer con Power BI?": "powerbi",
                 "comandos de inglés": "aprender", "ayuda con el clima": "clima", "ayuda de mensajes": "mensajes",
                 "¿qué puedes hacer en Excel?": "excel"}
        for frase, carpeta in casos.items():
            with self.subTest(frase=frase):
                texto = _pedir(frase)
                self.assertTrue(texto.startswith(PAQUETES[carpeta]["titulo"]), texto[:80])
                for comando in PAQUETES[carpeta]["comandos"]:
                    self.assertIn(f"«{comando}»", texto)
                self.assertNotIn("del usuario", texto)  # le habla a usted, no al modelo

    def test_ningun_ejemplo_dispara_la_herramienta_de_otra_skill(self):
        """Los comandos del instructivo deben llevar a SU skill: si un ejemplo de agenda pusiera música, el
        instructivo enseñaría algo que no funciona."""
        for nombre, p in PAQUETES.items():
            for comando in p.get("comandos", []):
                activadas = _activa(comando)
                with self.subTest(skill=nombre, comando=comando):
                    ajenas = [h for h in activadas if SKILLS[h]["paquete"] != nombre]
                    self.assertEqual(ajenas, [], f"«{comando}» activa {ajenas}")

    def test_los_ejemplos_rapidos_si_responden_al_instante(self):
        """Los que el instructivo promete al instante (los resuelve el código) deben activar su herramienta."""
        casos = {"Jarvis, dame el resumen del día": "resumen_del_dia", "¿Tengo mensajes sin leer en Teams?": "mensajes_sin_leer",
                 "Jarvis, estoy cansado": "musica_para_relajarse", "¿Qué canciones tengo para relajarme?": "ver_musica_relajarse",
                 "¿Cuál es la palabra del día?": "palabra_del_dia", "Hazme un quiz de inglés": "quiz_ingles",
                 "¿Cómo voy en inglés?": "progreso_ingles", "Cuéntame un dato curioso": "dato_curioso"}
        for frase, herramienta in casos.items():
            with self.subTest(frase=frase):
                self.assertIn(herramienta, _activa(frase))

if __name__ == "__main__":
    unittest.main()
