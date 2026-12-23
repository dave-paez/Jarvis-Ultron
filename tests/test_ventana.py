"""Pruebas del modo mini del HUD. Ejecutar desde la carpeta de Jarvis:
    python -m unittest tests.test_ventana -v
No abren Edge: las órdenes de DevTools y de Windows se simulan."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from nucleo import ventana

class ModoMini(unittest.TestCase):
    def setUp(self):
        self.v = ventana.Ventana(Path(tempfile.mkdtemp()), 8765)
        self.addCleanup(mock.patch.stopall)
        self.cdp = mock.patch.object(self.v, "_cdp", return_value={}).start()
        mock.patch.object(self.v, "_id_ventana", return_value=7).start()
        mock.patch.object(self.v, "_hwnd", return_value=123).start()
        mock.patch.object(self.v, "_esquina", return_value={"left": 1478, "top": 500, "width": 430, "height": 640}).start()
        self.pos = mock.patch.object(ventana._user32, "SetWindowPos").start()

    def test_achicar_sale_de_pantalla_completa_y_queda_encima(self):
        self.v.achicar()
        ordenes = self.cdp.call_args.args
        self.assertEqual(ordenes[0][1]["bounds"], {"windowState": "normal"})  # primero sale de pantalla completa
        self.assertEqual(ordenes[1][1]["bounds"]["width"], 430)                # luego el tamaño
        self.assertIs(self.pos.call_args.args[1], ventana.ENCIMA)  # encima de todo

    def test_agrandar_vuelve_a_pantalla_completa_y_deja_de_estar_encima(self):
        self.v.agrandar()
        self.assertIs(self.pos.call_args.args[1], ventana.NORMAL)
        self.assertEqual(self.cdp.call_args.args[0][1]["bounds"], {"windowState": "fullscreen"})

    def test_borra_el_puerto_viejo_antes_de_abrir(self):
        (self.v.perfil / "DevToolsActivePort").write_text("9999\n/devtools/browser/x")
        self.v.preparar()
        self.assertFalse((self.v.perfil / "DevToolsActivePort").exists())
        self.assertIn("--remote-debugging-port=0", self.v.argumentos())  # puerto al azar, no uno fijo

if __name__ == "__main__":
    unittest.main()
