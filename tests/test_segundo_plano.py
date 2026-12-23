"""Pruebas de 'trabajar en segundo plano' (leer Teams u Outlook sin sacar al usuario de Jarvis).
Ejecutar desde la carpeta de Jarvis:  python -m unittest tests.test_segundo_plano -v"""
import time
import unittest
from unittest import mock

from skills import segundo_plano

class SegundoPlano(unittest.TestCase):
    def setUp(self):
        segundo_plano._libre_desde = 0.0

    def test_no_se_achica_mientras_trabaja_ni_justo_despues(self):
        with mock.patch.object(segundo_plano, "_al_frente"):
            self.assertFalse(segundo_plano.ocupado())
            with segundo_plano.trabajando():
                self.assertTrue(segundo_plano.ocupado())
            self.assertTrue(segundo_plano.ocupado())  # el aviso de "perdió el foco" llega tarde
        segundo_plano._libre_desde = time.time() - 1
        self.assertFalse(segundo_plano.ocupado())

    def test_devuelve_el_foco_aunque_falle(self):
        with mock.patch.object(segundo_plano._user32, "GetForegroundWindow", return_value=42), \
                mock.patch.object(segundo_plano, "_al_frente") as al_frente:
            with self.assertRaises(RuntimeError):
                with segundo_plano.trabajando():
                    raise RuntimeError("Teams no respondió")
        al_frente.assert_called_once_with(42)  # la ventana que estaba al frente (Jarvis) vuelve
        self.assertEqual(segundo_plano._activos, 0)

if __name__ == "__main__":
    unittest.main()
