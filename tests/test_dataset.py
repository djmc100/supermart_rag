"""Coherencia del dataset eval/preguntas.json con el código y con los datos reales."""
import json
import shutil
import subprocess
import sys
import unicodedata
import unittest
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "tests"))
import consultas  # noqa: E402
import enrutador  # noqa: E402
import evaluacion as ev  # noqa: E402
from helpers_sqlite import a_sqlite, construir_dw  # noqa: E402
from preguntas_ejemplo import DOCUMENTALES, ESTRUCTURADAS, MIXTAS  # noqa: E402


def cargar(nombre):
    return json.loads((RAIZ / "eval" / nombre).read_text(encoding="utf-8"))["preguntas"]


class TestDataset(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = cargar("preguntas.json")
        cls.cat = consultas.cargar_catalogo()

    def test_15_preguntas_5_5_5(self):
        tipos = [q["tipo"] for q in self.p]
        self.assertEqual((len(tipos), tipos.count("estructurada"), tipos.count("documental"), tipos.count("mixta")), (15, 5, 5, 5))
        self.assertEqual(len({q["id"] for q in self.p}), 15)

    def test_textos_iguales_a_los_de_las_pruebas_de_enrutamiento(self):
        esperadas = {i: q for i, q, *_ in ESTRUCTURADAS + DOCUMENTALES + MIXTAS}
        self.assertEqual({q["id"]: q["pregunta"] for q in self.p}, esperadas)

    def test_campos_obligatorios_y_no_marcadas_como_verificadas(self):
        for q in self.p:
            for campo in ("pregunta", "tipo", "referencia", "fuentes_esperadas", "verificacion"):
                self.assertTrue(q.get(campo), f"{q['id']} sin {campo}")
            self.assertFalse(q["verificada_por_equipo"], "solo el equipo puede marcarlas como verificadas")

    def test_el_tipo_declarado_coincide_con_el_enrutador(self):
        ent = {"proveedores": [n.strip() for n in pd.read_excel(RAIZ / "pentaho/datos/proveedores.xlsx").nombre_proveedor],
               "tiendas": list(pd.read_excel(RAIZ / "pentaho/datos/tiendas.xlsx").nombre_tienda)}
        for q in self.p:
            self.assertEqual(enrutador.clasificar(q["pregunta"], self.cat, ent)["tipo"], q["tipo"], q["id"])

    def test_valores_sql_coinciden_con_las_consultas_sobre_sqlite(self):
        con = construir_dw()
        for q in self.p:
            v = q["verificacion"]
            if "consulta" not in v:
                continue
            c = self.cat[v["consulta"]]
            filas = con.execute(a_sqlite(c.sql), {k: v.get("parametros", {}).get(k) for k in c.parametros + c.requiere}).fetchall()
            self.assertEqual(ev.faltan_valores(v["valores"], ev.valores_numericos(filas)), [], q["id"])

    def test_documentos_citados_existen(self):
        existentes = {unicodedata.normalize("NFC", p.name) for p in (RAIZ / "data" / "documentos").rglob("*") if p.is_file()}
        for q in self.p:
            for f in q["fuentes_esperadas"]:
                if not f.startswith("consulta:"):
                    self.assertIn(unicodedata.normalize("NFC", f), existentes, q["id"])
            self.assertIn("documento", q["verificacion"]) if q["tipo"] != "estructurada" else None

    def test_consultas_citadas_existen_en_el_catalogo(self):
        for q in self.p:
            for f in q["fuentes_esperadas"]:
                if f.startswith("consulta:"):
                    self.assertIn(f.split(":", 1)[1], self.cat)

    @unittest.skipUnless(shutil.which("pdftotext") and shutil.which("extract-text"), "requiere pdftotext y extract-text")
    def test_frases_de_referencia_estan_en_los_documentos(self):
        base = RAIZ / "data" / "documentos"
        for q in self.p:
            v = q["verificacion"]
            if "documento" not in v:
                continue
            ruta = next(x for x in base.rglob("*") if unicodedata.normalize("NFC", x.name) == unicodedata.normalize("NFC", v["documento"]))
            cmd = ["pdftotext", "-layout", str(ruta), "-"] if ruta.suffix == ".pdf" else ["extract-text", str(ruta)]
            texto = subprocess.run(cmd, capture_output=True, text=True).stdout
            for f in v["frases"]:
                self.assertTrue(ev.frase_presente(f, texto), f"{q['id']}: no aparece «{f}»")

    def test_preguntas_sin_respuesta(self):
        s = cargar("preguntas_sin_respuesta.json")
        self.assertEqual(len(s), 4)
        self.assertTrue(all(q["esperado_sin_info"] for q in s))


if __name__ == "__main__":
    unittest.main()
