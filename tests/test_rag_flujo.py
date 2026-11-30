"""Flujo completo de Sistema.responder con BD y LLM simulados (no prueba PostgreSQL ni Ollama)."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import config  # noqa: E402
import consultas  # noqa: E402
import rag  # noqa: E402


class FakeCursor:
    def __init__(self, columnas, filas):
        self.description = [SimpleNamespace(name=c) for c in columnas]
        self._filas = filas

    def fetchall(self):
        return self._filas


class FakeConn:
    """Devuelve un resultado fijo por nombre de tabla/columna reconocible en el SQL."""
    def __init__(self):
        self.sqls = []

    def execute(self, sql, params=None):
        self.sqls.append((sql, params))
        if "SUM(f.importe_bruto)    AS importe_bruto," in sql:    # descuentos_total
            return FakeCursor(["importe_bruto", "monto_descuento", "importe_neto", "pct_descuento"], [(630237, 93771.83, 536465.17, 14.88)])
        if "nombre_proveedor" in sql and "productos" in sql:
            return FakeCursor(["nombre_proveedor", "pais_proveedor", "productos"], [(params["proveedor"], "México", 4)])
        return FakeCursor(["region", "importe_neto"], [("Centro", 210865.43)])

    def commit(self):
        pass


def sistema(opciones=None):
    s = object.__new__(rag.Sistema)
    s.o = opciones or rag.Opciones()
    s.catalogo = consultas.cargar_catalogo()
    s.dw, s.dv, s.vec = FakeConn(), None, object()
    s.entidades = {"proveedores": ["Molinos del Sur"], "tiendas": []}
    return s


def chunks(n=2):
    return [{"documento": "Contrato_Proveedor_8_Molinos_del_Sur.pdf", "chunk_idx": i,
             "contenido": f"cláusula cuarta, reposición en 10 días hábiles ({i})"} for i in range(n)]


class TestFlujo(unittest.TestCase):
    def test_estructurada_solo_sql_y_cita_automatica(self):
        s = sistema()
        with mock.patch.object(rag, "generar", return_value=("Centro vendió 210865.43.", 0.2, {})) as g, \
             mock.patch.object(rag.recuperacion, "buscar") as b:
            r = s.responder("¿Cuáles son las ventas netas totales por región?")
        b.assert_not_called()                      # estructurada: no se busca en documentos
        g.assert_called_once()
        self.assertEqual((r["tipo"], r["consulta_sql"]), ("estructurada", "ventas_por_region"))
        self.assertEqual(r["fuentes"], ["[consulta:ventas_por_region, fragmento 1]"])
        self.assertEqual(r["respuesta_modelo"], "Centro vendió 210865.43.")
        self.assertIn("Fuentes: [consulta:ventas_por_region, fragmento 1]", r["respuesta"])   # el modelo no citó
        self.assertIn("region=Centro | importe_neto=210865.43", r["contextos"][0])
        mensajes = g.call_args[0][0]
        self.assertEqual(mensajes[0], ("system", config.PROMPT_SISTEMA))

    def test_documental_bajo_umbral_no_llama_al_llm(self):
        s = sistema()
        with mock.patch.object(rag, "generar") as g, \
             mock.patch.object(rag.recuperacion, "buscar", return_value={"resultados": chunks(), "sim_max": 0.10}):
            r = s.responder("¿Cuál es la capital de Francia?")
        g.assert_not_called()
        self.assertEqual(r["respuesta"], config.MENSAJE_SIN_INFO)
        self.assertTrue(r["sin_info_por_umbral"])
        self.assertEqual(r["contextos"], [])

    def test_documental_sobre_umbral_usa_chunks_y_umbral_es_configurable(self):
        s = sistema()
        with mock.patch.object(rag, "generar", return_value=("10 días hábiles.", 0.3, {})), \
             mock.patch.object(rag.recuperacion, "buscar", return_value={"resultados": chunks(), "sim_max": 0.60}):
            r = s.responder("¿Cuál es el plazo de reposición según el contrato de Molinos del Sur?")
        self.assertEqual((r["tipo"], r["consulta_sql"]), ("documental", None))
        self.assertEqual(len(r["fuentes"]), 2)
        self.assertEqual(r["fuentes"][0], "[Contrato_Proveedor_8_Molinos_del_Sur.pdf, fragmento 1]")
        s2 = sistema(rag.Opciones(umbral=0.7))     # con umbral más alto, la misma búsqueda ya no basta
        with mock.patch.object(rag, "generar") as g, \
             mock.patch.object(rag.recuperacion, "buscar", return_value={"resultados": chunks(), "sim_max": 0.60}):
            self.assertTrue(s2.responder("¿Cuál es el plazo de reposición según el contrato?")["sin_info_por_umbral"])
        g.assert_not_called()

    def test_mixta_junta_sql_y_documentos_y_pasa_top_k(self):
        s = sistema(rag.Opciones(top_k=3, ef_search=99))
        pregunta = "¿Cuántos productos suministra Molinos del Sur y cuál es el plazo de reposición de unidades defectuosas según su contrato?"
        with mock.patch.object(rag, "generar", return_value=("4 productos y 10 días.", 0.3, {})), \
             mock.patch.object(rag.recuperacion, "buscar", return_value={"resultados": chunks(), "sim_max": 0.6}) as b:
            r = s.responder(pregunta)
        self.assertEqual((r["tipo"], r["consulta_sql"]), ("mixta", "productos_por_proveedor"))
        self.assertEqual(r["parametros"], {"proveedor": "Molinos del Sur"})
        self.assertEqual(len(r["fuentes"]), 3)                       # 1 SQL + 2 chunks
        self.assertTrue(r["fuentes"][0].startswith("[consulta:"))
        args = b.call_args[0]
        self.assertEqual((args[2], args[3], args[5]), ("hibrida", 3, 99))   # modo, top_k, ef_search

    def test_mixta_enriquece_la_busqueda_con_el_resultado_sql(self):
        s = sistema()
        s.dw = mock.Mock()
        s.dw.execute.return_value = FakeCursor(["nombre_proveedor", "pais_proveedor", "importe_neto"],
                                               [("Detergentes Químicos S.A.", "Perú", 57868.41)])
        with mock.patch.object(rag, "generar", return_value=("Perú.", 0.1, {})), \
             mock.patch.object(rag.recuperacion, "buscar", return_value={"resultados": chunks(1), "sim_max": 0.6}) as b:
            r = s.responder("¿Qué proveedor tiene más ventas netas y qué país de origen indica su contrato?")
        self.assertEqual(r["tipo"], "mixta")
        self.assertIn("Detergentes Químicos S.A.", b.call_args[0][1])    # la consulta documental lleva el nombre

    def test_solo_recuperacion_no_llama_al_llm(self):
        s = sistema(rag.Opciones(solo_recuperacion=True))
        with mock.patch.object(rag, "generar") as g:
            r = s.responder("¿Cuáles son las ventas netas totales por región?")
        g.assert_not_called()
        self.assertIsNone(r["respuesta"])
        self.assertTrue(r["contextos"])


if __name__ == "__main__":
    unittest.main()
