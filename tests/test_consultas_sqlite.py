"""Valida el catálogo SQL sobre SQLite con los datos reales del caso."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import consultas  # noqa: E402
from helpers_sqlite import a_sqlite, construir_dw  # noqa: E402


class TestCatalogo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cat = consultas.cargar_catalogo()
        cls.con = construir_dw()

    def correr(self, nombre, **params):
        c = self.cat[nombre]
        valores = {p: params.get(p) for p in c.parametros + c.requiere}
        cur = self.con.execute(a_sqlite(c.sql), valores)
        return [d[0] for d in cur.description], cur.fetchall()

    def test_catalogo_carga_y_valida_parametros(self):
        self.assertGreaterEqual(len(self.cat), 14)
        for c in self.cat.values():
            self.assertTrue(c.palabras, c.nombre)

    def test_todas_las_consultas_ejecutan(self):
        for nombre, c in self.cat.items():
            params = {"proveedor": "Molinos del Sur"} if c.requiere else {}
            self.correr(nombre, **params)

    def test_hechos_cargados(self):
        n = self.con.execute("SELECT COUNT(*) FROM fact_ventas").fetchone()[0]
        self.assertEqual(n, 474)           # 500 leídas - 26 rechazadas (coincide con pentaho/rechazados)

    def test_ventas_por_region(self):
        _, filas = self.correr("ventas_por_region")
        self.assertEqual([(f[0], round(f[3], 2)) for f in filas],
                         [("Centro", 210865.43), ("Occidente", 190879.62), ("Oriente", 134720.12)])

    def test_ventas_por_region_filtrada(self):
        _, filas = self.correr("ventas_por_region", region="Oriente")
        self.assertEqual(len(filas), 1)

    def test_categoria_top(self):
        _, filas = self.correr("ventas_por_categoria")
        self.assertEqual((filas[0][0], round(filas[0][3], 2)), ("Limpieza", 127901.42))

    def test_categoria_filtrada(self):
        _, filas = self.correr("ventas_por_categoria", categoria="Limpieza")
        self.assertEqual(len(filas), 1)

    def test_tienda_top(self):
        _, filas = self.correr("ventas_por_tienda")
        self.assertEqual(filas[0][:3], ("Agua y Jabón Santa Clara", "Santa Clara", "Centro"))
        self.assertAlmostEqual(filas[0][3], 84914.96, places=2)

    def test_descuentos_total(self):
        _, filas = self.correr("descuentos_total")
        bruto, desc, neto, pct = filas[0]
        self.assertAlmostEqual(bruto, 630237.00, places=2)
        self.assertAlmostEqual(desc, 93771.83, places=2)
        self.assertAlmostEqual(pct, 14.88, places=2)

    def test_productos_por_categoria(self):
        _, filas = self.correr("productos_por_categoria")
        self.assertEqual(dict(filas), {"Limpieza": 34, "Hogar": 30, "Juguete": 23, "Electrónico": 22,
                                       "Lácteo": 22, "Alimento": 19})

    def test_productos_por_proveedor(self):
        _, filas = self.correr("productos_por_proveedor", proveedor="Molinos del Sur")
        self.assertEqual(filas[0][2], 4)
        _, filas = self.correr("productos_por_proveedor", proveedor="Quesería San Juan")
        self.assertEqual((filas[0][1], filas[0][2]), ("Chile", 7))

    def test_proveedor_top_ventas(self):
        _, filas = self.correr("ventas_por_proveedor")
        self.assertEqual(filas[0][:2], ("Detergentes Químicos S.A.", "Perú"))
        self.assertAlmostEqual(filas[0][2], 57868.41, places=2)

    def test_ventas_por_mes_suma_total(self):
        _, filas = self.correr("ventas_por_mes")
        self.assertEqual(len(filas), 12)
        self.assertAlmostEqual(sum(f[3] for f in filas), 536465.17, places=1)


if __name__ == "__main__":
    unittest.main()
