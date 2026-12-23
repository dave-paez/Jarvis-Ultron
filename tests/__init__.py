"""Las pruebas comparan las frases de Jarvis, sin importar qué asistente tenga activo el usuario
(datos/identidad.json). Las de Ultron están en test_identidad.py."""
import os

os.environ["JARVIS_IDENTIDAD"] = "jarvis"
