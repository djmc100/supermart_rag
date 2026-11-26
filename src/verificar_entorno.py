"""Comprueba que el entorno está listo ANTES de ejecutar cosas pesadas.

Uso:  python src/verificar_entorno.py
Imprime versiones instaladas y las firmas reales de las APIs de RAGAS/Extractous, que
cambian entre versiones: si algo no coincide con lo que espera el código, se ve aquí.
"""
import importlib
import importlib.metadata as md
import inspect
import json
import urllib.request

import config

PAQUETES = ["extractous", "sentence-transformers", "psycopg", "pgvector",
            "langchain", "langchain-ollama", "ragas", "openai"]


def ok(msg):
    print(f"  [OK]   {msg}")


def mal(msg):
    print(f"  [FALTA] {msg}")


def paquetes():
    print("Paquetes de Python:")
    for p in PAQUETES:
        try:
            ok(f"{p} {md.version(p)}")
        except md.PackageNotFoundError:
            mal(f"{p} no está instalado")


def ollama():
    print("Ollama:")
    try:
        with urllib.request.urlopen(config.OLLAMA_URL + "/api/tags", timeout=5) as r:
            modelos = [m["name"] for m in json.load(r).get("models", [])]
    except Exception as e:  # noqa: BLE001 - queremos mostrar cualquier fallo de conexión
        mal(f"no responde en {config.OLLAMA_URL}: {e}")
        return
    ok(f"servidor activo, modelos: {', '.join(modelos) or '(ninguno)'}")
    for m in (config.LLM, config.JUEZ):
        (ok if any(x.startswith(m) for x in modelos) else mal)(f"modelo {m}")


def bases():
    print("PostgreSQL:")
    for bd in {config.BD_DW, config.BD_DV, config.BD_VEC}:
        try:
            with config.conectar(bd) as c:
                n = c.execute("SELECT count(*) FROM information_schema.tables "
                              "WHERE table_schema='public'").fetchone()[0]
                ok(f"{bd}: conecta, {n} tablas")
                if bd == config.BD_VEC:
                    v = c.execute("SELECT extversion FROM pg_extension "
                                  "WHERE extname='vector'").fetchone()
                    (ok if v else mal)(f"extensión pgvector en {bd}: {v[0] if v else 'no creada'}")
        except Exception as e:  # noqa: BLE001
            mal(f"{bd}: {e}")


def apis():
    print("Firmas reales de las APIs (comparar con lo que usa el código):")
    try:
        import compat_ragas
        compat_ragas.importar_ragas()
        if compat_ragas.aviso():
            print("  [AVISO] " + compat_ragas.aviso())
    except Exception as e:  # noqa: BLE001 - se informa abajo, junto con las demás APIs
        mal(f"ragas no se pudo importar ni con el parche: {type(e).__name__}: {e}")
    objetivos = [("extractous", "Extractor.extract_file_to_string"),
                 ("ragas.llms", "llm_factory"),
                 ("ragas.metrics.collections", "Faithfulness"),
                 ("ragas.metrics.collections", "AnswerRelevancy"),
                 ("ragas.metrics.collections", "ContextPrecision"),
                 ("langchain_ollama", "ChatOllama")]
    for modulo, nombre in objetivos:
        try:
            obj = importlib.import_module(modulo)
            for parte in nombre.split("."):
                obj = getattr(obj, parte)
            try:
                firma = str(inspect.signature(obj))
            except (TypeError, ValueError):
                firma = "(sin firma inspeccionable)"
            ok(f"{modulo}.{nombre}{firma[:150]}")
            if nombre in ("Faithfulness", "AnswerRelevancy", "ContextPrecision"):
                print(f"         ascore{inspect.signature(obj.ascore)}")
        except Exception as e:  # noqa: BLE001
            mal(f"{modulo}.{nombre}: {type(e).__name__}: {e}")


def memoria():
    print("Memoria:")
    datos = {}
    for linea in open("/proc/meminfo"):
        k, v = linea.split(":")
        datos[k] = int(v.split()[0]) // 1024
    ok(f"MemAvailable {datos['MemAvailable']} MB, SwapFree {datos['SwapFree']} MB")
    if datos["MemAvailable"] < 1500:
        mal("menos de 1,5 GB disponibles: cierra el navegador antes de generar/evaluar")


if __name__ == "__main__":
    paquetes(); ollama(); bases(); apis(); memoria()
