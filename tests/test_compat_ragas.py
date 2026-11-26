import sys
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import compat_ragas  # noqa: E402


def paquete(nombre):
    m = types.ModuleType(nombre)
    m.__path__ = []
    return m


class TestCompat(unittest.TestCase):
    def setUp(self):
        compat_ragas._hecho.clear()
        compat_ragas._listo = False
        self._previos = {k: sys.modules.get(k) for k in ("langchain_community", "langchain_community.chat_models",
                                                        "langchain_community.chat_models.vertexai")}
        sys.modules["langchain_community"] = paquete("langchain_community")
        sys.modules["langchain_community.chat_models"] = paquete("langchain_community.chat_models")
        sys.modules.pop("langchain_community.chat_models.vertexai", None)

    def tearDown(self):
        for k, v in self._previos.items():
            sys.modules.pop(k, None)
            if v is not None:
                sys.modules[k] = v
        compat_ragas._hecho.clear()
        compat_ragas._listo = False

    def test_parchea_el_modulo_que_falta_y_reintenta(self):
        intentos = []

        def importador():
            intentos.append(1)
            from langchain_community.chat_models.vertexai import ChatVertexAI  # noqa: F401  (como hace ragas)

        creados = compat_ragas.importar_ragas(importador)
        self.assertEqual(creados, ["langchain_community.chat_models.vertexai"])
        self.assertEqual(len(intentos), 2)                    # falló y se reintentó
        self.assertIn("compat_ragas.py", compat_ragas.aviso())

    def test_no_toca_otros_errores(self):
        def importador():
            raise ModuleNotFoundError("falta otra cosa", name="numpy_inexistente")
        with self.assertRaises(ModuleNotFoundError):
            compat_ragas.importar_ragas(importador)
        self.assertEqual(compat_ragas._hecho, [])

    def test_sin_fallo_no_hay_aviso(self):
        self.assertEqual(compat_ragas.importar_ragas(lambda: None), [])
        self.assertIsNone(compat_ragas.aviso())

    def test_modulo_falso_da_clases_para_cualquier_nombre(self):
        m = compat_ragas._ModuloFalso("x")
        self.assertTrue(isinstance(m.Cualquiera, type))
        with self.assertRaises(AttributeError):
            m.__algo__


if __name__ == "__main__":
    unittest.main()
