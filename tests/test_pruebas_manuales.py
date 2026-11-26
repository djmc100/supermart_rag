import sys
import unicodedata
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))
import pruebas_manuales as pm  # noqa: E402


class TestPuras(unittest.TestCase):
    def test_rango_esperado(self):
        r = [{"documento": "a.pdf"}, {"documento": "Contrato_Proveedor_8_Molinos.pdf"}, {"documento": "Contrato_Proveedor_8_X.pdf"}]
        self.assertEqual(pm.rango_esperado(r, ["Contrato_Proveedor_8_"]), 2)
        self.assertIsNone(pm.rango_esperado(r, ["Ficha_"]))
        self.assertEqual(pm.rango_esperado([{"documento": unicodedata.normalize("NFD", "Quesería.pdf")}], ["Quesería"]), 1)

    def test_ganador(self):
        self.assertEqual(pm.ganador({"vectorial": 3, "lexica": 1, "hibrida": 1}), "lexica = hibrida")
        self.assertEqual(pm.ganador({"vectorial": None, "lexica": None, "hibrida": None}), "ninguno")
        self.assertEqual(pm.ganador({"vectorial": 2, "lexica": 2, "hibrida": 2}), "empate")
        self.assertEqual(pm.ganador({"vectorial": None, "lexica": 4, "hibrida": 2}), "hibrida")

    def test_analizar_umbral_separable(self):
        r = pm.analizar_umbral([0.50, 0.62], [0.10, 0.20])
        self.assertTrue(r["separable"])
        self.assertEqual((r["min_positivas"], r["max_negativas"], r["candidato"]), (0.5, 0.2, 0.35))

    def test_analizar_umbral_solapado_no_propone_valor(self):
        r = pm.analizar_umbral([0.30, 0.62], [0.10, 0.40])
        self.assertFalse(r["separable"])
        self.assertIsNone(r["candidato"])
        self.assertFalse(pm.analizar_umbral([], [0.1])["separable"])

    def test_celda_y_fila_bitacora_no_rompen_la_tabla(self):
        self.assertEqual(pm.celda("a | b\nc"), "a / b c")
        self.assertLessEqual(len(pm.celda("x" * 500)), 240)
        f = pm.fila_bitacora({"fecha": "2026-11-22T10:00:00", "pregunta": "¿a|b?", "respuesta": "x\ny"}, "ref")
        self.assertEqual(f.count("|"), 6)                       # 5 columnas
        self.assertIn("PENDIENTE", f)


class TestArchivosDeConsultas(unittest.TestCase):
    def test_consultas_de_recuperacion_apuntan_a_documentos_reales(self):
        datos = pm.cargar_json(RAIZ / "eval" / "consultas_recuperacion.json")["consultas"]
        self.assertEqual(len(datos), 10)
        nombres = [pm.nfc(p.name) for p in (RAIZ / "data" / "documentos").rglob("*") if p.is_file()]
        for c in datos:
            for pref in c["esperado_prefijo"]:
                self.assertTrue(any(n.startswith(pm.nfc(pref)) for n in nombres), f"{c['id']}: {pref}")

    def test_marca_de_umbral_en_sin_respuesta(self):
        q = {x["id"]: x for x in pm.cargar_json(RAIZ / "eval" / "preguntas_sin_respuesta.json")["preguntas"]}
        self.assertFalse(q["O3"]["lo_resuelve_el_umbral"])
        self.assertTrue(all(q[i]["lo_resuelve_el_umbral"] for i in ("O1", "O2", "O4")))


if __name__ == "__main__":
    unittest.main()
