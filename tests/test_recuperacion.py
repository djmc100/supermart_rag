import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import recuperacion as r  # noqa: E402


class TestTsquery(unittest.TestCase):
    def test_or_entre_palabras_sin_basura(self):
        q = r.construir_tsquery("¿Cuál es el plazo de reposición? (Molinos del Sur)")
        self.assertEqual(q, "cuál | plazo | reposición | molinos | del | sur")

    def test_sin_caracteres_de_sintaxis_tsquery(self):
        q = r.construir_tsquery("a & b | c ! d:* (e) 'f' Model-4")
        for c in "&!:*()'":
            self.assertNotIn(c, q)
        self.assertIn("model", q)

    def test_vacio(self):
        self.assertEqual(r.construir_tsquery("¿? a y"), "")


class TestRRF(unittest.TestCase):
    def test_el_que_aparece_en_ambas_listas_gana(self):
        top = r.rrf([[1, 2, 3], [3, 4, 1]], k=60, top=3)
        self.assertEqual([i for i, _ in top][:2], [1, 3])

    def test_formula(self):
        (i, p), = r.rrf([[7]], k=60, top=1)
        self.assertEqual(i, 7)
        self.assertAlmostEqual(p, 1 / 61)

    def test_top_limita(self):
        self.assertEqual(len(r.rrf([[1, 2, 3, 4]], top=2)), 2)

    def test_listas_vacias(self):
        self.assertEqual(r.rrf([[], []]), [])


class TestFusionar(unittest.TestCase):
    def test_anota_rangos_y_une(self):
        vec = [{"id": 1, "sim": 0.9}, {"id": 2, "sim": 0.8}]
        lex = [{"id": 2, "puntaje": 0.5}, {"id": 3, "puntaje": 0.1}]
        res = r.fusionar(vec, lex, top_k=3)
        self.assertEqual(res[0]["id"], 2)                       # está en las dos listas
        self.assertEqual((res[0]["rango_vec"], res[0]["rango_lex"]), (2, 1))
        self.assertNotIn("rango_lex", [x for x in res if x["id"] == 1][0])
        self.assertEqual({x["id"] for x in res}, {1, 2, 3})

    def test_solo_una_lista(self):
        res = r.fusionar([{"id": 5, "sim": 0.4}], [], top_k=5)
        self.assertEqual(res[0]["id"], 5)


if __name__ == "__main__":
    unittest.main()
