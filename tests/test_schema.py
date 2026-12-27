import json
import re
import sys
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import generar_ficha as gf  # noqa: E402
import generar_html as gh  # noqa: E402

JUEVES = datetime(2026, 12, 24)
CINES = [{"cine": "Cinema City", "direccion": "50 Nº 723 - Te. 423-5456", "peliculas": [
    {"titulo": "Mortal Kombat 2", "horarios": ["20:50"],
     "tmdb": {"tmdb_id": 1, "titulo": "Mortal Kombat II", "anio": "2026", "director": "X"}},
    {"titulo": "Sin ficha", "horarios": ["14:00"]},
]}]
ALTERNATIVO = [{"titulo": "Nanawa", "fecha": "2026-12-26", "hora": "20:00",
                "espacio": "Cine Club Proyecciones Terrestres"},
               {"titulo": "Suelta", "fecha": "2026-12-27", "hora": "20:00", "espacio": "+ Info"}]


def ld(html):
    return [json.loads(m) for m in
            re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)]


class SchemaTests(unittest.TestCase):
    def test_peliculas_y_funciones_separadas(self):
        lista, funciones = ld(gh.render_schema_cine(CINES, ALTERNATIVO))
        pelis = [i["item"] for i in lista["itemListElement"]]
        self.assertEqual(pelis[0]["url"], "https://movete.info/cine/pelis/mortal-kombat-ii-2026/")
        self.assertNotIn("url", pelis[1])
        self.assertEqual({f["@type"] for f in funciones}, {"ScreeningEvent"})
        self.assertEqual(funciones[0]["location"]["address"]["streetAddress"],
                         "Calle 3, entre 66 y 67, Timbre 3")

    def test_mas_info_no_es_una_sala(self):
        _, funciones = ld(gh.render_schema_cine(CINES, ALTERNATIVO))
        self.assertEqual(funciones[1]["location"]["name"], "La Plata")
        self.assertNotIn("organizer", funciones[1])

    def test_ficha_sin_puntaje_ajeno(self):
        movie = ld(gf.render_schema_ficha({"titulo": "X", "score": 7.4, "votos": 400}, "u"))[0]
        self.assertNotIn("aggregateRating", movie)

    def test_indice_de_fichas_lista_las_que_estan_en_cartel(self):
        meta = {"titulo": "X", "slug": "x-2026", "anio": "2026", "poster": "", "generos": []}
        html = gf.render_indice([{**meta, "en_cartelera": True},
                                 {**meta, "slug": "vieja-2020", "en_cartelera": False}], JUEVES, 2026)
        items = ld(html)[0]["mainEntity"]["itemListElement"]
        self.assertEqual([i["url"] for i in items], ["https://movete.info/cine/pelis/x-2026/"])

    def test_sala_telefono_y_migas(self):
        bloques = ld(gh.generar(CINES, [], JUEVES, page_url="https://movete.info/cine/sala/cinema-city/",
                                sala="Cinema City"))
        sala = next(b for b in bloques if b["@type"] == "MovieTheater")
        self.assertEqual(sala["telephone"], "+54 221 423-5456")
        migas = next(b for b in bloques if b["@type"] == "BreadcrumbList")
        self.assertEqual([m["name"] for m in migas["itemListElement"]], ["MoVeTe", "Cine", "Cinema City"])

    def test_edicion_fechada_con_titulo_propio(self):
        def cabeza(url):
            html = gh.generar(CINES, [], JUEVES, page_url=url)
            return re.search(r"<title>.*?</title>\s*<meta name=\"description\"[^>]*>", html, re.S).group(0)
        vigente = cabeza("https://movete.info/cine/")
        fechada = cabeza("https://movete.info/cine/2026-12-24/")
        self.assertIn("del 24 al 30 de diciembre", fechada)
        self.assertNotEqual(vigente, fechada)

    def test_solo_la_edicion_fechada_enlaza_a_la_vigente(self):
        aviso = '<div class="edicion-vigente-bar"><a href="/cine/">'
        base = "https://movete.info/cine/"
        self.assertIn(aviso, gh.generar(CINES, [], JUEVES, page_url=base + "2026-12-24/"))
        self.assertNotIn(aviso, gh.generar(CINES, [], JUEVES, page_url=base))
        self.assertNotIn(aviso, gh.generar(CINES, [], JUEVES, page_url=base + "sala/cinema-city/", sala="Cinema City"))


if __name__ == "__main__":
    unittest.main()
