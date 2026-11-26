"""Compatibilidad: ragas 0.4.x con langchain-community >= 0.4.

ragas importa a nivel de módulo clases de proveedores que no usamos (p. ej. ChatVertexAI desde
`langchain_community.chat_models.vertexai`), y langchain-community 0.4 ya no incluye esos módulos:
`import ragas` falla con ModuleNotFoundError aunque nunca se vaya a usar Vertex AI.

`importar_ragas()` reintenta el import y, SOLO si falta un módulo de `langchain_community.*`,
registra un módulo vacío con clases de relleno y vuelve a intentar. Si ragas llegara a usar de
verdad una de esas clases (aquí no: el juez es Ollama vía API compatible con OpenAI) fallaría
al instanciarla, no antes. Cualquier otro error se propaga sin tocar.

Alternativa sin parche: un entorno aparte solo para `evaluar` con langchain-community<0.4 y
langchain-core<1 (la fase `evaluar` solo lee el JSON guardado; ver README).
"""
import sys
import types

_hecho = []          # módulos falsos registrados (vacío = no hizo falta o aún no se llamó)
_listo = False


class _ModuloFalso(types.ModuleType):
    """Cualquier `from modulo import Nombre` funciona y devuelve una clase de relleno."""

    def __getattr__(self, nombre):
        if nombre.startswith("__"):
            raise AttributeError(nombre)
        clase = type(nombre, (), {"__doc__": "Relleno de compat_ragas: este proveedor no se usa."})
        setattr(self, nombre, clase)
        return clase


def _importar_por_defecto():
    import ragas  # noqa: F401
    import ragas.llms  # noqa: F401
    import ragas.metrics.collections  # noqa: F401


def importar_ragas(importador=_importar_por_defecto, max_intentos=10):
    """Importa ragas (con el parche si hace falta). Devuelve la lista de módulos falsos creados."""
    global _listo
    if _listo:
        return list(_hecho)
    for _ in range(max_intentos):
        try:
            importador()
            _listo = True
            return list(_hecho)
        except ModuleNotFoundError as e:
            nombre = e.name or ""
            if not nombre.startswith("langchain_community.") or nombre in _hecho:
                raise
            sys.modules[nombre] = _ModuloFalso(nombre)
            _hecho.append(nombre)
            # el import fallido dejó ragas a medias en sys.modules: se limpia para reintentar desde cero
            for k in [k for k in sys.modules if k == "ragas" or k.startswith("ragas.")]:
                del sys.modules[k]
    raise ImportError(f"ragas sigue sin importarse tras parchear: {_hecho}")


def aviso():
    """Texto para mostrar al usuario cuando se aplicó el parche (o None)."""
    if not _hecho:
        return None
    return ("AVISO: ragas importaba módulos de langchain_community que ya no existen "
            f"({', '.join(_hecho)}); se sustituyeron por relleno (compat_ragas.py). No afecta al juez local.")
