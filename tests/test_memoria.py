"""Pruebas de la memoria. Ejecutar desde la carpeta de Jarvis:
    python -m unittest tests.test_memoria -v
Usan un archivo temporal: no tocan memoria.json."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from skills.memoria.scripts import memoria as m

class Olvidar(unittest.TestCase):
    def setUp(self):
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        for parche in (mock.patch.object(m, "ARCHIVO", Path(carpeta.name) / "m.json"),
                       mock.patch.object(m, "_borrados", [])):
            parche.start()
        self.addCleanup(mock.patch.stopall)

    def test_dos_cosas_en_un_mismo_dato(self):
        """El caso real: se guardó 'color y videojuegos' junto y luego pidió olvidar las dos."""
        m.recordar("Su color favorito es el rojo y le gustan los videojuegos")
        self.assertIn("«Su color favorito es el rojo y le gustan los videojuegos»", m.olvidar("color favorito"))
        self.assertIn("Ya estaba borrado", m.olvidar("videojuegos"))
        self.assertEqual(m.cargar(), [])

    def test_sin_importar_tildes_ni_espacios(self):
        m.recordar("Le gustan los videojuegos")
        m.recordar("Trabaja en el área de flota")
        self.assertIn("Borrado", m.olvidar("Video juegos"))
        self.assertIn("Borrado", m.olvidar("AREA"))
        self.assertEqual(m.cargar(), [])

    def test_lo_que_nunca_estuvo(self):
        self.assertIn("No hay nada sobre 'perros'", m.olvidar("perros"))

class FechasEnLaMemoria(unittest.TestCase):
    """'Mi cumpleaños es el 26 de septiembre' → Jarvis lo dice solo ese día, cada año."""

    def setUp(self):
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.dir = Path(carpeta.name)
        from skills.recordatorios.scripts import recordatorios as r
        self.r = r
        self.avisos = []
        for parche in (mock.patch.object(m, "ARCHIVO", self.dir / "m.json"),
                       mock.patch.object(r, "AVISOS_MEMORIA", self.dir / "avisos.json"),
                       mock.patch.object(r, "notificar"), mock.patch.object(r, "hablar"),
                       mock.patch.object(r, "avisar", self.avisos.append)):
            parche.start()
        self.addCleanup(mock.patch.stopall)

    def test_reconoce_fechas_como_las_dice_el_usuario(self):
        casos = {"Su cumpleaños es el 26 de septiembre": [(9, 26)],
                 "Su cumpleaños es el 26 de sptiembre": [(9, 26)],  # mal escrito
                 "Su cumpleaños es el 26 sept": [(9, 26)],
                 "El aniversario de la empresa es el 3/5": [(5, 3)],  # día/mes, como en Colombia
                 "El cumpleaños de su mamá es el 29 de febrero": [(2, 29)],
                 "Le gusta el café": [], "Tiene 3 meses en la empresa": [], "Llega el 31 de abril": []}
        for dato, esperado in casos.items():
            with self.subTest(dato):
                self.assertEqual(m.fechas(dato), esperado)

    def test_recordar_avisa_que_lo_dira_ese_dia(self):
        self.assertIn("26 de septiembre", m.recordar("Su cumpleaños es el 26 de septiembre"))
        self.assertNotIn("recordará", m.recordar("Le gusta el café"))

    def test_avisa_el_dia_una_sola_vez(self):
        from datetime import date
        m.recordar("Su cumpleaños es el 26 de septiembre")
        m.recordar("El cumpleaños de Wesly es el 27 de septiembre")
        self.assertEqual(self.r.revisar_fechas_memoria(date(2027, 9, 25)), [])
        self.assertEqual(self.r.revisar_fechas_memoria(date(2027, 9, 26)),
                         ["🎂 ¡Feliz cumpleaños, señor! Que tenga un excelente día."])
        self.assertEqual(self.r.revisar_fechas_memoria(date(2027, 9, 26)), [])  # cada 20 s: no se repite
        self.assertEqual(self.r.revisar_fechas_memoria(date(2027, 9, 27)),
                         ["📌 Señor, hoy es una fecha que tengo anotada: El cumpleaños de Wesly es el 27 de septiembre."])
        self.assertEqual(len(self.avisos), 2)
        self.assertEqual(len(self.r.revisar_fechas_memoria(date(2028, 9, 26))), 1)  # y al año siguiente otra vez

    def test_proximas_para_el_resumen(self):
        from datetime import date
        m.recordar("Su cumpleaños es el 26 de septiembre")
        self.assertEqual(m.fechas_proximas(date(2027, 9, 23)), [(date(2027, 9, 26), 3, "Su cumpleaños es el 26 de septiembre")])
        self.assertEqual(m.fechas_proximas(date(2027, 9, 1)), [])  # falta más de una semana
        self.assertEqual(m.fechas_proximas(date(2027, 12, 30), dias=300)[0][0], date(2028, 9, 26))  # año siguiente

if __name__ == "__main__":
    unittest.main()
