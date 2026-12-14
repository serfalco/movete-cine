import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import tmdb  # noqa: E402

HOY = date(2026, 12, 13)


def r(titulo, anio, original=""):
    return {"title": titulo, "original_title": original or titulo, "release_date": f"{anio}-05-01"}


class ElegirResultadoTests(unittest.TestCase):
    def elegir(self, titulo, resultados, alias=None):
        return tmdb._elegir_resultado(resultados, tmdb._claves(titulo, alias), HOY)

    def test_titulo_parecido_y_viejo_no_entra(self):
        self.assertIsNone(self.elegir("La Psicópata", [r("El Psicópata - El Triángulo de la Muerte", 2008)]))
        self.assertIsNone(self.elegir("Godzilla Minus Zero", [r("Godzilla Minus One", 2023)]))

    def test_estreno_reciente_con_otro_titulo_entra(self):
        res = [r("Ju-on viejo", 2014), r("La otra madre", 2026, "Other Mommy")]
        self.assertEqual(self.elegir("Madre siniestra", res)["title"], "La otra madre")

    def test_exacto_gana_y_entre_exactos_el_mas_nuevo(self):
        res = [r("Sense and Sensibility", 1995), r("Otra", 2026), r("Sense and Sensibility", 2026)]
        elegido = self.elegir("Sensatez y sentimiento", res, {"Sensatez y sentimiento": "Sense and Sensibility"})
        self.assertEqual(tmdb._anio(elegido), 2026)

    def test_clasico_con_titulo_exacto_entra(self):
        self.assertEqual(self.elegir("Love Actually", [r("Love Actually", 2003)])["title"], "Love Actually")


class CoincideTests(unittest.TestCase):
    def test_entrada_del_cache(self):
        mal = {"titulo": "El Psicópata - El Triángulo de la Muerte", "titulo_original": "", "anio": "2008"}
        bien = {"titulo": "Love Actually", "titulo_original": "Love Actually", "anio": "2003"}
        self.assertFalse(tmdb.coincide("la psicopata", mal, {}, HOY))
        self.assertTrue(tmdb.coincide("realmente amor", bien, {"Realmente amor": "Love Actually"}, HOY))
        self.assertFalse(tmdb.coincide("x", None, {}, HOY))


if __name__ == "__main__":
    unittest.main()
