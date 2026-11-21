import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import consultas  # noqa: E402
import enrutador  # noqa: E402
from preguntas_ejemplo import DOCUMENTALES, ESTRUCTURADAS, FUERA_DE_DOMINIO, MIXTAS  # noqa: E402

DATOS = Path(__file__).resolve().parent.parent / "pentaho" / "datos"


class TestEnrutador(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cat = consultas.cargar_catalogo()
        cls.ent = {"proveedores": [n.strip() for n in pd.read_excel(DATOS / "proveedores.xlsx").nombre_proveedor],
                   "tiendas": list(pd.read_excel(DATOS / "tiendas.xlsx").nombre_tienda)}

    def test_las_15_preguntas_se_enrutan_como_se_espera(self):
        for id_, pregunta, tipo, consulta in ESTRUCTURADAS + DOCUMENTALES + MIXTAS:
            r = enrutador.clasificar(pregunta, self.cat, self.ent)
            self.assertEqual(r["tipo"], tipo, f"{id_}: {r}")
            self.assertEqual(r["consulta"].nombre if r["consulta"] else None, consulta, f"{id_}: {r['puntajes']}")
            if consulta:   # la elegida debe ganar por puntaje, no por orden en el catálogo
                otros = [v for k, v in r["puntajes"].items() if k != consulta]
                self.assertTrue(all(r["puntajes"][consulta] > v for v in otros), f"{id_}: empate {r['puntajes']}")

    def test_fuera_de_dominio_no_activa_sql(self):
        for id_, pregunta in FUERA_DE_DOMINIO:
            r = enrutador.clasificar(pregunta, self.cat, self.ent)
            self.assertEqual((r["tipo"], r["consulta"]), ("documental", None), id_)

    def test_parametros(self):
        p = enrutador.extraer_parametros(MIXTAS[0][1], self.ent)
        self.assertEqual(p, {"proveedor": "Molinos del Sur"})
        p = enrutador.extraer_parametros(MIXTAS[1][1], self.ent)
        self.assertEqual(p, {"categoria": "Limpieza"})
        p = enrutador.extraer_parametros("ventas de la región Oriente", self.ent)
        self.assertEqual(p, {"region": "Oriente"})
        p = enrutador.extraer_parametros("ventas de la tienda CIMEX El Encanto", self.ent)
        self.assertEqual(p, {"tienda": "CIMEX El Encanto"})

    def test_proveedor_con_nombre_de_categoria_no_se_confunde(self):
        # 'Lácteos del Valle' contiene la raíz de la categoría Lácteo: no debe activarla
        p = enrutador.extraer_parametros("¿Cuántos productos suministra Lácteos del Valle?", self.ent)
        self.assertEqual(p, {"proveedor": "Lácteos del Valle"})
        p = enrutador.extraer_parametros("¿Cuántos productos suministra Lácteos del Valle S.A.?", self.ent)
        self.assertEqual(p, {"proveedor": "Lácteos del Valle S.A."})

    def test_proveedor_sin_sufijo_legal(self):
        p = enrutador.extraer_parametros("productos de Alimentos Nutritivos", self.ent)
        self.assertEqual(p, {"proveedor": "Alimentos Nutritivos Co."})

    def test_consulta_requiere_parametro(self):
        # sin nombre de proveedor la consulta productos_por_proveedor no puede correr
        r = enrutador.clasificar("¿Cuántos productos suministra el proveedor?", self.cat, self.ent)
        self.assertNotEqual(r["consulta"].nombre if r["consulta"] else None, "productos_por_proveedor")

    def test_enriquecimiento_de_la_busqueda_documental(self):
        c = self.cat["ventas_por_proveedor"]
        q = enrutador.consulta_documental("¿qué país indica su contrato?", c,
                                          ["nombre_proveedor", "pais_proveedor", "importe_neto"],
                                          [("Detergentes Químicos S.A.", "Perú", 57868.41)])
        self.assertEqual(q, "¿qué país indica su contrato? Detergentes Químicos S.A.")
        self.assertEqual(enrutador.consulta_documental("p", self.cat["descuentos_total"], [], []), "p")


if __name__ == "__main__":
    unittest.main()
