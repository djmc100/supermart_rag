import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import config  # noqa: E402
import consultas  # noqa: E402
import rag  # noqa: E402

CAT = consultas.cargar_catalogo()
FILA = {"documento": "Contrato_Proveedor_8_Molinos_del_Sur.pdf", "chunk_idx": 2, "contenido": "reposición en 10 días"}


class TestFormato(unittest.TestCase):
    def test_item_y_cita(self):
        i = rag.item_doc(FILA)
        self.assertEqual(rag.cita(i), "[Contrato_Proveedor_8_Molinos_del_Sur.pdf, fragmento 3]")   # idx 2 -> fragmento 3

    def test_item_sql(self):
        i = rag.item_sql(CAT["ventas_por_region"], ["region", "importe_neto"], [("Centro", 10.5)])
        self.assertEqual(rag.cita(i), "[consulta:ventas_por_region, fragmento 1]")
        self.assertIn("region=Centro | importe_neto=10.50", i["texto"])

    def test_mensajes(self):
        m = rag.construir_mensajes("SISTEMA", [rag.item_doc(FILA)], "¿plazo?")
        self.assertEqual(m[0], ("system", "SISTEMA"))
        self.assertIn("CONTEXTO:\n[Contrato_Proveedor_8_Molinos_del_Sur.pdf, fragmento 3]\nreposición en 10 días", m[1][1])
        self.assertTrue(m[1][1].endswith("PREGUNTA: ¿plazo?"))


class TestCitas(unittest.TestCase):
    items = [rag.item_doc(FILA)]

    def test_respuesta_con_cita_valida_no_cambia(self):
        r = "10 días hábiles [Contrato_Proveedor_8_Molinos_del_Sur.pdf, fragmento 3]"
        self.assertEqual(rag.asegurar_citas(r, self.items), r)

    def test_sin_cita_se_anade_linea_de_fuentes(self):
        r = rag.asegurar_citas("10 días hábiles.", self.items)
        self.assertTrue(r.startswith("10 días hábiles."))
        self.assertIn("Fuentes: [Contrato_Proveedor_8_Molinos_del_Sur.pdf, fragmento 3]", r)

    def test_cita_inventada_se_considera_ausente(self):
        r = rag.asegurar_citas("10 días [documento, fragmento N]", self.items)
        self.assertIn("Fuentes:", r)

    def test_sin_informacion_no_lleva_fuentes(self):
        self.assertEqual(rag.asegurar_citas(config.MENSAJE_SIN_INFO, self.items), config.MENSAJE_SIN_INFO)


class TestPrompt(unittest.TestCase):
    def test_prompt_exige_mensaje_exacto_y_formato_de_cita(self):
        self.assertIn(config.MENSAJE_SIN_INFO, config.PROMPT_SISTEMA)
        self.assertIn("[documento, fragmento N]", config.PROMPT_SISTEMA)


if __name__ == "__main__":
    unittest.main()
