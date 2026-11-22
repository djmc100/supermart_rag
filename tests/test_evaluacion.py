import json
import math
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import evaluacion as ev  # noqa: E402


def entrada(id_, tipo, f, ar, cp, err=None):
    m = lambda v: {"valor": v, "error": None if v is not None else (err or "fallo")}  # noqa: E731
    return {"id": id_, "tipo": tipo, "metricas": {"faithfulness": m(f), "answer_relevancy": m(ar), "context_precision": m(cp)}}


class TestPromedios(unittest.TestCase):
    def test_promedio_ignora_nan_y_none(self):
        self.assertEqual(ev.promedio([1.0, None, float("nan"), 0.0]), (0.5, 2))
        self.assertEqual(ev.promedio([None, float("nan")]), (None, 0))

    def test_resumen_ragas_cuenta_fallos_y_agrupa(self):
        datos = [entrada("E1", "estructurada", 1.0, 0.5, 1.0), entrada("E2", "estructurada", None, 0.7, 0.0),
                 entrada("D1", "documental", 0.5, None, 1.0)]
        r = ev.resumen_ragas(datos)
        self.assertEqual(r["global"]["n"], 3)
        self.assertEqual(r["global"]["faithfulness"], {"media": 0.75, "validos": 2, "fallidos": 1})
        self.assertEqual(r["estructurada"]["faithfulness"]["fallidos"], 1)
        self.assertAlmostEqual(r["estructurada"]["answer_relevancy"]["media"], 0.6)
        self.assertEqual(r["documental"]["answer_relevancy"]["media"], None)

    def test_resumen_generacion(self):
        items = [{"tipo": "mixta", "t_total_s": 2.0, "t_generacion_s": 1.0, "t_recuperacion_s": 1.0, "ram_pico_ollama_mb": 1000},
                 {"tipo": "mixta", "t_total_s": 4.0, "t_generacion_s": 3.0, "t_recuperacion_s": 1.0, "ram_pico_ollama_mb": 1200}]
        r = ev.resumen_generacion(items)
        self.assertEqual(r["global"]["t_total_s"], 3.0)
        self.assertEqual(r["mixta"]["ram_pico_ollama_mb"], 1100)

    def test_tabla_marca_nd_y_validas(self):
        t = ev.tabla_markdown(ev.resumen_ragas([entrada("E1", "estructurada", None, None, None)]))
        self.assertIn("n/d (0/1 válidas)", t)


class TestVerificacion(unittest.TestCase):
    def test_faltan_valores_con_tolerancia_de_centimo(self):
        self.assertEqual(ev.faltan_valores([10.0, 20.5], [10.004, 99.0]), [20.5])

    def test_valores_numericos_incluye_decimal(self):
        from decimal import Decimal
        self.assertEqual(ev.valores_numericos([("x", Decimal("1.50"), 3, None)]), [1.5, 3.0])

    def test_frase_presente_ignora_espacios(self):
        self.assertTrue(ev.frase_presente("plazo  máximo", "el plazo\nmáximo de 10 días"))
        self.assertFalse(ev.frase_presente("20 días", "el plazo máximo de 10 días"))


class TestArchivos(unittest.TestCase):
    def test_guardar_json_atomico_y_etiqueta(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "sub" / "x.json"
            ev.guardar_json(ruta, {"a": 1})
            self.assertEqual(json.loads(ruta.read_text()), {"a": 1})
            self.assertFalse(list(Path(d, "sub").glob("*.tmp")))
        self.assertEqual(ev.etiqueta("llama3.2:1b"), "llama3.2-1b")

    def test_es_nan(self):
        self.assertTrue(ev.es_nan(float("nan")) and ev.es_nan(None))
        self.assertFalse(ev.es_nan(0.0))
        self.assertFalse(math.isnan(0.5))


if __name__ == "__main__":
    unittest.main()
