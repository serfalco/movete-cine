import sys
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import generar_html as gh  # noqa: E402

CINES = [
    {"cine": "Cinema City", "direccion": "50 Nº 723", "peliculas": [
        {"titulo": "Mortal Kombat 2", "idioma": "cast.", "formato": "3D", "horarios": ["20:50", "14:00", "00:30"],
         "tmdb": {"tmdb_id": 1, "titulo": "Mortal Kombat II", "anio": "2026"}},
        {"titulo": "Sin horarios", "idioma": "", "formato": "", "horarios": []},
    ]},
    {"cine": "Select", "direccion": "", "peliculas": [
        {"titulo": "Otra", "idioma": "subt.", "formato": "", "horarios": ["13:30"]},
    ]},
]


class PorHorarioTests(unittest.TestCase):
    def test_filas_ordenadas_y_madrugada_al_final(self):
        filas = gh.filas_por_horario(CINES)
        self.assertEqual([f["titulo"] for f in filas], ["Otra", "Mortal Kombat 2"])
        self.assertEqual(filas[1]["horas"], ["14:00", "20:50", "00:30"])

    def test_bloque_con_link_a_ficha_y_badges(self):
        html = gh.bloque_por_horario(CINES)
        self.assertIn('id="por-horario"', html)
        self.assertIn('data-horas="14:00,20:50,00:30"', html)
        self.assertIn("/cine/pelis/", html)
        self.assertIn("Subtitulada", html)
        self.assertNotIn("Sin horarios", html)

    def test_sin_funciones_no_hay_bloque(self):
        self.assertEqual(gh.bloque_por_horario([]), "")

    def test_sinopsis_corta_solo_si_hay_ficha(self):
        larga = "palabra " * 60
        self.assertIn("…", gh.sinopsis_html({"sinopsis": larga, "tmdb_id": 1}))
        self.assertNotIn("…", gh.sinopsis_html({"sinopsis": larga}))

    def test_pagina_completa(self):
        html = gh.generar(CINES, [], datetime(2026, 12, 10))
        self.assertIn('href="#por-horario"', html)
        self.assertLess(html.index('id="por-horario"'), html.index('id="cine-tradicional"'))


if __name__ == "__main__":
    unittest.main()
