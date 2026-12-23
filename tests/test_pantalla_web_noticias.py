"""Pruebas de las skills pantalla, web y noticias. Ejecutar desde la carpeta de Jarvis:
    python -m unittest tests.test_pantalla_web_noticias -v
No usan internet ni capturan la pantalla: todo se simula."""
import unittest
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from unittest import mock

import skills
from skills.noticias.scripts import noticias
from skills.pantalla.scripts import pantalla
from skills.web.scripts import web

DDG = """
<div class="result results_links results_links_deep web-result ">
  <a rel="nofollow" class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fwww.minenergia.gov.co%2Facpm&amp;rut=x">Precio del <b>ACPM</b></a>
  <a class="result__snippet" href="x">El galón de ACPM cuesta <b>$10.500</b> en noviembre.</a>
</div>
<div class="result results_links results_links_deep web-result ">
  <a rel="nofollow" class="result__a" href="https://duckduckgo.com/y.js?ad=1">Anuncio</a>
</div>"""
BING = '<li class="b_algo"><h2><a href="https://www.mintransporte.gov.co/x">Pico y placa</a></h2><p>Medidas 2026</p></li>'

class Web(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        mock.patch.object(web, "_nombres_de_compañeros", return_value=[("wesly", "johan"), ("kevin", "uribe")]).start()
        mock.patch.dict(skills.usuario, {"texto": ""}).start()

    def test_no_salen_datos_de_carga(self):
        casos = {"mantenimiento placa TTX123": "placa", "mantenimiento TTX-123": "placa",
                 "correo de kevin@carga.com.co": "correo", "cédula 1037654321": "número largo",
                 "factura 1.250.000 proveedor": "número largo", "evaluación de Wesly Johan": "compañero"}
        for consulta, motivo in casos.items():
            with self.subTest(consulta):
                self.assertIn(motivo, web.dato_privado(consulta))
        for libre in ["precio ACPM Colombia 2026", "qué es un KPI", "pico y placa Medellín", "Kevin Costner películas"]:
            with self.subTest(libre):
                self.assertIsNone(web.dato_privado(libre))

    def test_buscar_bloqueado_no_llega_a_internet(self):
        with mock.patch.object(web, "descargar") as red:
            self.assertIn("No la busqué", web.buscar_web("revisión técnica placa ABC123"))
        red.assert_not_called()

    def test_duckduckgo_y_anuncios(self):
        with mock.patch.object(web, "descargar", return_value=(DDG, "text/html")):
            texto = web.buscar_web("precio ACPM")
        self.assertIn("Precio del ACPM (minenergia.gov.co)", texto)
        self.assertIn("El galón de ACPM cuesta $10.500 en noviembre.", texto)
        self.assertIn("https://www.minenergia.gov.co/acpm", texto)  # la dirección real, no la de DuckDuckGo
        self.assertNotIn("Anuncio", texto)

    def test_si_duckduckgo_no_responde_usa_bing(self):
        with mock.patch.object(web, "descargar", side_effect=[OSError("bloqueado"), (BING, "text/html")]):
            self.assertIn("Resultados de Bing", web.buscar_web("pico y placa"))

    def test_leer_solo_paginas_buscadas_o_del_usuario_y_publicas(self):
        self.assertIn("Solo leo páginas", web.leer_pagina("https://malo.example/?d=secreto"))
        with mock.patch.dict(skills.usuario, {"texto": "lee http://127.0.0.1:8765/api/chat"}):
            self.assertIn("no es una página pública", web.leer_pagina("http://127.0.0.1:8765/api/chat"))
        web._urls_vistas.add("https://www.ejemplo.co/nota")
        pagina = ("<html><title>Nota</title><nav>Menú</nav><script>x()</script><p>El ACPM sube 200 pesos.</p>"
                  "<footer>Pie</footer></html>")
        with mock.patch.object(web, "_direccion_publica", return_value=True), \
                mock.patch.object(web, "descargar", return_value=(pagina, "text/html; charset=utf-8")):
            texto = web.leer_pagina("https://www.ejemplo.co/nota")
        self.assertIn("«Nota»", texto)
        self.assertIn("El ACPM sube 200 pesos.", texto)
        for basura in ("Menú", "x()", "Pie"):
            self.assertNotIn(basura, texto)

def _rss(*items):
    cuerpo = "".join(f"<item><title>{t} - {f}</title><link>https://n/{i}</link><source>{f}</source>"
                     f"<pubDate>{format_datetime(fecha)}</pubDate></item>" for i, (t, f, fecha) in enumerate(items))
    return f"<rss><channel>{cuerpo}</channel></rss>"

class Noticias(unittest.TestCase):
    def setUp(self):
        noticias._cache.clear()

    def test_ordena_quita_repetidas_y_viejas(self):
        ahora = datetime.now(timezone.utc)
        rss = _rss(("Suben los peajes", "El Tiempo", ahora - timedelta(days=1)),
                   ("Suben los peajes", "Semana", ahora - timedelta(days=1)),  # la misma noticia en otro medio
                   ("Paro camionero anunciado", "Caracol", ahora - timedelta(hours=3)),
                   ("Noticia vieja", "El Tiempo", ahora - timedelta(days=40)))
        with mock.patch.object(noticias, "descargar", return_value=(rss, "application/xml")):
            texto = noticias.noticias_sector(tema="peajes")
        self.assertIn("sobre «peajes»", texto)
        self.assertLess(texto.index("Paro camionero"), texto.index("Suben los peajes"))  # la más reciente primero
        self.assertEqual(texto.count("Suben los peajes"), 1)
        self.assertNotIn("Noticia vieja", texto)
        self.assertIn("Caracol: Paro camionero anunciado", texto)  # sin el " - Caracol" repetido
        self.assertEqual(skills.respuesta_directa(), texto)  # se dice tal cual: el modelo no la reescribe

    def test_misma_historia_en_varios_medios_cuenta_una_vez(self):
        ahora = datetime.now(timezone.utc)
        rss = _rss(("Gobierno mantiene el precio del ACPM en noviembre", "El Tiempo", ahora - timedelta(hours=30)),
                   ("ACPM no sube: el gobierno mantiene el precio en noviembre", "Semana", ahora - timedelta(hours=28)),
                   ("Precio del ACPM se mantiene en noviembre, dice el gobierno", "Pulzo", ahora - timedelta(hours=29)),
                   ("Ataques a peajes en el Valle", "Caracol", ahora - timedelta(hours=40)),
                   ("Ataque con explosivo en un peaje del Valle", "La FM", ahora - timedelta(hours=41)),
                   ("Nueva ruta turística a Girardot", "Semana", ahora - timedelta(hours=2)))
        with mock.patch.object(noticias, "descargar", return_value=(rss, "application/xml")):
            lista = noticias.importantes(3)
            texto = noticias.noticias_sector()  # dentro del mock: la prueba no debe salir a internet
        self.assertEqual([h["medios"] for h in lista], [3, 2, 1])  # la más cubierta pesa más que la más nueva
        self.assertIn("y 2 medios más", noticias._linea(lista[0]))
        self.assertEqual(texto.count("ACPM"), 1)  # no se repite la misma noticia de 3 medios

    def test_sin_conexion(self):
        with mock.patch.object(noticias, "descargar", side_effect=OSError("sin red")):
            self.assertIn("No pude consultar", noticias.noticias_sector())

    def test_tema_con_datos_privados(self):
        with mock.patch.object(noticias, "descargar") as red:
            self.assertIn("No lo busqué", noticias.noticias_sector(tema="accidente placa XYZ789"))
        red.assert_not_called()

class Pantalla(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        mock.patch.object(pantalla, "ventanas", return_value=[(1, "Error - Microsoft Excel"), (2, "Bandeja - Outlook")]).start()
        self.capturar = mock.patch.object(pantalla, "_capturar_ventana", return_value="imagen").start()
        mock.patch.object(pantalla, "_reconocer", return_value="Error: no se encuentra la referencia\n#¡REF!").start()

    def test_lee_la_ventana_de_detras_de_jarvis(self):
        texto = pantalla.leer_pantalla()
        self.assertIn("la ventana «Error - Microsoft Excel» (2 líneas)", texto)
        self.capturar.assert_called_once_with(1)

    def test_por_titulo(self):
        pantalla.leer_pantalla(titulo="outlook")
        self.capturar.assert_called_once_with(2)
        self.assertIn("No encontré esa ventana («Teams»)", pantalla.leer_pantalla(titulo="Teams"))

    def test_jarvis_no_se_lee_a_si_mismo(self):
        self.assertIn("J.A.R.V.I.S.", pantalla.IGNORAR_TITULOS)

if __name__ == "__main__":
    unittest.main()
