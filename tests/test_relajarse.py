"""Pruebas de la música para relajarse. Ejecutar desde la carpeta de Jarvis:
    python -m unittest tests.test_relajarse -v
No usan internet ni abren Edge: YouTube y el reproductor se simulan."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import skills
from skills import sin_tildes
from skills.musica.scripts import relajarse

VIDEOS = {"clair de lune": ("AAAAAAAAAAA", "Debussy - Clair de Lune"),
          "weightless de marconi union": ("BBBBBBBBBBB", "Marconi Union - Weightless"),
          "river flows in you": ("CCCCCCCCCCC", "Yiruma - River Flows in You"),
          "cancion rara": ("DDDDDDDDDDD", "Video que no tiene nada que ver")}

def _buscar(busqueda):
    if sin_tildes(busqueda) not in VIDEOS:
        raise LookupError("nada")
    return VIDEOS[sin_tildes(busqueda)]

class Relajarse(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        mock.patch.object(relajarse, "LISTA", Path(tempfile.mkdtemp()) / "musica_relajarse.json").start()
        mock.patch.object(relajarse.musica, "_buscar", side_effect=_buscar).start()
        self.reproducir = mock.patch.object(relajarse.musica, "_reproducir",
                                            side_effect=lambda edge, url, titulo: f"Sonando: {titulo}").start()
        mock.patch.object(relajarse.musica, "EDGE", [mock.Mock(exists=lambda: True)]).start()
        self.directa = mock.patch.object(relajarse, "responder_directo").start()

    def test_frases_que_la_ponen(self):
        patron = skills.SKILLS["musica_para_relajarse"]["siempre_que"]
        for frase in ["Jarvis, estoy cansado", "jarvis estoy muy cansada", "Jarvis, quiero relajarme",
                      "necesito descansar un rato", "ponme mi música para relajarme", "uff, estoy agotado",
                      "me siento estresado", "modo relax"]:
            with self.subTest(frase=frase):
                self.assertTrue(patron.search(sin_tildes(frase)))
        for frase in ["agrega a mi música para relajarme Clair de Lune", "¿qué canciones tengo para relajarme?",
                      "quita Weightless de mi música para relajarme", "ponme salsa", "el informe está cansón"]:
            with self.subTest(frase=frase):
                self.assertFalse(patron.search(sin_tildes(frase)))

    def test_agregar_ver_y_quitar(self):
        texto = relajarse.lista_relajarse("agregar", "Clair de Lune, Weightless de Marconi Union y River Flows in You")
        self.assertIn("Ya tiene 3 canciones", texto)
        self.assertIn("Ya estaban", relajarse.lista_relajarse("agregar", "Clair de Lune"))  # no la repite
        self.assertIn("Revise si son las que quería", relajarse.lista_relajarse("agregar", "cancion rara"))
        self.assertIn("No encontré en YouTube", relajarse.lista_relajarse("agregar", "no existe"))
        self.assertIn("4. Video que no tiene nada que ver", relajarse.lista_relajarse("ver"))
        self.assertIn("Quedan 3", relajarse.lista_relajarse("quitar", "4"))            # por número
        self.assertIn("Marconi Union - Weightless", relajarse.lista_relajarse("quitar", "weightless"))  # por nombre
        self.assertNotIn("Weightless", relajarse.lista_relajarse("ver"))

    def test_estoy_cansado_pone_todas_en_orden_aleatorio(self):
        relajarse.lista_relajarse("agregar", "Clair de Lune, Weightless de Marconi Union, River Flows in You")
        ordenes = set()
        for _ in range(30):
            relajarse.musica_para_relajarse()
            url = self.reproducir.call_args.args[1]
            ids = url.split("video_ids=")[1].split(",")
            self.assertEqual(sorted(ids), ["AAAAAAAAAAA", "BBBBBBBBBBB", "CCCCCCCCCCC"])  # todas, sin repetir
            ordenes.add(tuple(ids))
        self.assertGreater(len(ordenes), 1)  # el orden cambia
        self.assertIn("3 canciones en orden aleatorio", self.directa.call_args.args[0])  # se dice al instante

    def _activa(self, frase):
        """Qué herramientas sin parámetros dispara el código con esta frase (como hace brain)."""
        return [n for n, s in skills.SKILLS.items() if s["siempre_que"] and s["siempre_que"].search(sin_tildes(frase))]

    def test_caso_real_cuantas_canciones_muestra_la_lista_no_la_pone(self):
        """13/11: '¿cuántas canciones hay en mi música para relajarme?' ponía la música."""
        for frase in ["cuantas canciones hay en mi musica para relajarme?", "¿Qué canciones tengo para relajarme?",
                      "muéstrame mi música para relajarme", "dime la lista de música para relajarme"]:
            with self.subTest(frase=frase):
                self.assertEqual(self._activa(frase), ["ver_musica_relajarse"])
        self.assertEqual(self._activa("Jarvis, estoy cansado"), ["musica_para_relajarse"])

    def test_ver_la_lista_y_poner_una_por_numero(self):
        relajarse.lista_relajarse("agregar", "Clair de Lune, Weightless de Marconi Union, River Flows in You")
        texto = relajarse.ver_musica_relajarse()
        self.assertIn("Señor, tiene 3 canciones en su música para relajarse:\n1. Debussy - Clair de Lune", texto)
        self.assertIn("¿Quiere que le ponga alguna en particular?", texto)
        self.assertEqual(self._activa("pon la 2"), ["poner_cancion_elegida"])
        with mock.patch.dict(skills.usuario, {"texto": "pon la 2"}):
            texto = relajarse.poner_cancion_elegida()
        ids = self.reproducir.call_args.args[1].split("video_ids=")[1].split(",")
        self.assertEqual(ids[0], "BBBBBBBBBBB")  # la 2 suena primero…
        self.assertEqual(sorted(ids), ["AAAAAAAAAAA", "BBBBBBBBBBB", "CCCCCCCCCCC"])  # …y luego las demás, sin repetir
        self.assertIn("Sonando: Marconi Union - Weightless", texto)

    def test_poner_una_por_nombre(self):
        relajarse.lista_relajarse("agregar", "Clair de Lune, River Flows in You")
        relajarse.lista_relajarse("poner", "river flows")
        self.assertTrue(self.reproducir.call_args.args[1].split("video_ids=")[1].startswith("CCCCCCCCCCC"))
        self.assertIn("no está en su música para relajarse", relajarse.lista_relajarse("poner", "Thunderstruck"))

    def test_pon_la_2_solo_si_acaba_de_ver_la_lista(self):
        relajarse.lista_relajarse("agregar", "Clair de Lune")
        relajarse._mostrada["hasta"] = 0
        with mock.patch.dict(skills.usuario, {"texto": "pon la 2"}):
            self.assertIn("No aplica", relajarse.poner_cancion_elegida())
        self.reproducir.assert_not_called()
        for frase in ["ponme una canción de salsa", "pon la reunión a las 2 de la tarde"]:  # no es elegir de la lista
            with self.subTest(frase=frase):
                self.assertNotIn("poner_cancion_elegida", self._activa(frase))

    def test_sin_canciones_explica_como_agregarlas(self):
        texto = relajarse.musica_para_relajarse()
        self.assertIn("agrega a mi música para relajarme", texto)
        self.reproducir.assert_not_called()

if __name__ == "__main__":
    unittest.main()
