import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import ingesta  # noqa: E402


class TestChunking(unittest.TestCase):
    def test_tamano_y_solape(self):
        texto = "".join(str(i % 10) for i in range(1000))
        trozos = ingesta.chunkear(texto, 500, 100)
        self.assertEqual(len(trozos[0]), 500)
        self.assertEqual(trozos[0][-100:], trozos[1][:100])      # el solape es real
        self.assertEqual(len(trozos), 3)                          # pasos 0, 400, 800

    def test_cubre_todo_el_texto(self):
        texto = "palabra " * 300
        trozos = ingesta.chunkear(texto, 200, 50)
        self.assertTrue(texto.strip().endswith(trozos[-1]))

    def test_texto_corto_un_chunk(self):
        self.assertEqual(ingesta.chunkear("hola", 500, 80), ["hola"])

    def test_vacio_no_genera_chunks(self):
        self.assertEqual(ingesta.chunkear("   \n  ", 500, 80), [])

    def test_parametros_invalidos(self):
        for tam, sol in [(100, 100), (100, 150), (0, 0), (100, -1)]:
            with self.assertRaises(ValueError):
                ingesta.chunkear("abc" * 100, tam, sol)

    def test_chunk_size_menor_da_mas_chunks(self):
        texto = "x" * 2000
        self.assertGreater(len(ingesta.chunkear(texto, 200, 40)), len(ingesta.chunkear(texto, 500, 80)))


class TestPreparacion(unittest.TestCase):
    def test_limpiar_texto(self):
        self.assertEqual(ingesta.limpiar_texto("a   b\r\n\n\n\n c\f"), "a b\n\nc")

    def test_titulo_y_tipo(self):
        self.assertEqual(ingesta.titulo_de("Contrato_Proveedor_3_Quesería_San_Juan.pdf"),
                         "Contrato Proveedor 3 Quesería San Juan")
        self.assertEqual(ingesta.titulo_de("Contrato_Proveedor_13_Muebles__Confort.pdf"),
                         "Contrato Proveedor 13 Muebles Confort")
        base = Path("data/documentos")
        self.assertEqual(ingesta.tipo_de(base / "contratos" / "x.pdf", base), "contratos")

    def test_filas_llevan_titulo_en_el_texto_a_vectorizar(self):
        filas = ingesta.preparar_filas("Contrato_Proveedor_8_Molinos_del_Sur.pdf", "contratos",
                                       "CLÁUSULA CUARTA: reposición en 10 días. " * 30, {"paginas": "1"}, 200, 40)
        self.assertGreater(len(filas), 1)
        self.assertEqual([f["chunk_idx"] for f in filas], list(range(len(filas))))
        self.assertTrue(all(f["texto_emb"].startswith("Contrato Proveedor 8 Molinos del Sur\n") for f in filas))
        self.assertEqual(filas[0]["metadatos"]["chunk_size"], 200)

    def test_listar_documentos_en_el_repo(self):
        base = Path(__file__).resolve().parent.parent / "data" / "documentos"
        docs = ingesta.listar_documentos(base)
        self.assertEqual(len(docs), 200)       # 25 contratos + 150 fichas + 15 manuales + 10 políticas
        self.assertEqual(len(ingesta.listar_documentos(base, "contrato")), 25)


if __name__ == "__main__":
    unittest.main()
