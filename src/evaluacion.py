"""Evaluación del pipeline en FASES SEPARADAS (la RAM no da para tener a la vez Llama 1B y el juez).

  1) generar             Llama 3.2 1B responde las preguntas; se guardan respuestas, contextos, tiempos y RAM.
  2) probar-juez         comprueba el juez con una llamada mínima y un ejemplo corto conocido.
  3) evaluar             RAGAS con el juez, SOLO a partir del archivo guardado en (1) (puede correr en otra máquina).
  4) resumen             tablas en Markdown a partir de los archivos guardados (no ejecuta modelos).
  5) verificar-referencias   comprueba las referencias del dataset contra el DW real y los documentos.

Flujo típico:
  python src/evaluacion.py generar
  ollama stop llama3.2:1b
  python src/evaluacion.py probar-juez
  python src/evaluacion.py evaluar --entrada eval/resultados/respuestas_llama3.2-1b.json
  python src/evaluacion.py resumen --respuestas eval/resultados/respuestas_llama3.2-1b.json \
                                   --ragas eval/resultados/ragas_llama3.2-1b__qwen2.5-3b.json

Nada de lo que se guarda en eval/resultados/ se inventa ni se retoca: son los datos crudos.
"""
import argparse
import asyncio
import json
import math
import os
import subprocess
import sys
import threading
import time
import unicodedata
from datetime import datetime
from pathlib import Path

import config

RES = config.RAIZ / "eval" / "resultados"
METRICAS = ("faithfulness", "answer_relevancy", "context_precision")


# ====================== utilidades puras (tests/test_evaluacion.py) ======================
def es_nan(x):
    return x is None or (isinstance(x, float) and math.isnan(x))


def promedio(valores):
    """Promedio ignorando NaN/None; devuelve (promedio|None, n_validos)."""
    v = [x for x in valores if not es_nan(x)]
    return (sum(v) / len(v) if v else None), len(v)


def resumen_ragas(entradas):
    """Promedios por métrica, global y por tipo de pregunta, contando cuántas fallaron.
    `entradas`: lista de {'id','tipo','metricas':{m:{'valor':float|None,'error':str|None}}}."""
    grupos = {"global": entradas}
    for e in entradas:
        grupos.setdefault(e["tipo"], []).append(e)
    salida = {}
    for g, items in grupos.items():
        salida[g] = {"n": len(items)}
        for m in METRICAS:
            vals = [i["metricas"].get(m, {}).get("valor") for i in items]
            media, validos = promedio(vals)
            salida[g][m] = {"media": media, "validos": validos, "fallidos": len(items) - validos}
    return salida


def resumen_generacion(items):
    """Tiempo medio de respuesta y RAM, global y por tipo."""
    def media(campo, its):
        return promedio([i.get(campo) for i in its])[0]
    grupos = {"global": items}
    for i in items:
        grupos.setdefault(i["tipo"], []).append(i)
    return {g: {"n": len(its), "t_total_s": media("t_total_s", its), "t_generacion_s": media("t_generacion_s", its),
                "t_recuperacion_s": media("t_recuperacion_s", its), "ram_pico_ollama_mb": media("ram_pico_ollama_mb", its)}
            for g, its in grupos.items()}


def valores_numericos(filas):
    return [float(x) for fila in filas for x in fila if isinstance(x, (int, float)) or hasattr(x, "as_tuple")]


def faltan_valores(esperados, encontrados, tol=0.011):
    """Valores esperados que no aparecen (con tolerancia de un céntimo) entre los encontrados."""
    return [e for e in esperados if not any(abs(e - f) <= tol for f in encontrados)]


def frase_presente(frase, texto):
    return " ".join(frase.split()) in " ".join(texto.split())


def fmt(x, dec=3):
    return "n/d" if es_nan(x) else f"{x:.{dec}f}"


def tabla_markdown(res_ragas, res_gen=None):
    lineas = ["| Grupo | n | Faithfulness | Answer relevancy | Context precision |", "|---|---|---|---|---|"]
    for g, d in res_ragas.items():
        celdas = [f"{fmt(d[m]['media'])} ({d[m]['validos']}/{d['n']} válidas)" for m in METRICAS]
        lineas.append(f"| {g} | {d['n']} | " + " | ".join(celdas) + " |")
    if res_gen:
        lineas += ["", "| Grupo | n | Tiempo medio total (s) | Recuperación (s) | Generación (s) | RAM pico Ollama (MB) |",
                   "|---|---|---|---|---|---|"]
        for g, d in res_gen.items():
            lineas.append(f"| {g} | {d['n']} | {fmt(d['t_total_s'], 2)} | {fmt(d['t_recuperacion_s'], 2)} | "
                          f"{fmt(d['t_generacion_s'], 2)} | {fmt(d['ram_pico_ollama_mb'], 0)} |")
    return "\n".join(lineas)


def etiqueta(nombre_modelo):
    return nombre_modelo.replace(":", "-").replace("/", "_")


def guardar_json(ruta, datos):
    """Escritura atómica: si se corta a mitad, el archivo anterior no queda corrupto."""
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix(ruta.suffix + ".tmp")
    tmp.write_text(json.dumps(datos, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    os.replace(tmp, ruta)


def cargar_preguntas(ruta, solo=None):
    preguntas = json.loads(Path(ruta).read_text(encoding="utf-8"))["preguntas"]
    if solo:
        ids = {s.strip() for s in solo.split(",")}
        preguntas = [p for p in preguntas if p["id"] in ids]
    return preguntas


# ====================== medición de RAM (Linux, /proc) ======================
def ram_disponible_mb():
    for linea in open("/proc/meminfo"):
        if linea.startswith("MemAvailable"):
            return int(linea.split()[1]) / 1024
    return None


def ram_ollama_mb():
    """Suma de la memoria residente (RSS) de todos los procesos 'ollama' (servidor + runner del modelo)."""
    total = 0
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            if not open(f"/proc/{pid}/comm").read().startswith("ollama"):
                continue
            for linea in open(f"/proc/{pid}/status"):
                if linea.startswith("VmRSS"):
                    total += int(linea.split()[1]) / 1024
        except OSError:
            continue
    return total


class MuestreoRAM(threading.Thread):
    """Mide cada 0,25 s mientras se responde y se queda con el pico de RAM de Ollama y el mínimo disponible."""

    def __init__(self):
        super().__init__(daemon=True)
        self.parar = threading.Event()
        self.pico_ollama, self.min_disponible = 0.0, None

    def run(self):
        while not self.parar.is_set():
            self.pico_ollama = max(self.pico_ollama, ram_ollama_mb())
            d = ram_disponible_mb()
            self.min_disponible = d if self.min_disponible is None else min(self.min_disponible, d)
            time.sleep(0.25)

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *a):
        self.parar.set()
        self.join()


# ====================== fase 1: generar ======================
def cmd_generar(a):
    import rag
    preguntas = cargar_preguntas(a.preguntas, a.solo)
    o = rag.Opciones(top_k=a.top_k, umbral=a.umbral, ef_search=a.ef_search, modelo_llm=a.modelo_llm)
    sistema = rag.Sistema(o)
    print("Calentando el modelo (carga en RAM; no se mide)...")
    rag.generar([("human", "Responde solo: listo")], o)
    time.sleep(3)
    reposo = {"ram_ollama_reposo_mb": ram_ollama_mb(), "ram_disponible_reposo_mb": ram_disponible_mb()}
    print(f"RAM de Ollama en reposo (modelo cargado, sin consulta): {reposo['ram_ollama_reposo_mb']:.0f} MB")
    items = []
    try:
        for p in preguntas:
            with MuestreoRAM() as m:
                s = sistema.responder(p["pregunta"])
            s.update(id=p["id"], tipo=p["tipo"], referencia=p.get("referencia"),
                     esperado_sin_info=p.get("esperado_sin_info", False),
                     ram_pico_ollama_mb=m.pico_ollama, ram_disponible_min_mb=m.min_disponible)
            items.append(s)
            print(f"[{p['id']}] {s['t_total_s']:.1f} s | {(s['respuesta'] or '')[:90]!r}")
    finally:
        sistema.cerrar()
    salida = {"meta": {"fecha": datetime.now().isoformat(timespec="seconds"), "modelo_llm": a.modelo_llm,
                       "temperature": 0, "num_ctx": o.num_ctx, "top_k": a.top_k, "ef_search": a.ef_search,
                       "umbral": a.umbral, "modelo_embeddings": config.MODELO_EMB, "prompt_sistema": o.prompt,
                       "archivo_preguntas": str(a.preguntas), **reposo},
              "resumen": resumen_generacion(items), "items": items}
    ruta = Path(a.salida) if a.salida else RES / f"respuestas_{etiqueta(a.modelo_llm)}{a.sufijo}.json"
    guardar_json(ruta, salida)
    sin = [i for i in items if i["esperado_sin_info"]]
    if sin:
        ok = sum(1 for i in sin if (i["respuesta"] or "").strip() == config.MENSAJE_SIN_INFO)
        print(f"\nCaso sin respuesta: {ok}/{len(sin)} respondieron exactamente el mensaje de 'sin información'.")
    print(f"\nGuardado: {ruta}\nAhora ejecuta:  ollama stop {a.modelo_llm}")


# ====================== juez de RAGAS ======================
def cliente_ollama():
    from openai import AsyncOpenAI
    # La clave es solo una etiqueta: Ollama no la valida. Todo queda en localhost.
    return AsyncOpenAI(api_key="ollama", base_url=config.OLLAMA_URL.rstrip("/") + "/v1")


def importar_ragas():
    """Importa ragas aplicando, si hace falta, el parche de compat_ragas (ver ese módulo)."""
    import compat_ragas
    compat_ragas.importar_ragas()
    if compat_ragas.aviso():
        print(compat_ragas.aviso())


def crear_juez(modelo, cliente):
    importar_ragas()
    from ragas.llms import llm_factory
    try:
        return llm_factory(modelo, client=cliente, temperature=0, max_tokens=2048)
    except TypeError:
        print("AVISO: esta versión de llm_factory no acepta temperature/max_tokens; NO se pudo fijar temperature=0 "
              "en el juez. Revisa la firma con verificar_entorno.py y documéntalo en el README.")
        return llm_factory(modelo, client=cliente)


def crear_embeddings():
    """Embeddings para answer_relevancy: el mismo modelo del pipeline (local, sin descargas nuevas).
    La API de embeddings de RAGAS cambia entre versiones: se prueban dos formas y, si ninguna sirve,
    se devuelve (None, motivo) y answer_relevancy queda registrada como fallida (no se oculta)."""
    importar_ragas()
    errores = []
    try:
        from ragas.embeddings import HuggingFaceEmbeddings
        return HuggingFaceEmbeddings(model=config.MODELO_EMB), None
    except Exception as e:  # noqa: BLE001
        errores.append(f"HuggingFaceEmbeddings: {type(e).__name__}: {e}")
    try:
        from ragas.embeddings import embedding_factory
        return embedding_factory("huggingface", model=config.MODELO_EMB), None
    except Exception as e:  # noqa: BLE001
        errores.append(f"embedding_factory: {type(e).__name__}: {e}")
    return None, " | ".join(errores)


def crear_metricas(juez, embeddings):
    importar_ragas()
    from ragas.metrics.collections import AnswerRelevancy, ContextPrecision, Faithfulness
    metricas = {"faithfulness": Faithfulness(llm=juez), "context_precision": ContextPrecision(llm=juez)}
    if embeddings is not None:
        metricas["answer_relevancy"] = AnswerRelevancy(llm=juez, embeddings=embeddings)
    return metricas


async def puntuar(nombre, metrica, item):
    """Calcula una métrica; ante cualquier fallo devuelve NaN + el motivo (no se oculta)."""
    args = {"user_input": item["pregunta"], "response": item["respuesta_modelo"],
            "retrieved_contexts": item["contextos"], "reference": item["referencia"]}
    pide = {"faithfulness": ("user_input", "response", "retrieved_contexts"),
            "answer_relevancy": ("user_input", "response"),
            "context_precision": ("user_input", "reference", "retrieved_contexts")}[nombre]
    try:
        r = await metrica.ascore(**{k: args[k] for k in pide})
        v = float(getattr(r, "value", r))
        return (None, "el juez devolvió NaN") if math.isnan(v) else (v, None)
    except Exception as e:  # noqa: BLE001 - JSON inválido del juez, timeout, firma distinta...
        return None, f"{type(e).__name__}: {str(e)[:300]}"


EJEMPLO = {"pregunta": "¿Cuál es la capital de Francia?", "contextos": ["París es la capital de Francia."],
           "referencia": "París."}


async def _probar_juez(modelo):
    cli = cliente_ollama()
    # (a) llamada mínima con esquema JSON
    r = await cli.chat.completions.create(model=modelo, temperature=0, response_format={"type": "json_object"},
                                          messages=[{"role": "user", "content": 'Responde solo con este JSON: {"ok": true}'}])
    json.loads(r.choices[0].message.content)
    print("  [OK] llamada mínima con JSON")
    # (b) ejemplo corto conocido: una respuesta fiel debe puntuar más que una inventada
    juez = crear_juez(modelo, cli)
    fiel = {**EJEMPLO, "respuesta_modelo": "La capital de Francia es París."}
    falsa = {**EJEMPLO, "respuesta_modelo": "La capital de Francia es Madrid."}
    m = crear_metricas(juez, None)["faithfulness"]
    (vf, ef), (vx, ex) = await puntuar("faithfulness", m, fiel), await puntuar("faithfulness", m, falsa)
    print(f"  faithfulness respuesta fiel={vf} ({ef or 'ok'}) | inventada={vx} ({ex or 'ok'})")
    return vf is not None and vf >= 0.5 and (vx is None or vx < vf)


def cmd_probar_juez(a):
    print(f"Probando el juez {a.juez} en {config.OLLAMA_URL} ...")
    try:
        ok = asyncio.run(_probar_juez(a.juez))
    except Exception as e:  # noqa: BLE001
        print(f"  [FALLO] {type(e).__name__}: {e}")
        ok = False
    print("JUEZ APTO: puedes lanzar la evaluación completa." if ok else
          "JUEZ NO APTO: no lances la evaluación completa. Prueba otro juez (qwen2.5:1.5b o 7b) y documenta el fallo.")
    return 0 if ok else 1


# ====================== fase 3: evaluar ======================
def cmd_evaluar(a):
    datos = json.loads(Path(a.entrada).read_text(encoding="utf-8"))
    meta, items = datos["meta"], [i for i in datos["items"] if not i.get("esperado_sin_info")]
    try:   # fase 2 del CLAUDE.md: el generador se descarga antes de cargar el juez (best effort)
        subprocess.run(["ollama", "stop", meta["modelo_llm"]], capture_output=True, timeout=30)
    except Exception:  # noqa: BLE001
        pass
    if not a.omitir_prueba and cmd_probar_juez(a) != 0:
        sys.exit("Evaluación cancelada (el juez no pasó la prueba). Usa --omitir-prueba solo si sabes por qué.")
    salida = Path(a.salida) if a.salida else RES / f"ragas_{etiqueta(meta['modelo_llm'])}__{etiqueta(a.juez)}.json"
    hechos = {}
    if a.reanudar and salida.exists():
        hechos = {e["id"]: e for e in json.loads(salida.read_text(encoding="utf-8"))["entradas"]}
        print(f"Reanudando: {len(hechos)} preguntas ya evaluadas")
    juez = crear_juez(a.juez, cliente_ollama())
    embeddings, error_emb = crear_embeddings()
    if error_emb:
        print(f"AVISO: sin embeddings para answer_relevancy ({error_emb}). Se registrará como fallida.")
    metricas = crear_metricas(juez, embeddings)

    async def bucle():
        for it in items:               # UN solo worker: secuencial, por la RAM
            if it["id"] in hechos:
                continue
            t = time.perf_counter()
            e = {"id": it["id"], "tipo": it["tipo"], "metricas": {}}
            for nombre in METRICAS:
                if not it["contextos"]:
                    v, err = None, "sin contextos recuperados"
                elif nombre not in metricas:
                    v, err = None, f"métrica no disponible: {error_emb}"
                else:
                    v, err = await puntuar(nombre, metricas[nombre], it)
                e["metricas"][nombre] = {"valor": v, "error": err}
            e["tiempo_evaluacion_s"] = time.perf_counter() - t
            hechos[it["id"]] = e
            guardar_json(salida, {"meta": {"juez": a.juez, "respuestas": str(a.entrada), "fecha": datetime.now().isoformat(timespec="seconds"),
                                           "respuesta_evaluada": "respuesta_modelo (sin la línea 'Fuentes:' añadida por el código)"},
                                  "entradas": list(hechos.values())})
            fallos = [n for n, m in e["metricas"].items() if m["valor"] is None]
            print(f"[{it['id']}] {e['tiempo_evaluacion_s']:.0f} s | " +
                  " ".join(f"{n}={fmt(m['valor'])}" for n, m in e["metricas"].items()) + (f" | FALLÓ: {fallos}" if fallos else ""))
    asyncio.run(bucle())
    print(f"\nGuardado: {salida}")


# ====================== resumen ======================
def cmd_resumen(a):
    gen = json.loads(Path(a.respuestas).read_text(encoding="utf-8"))
    partes = [f"# Resultados – {gen['meta']['modelo_llm']}", "",
              f"Generado el {gen['meta']['fecha']} (temperature={gen['meta']['temperature']}, top_k={gen['meta']['top_k']}, "
              f"umbral={gen['meta']['umbral']}). RAM de Ollama en reposo: {fmt(gen['meta'].get('ram_ollama_reposo_mb'), 0)} MB.", ""]
    ragas = None
    if a.ragas:
        r = json.loads(Path(a.ragas).read_text(encoding="utf-8"))
        ragas = resumen_ragas(r["entradas"])
        partes += [f"Juez de RAGAS: {r['meta']['juez']}", ""]
        errores = [(e["id"], n, m["error"]) for e in r["entradas"] for n, m in e["metricas"].items() if m["error"]]
        if errores:
            partes += ["## Métricas que fallaron (no se ocultan)", ""] + [f"- {i} / {n}: {err}" for i, n, err in errores] + [""]
    partes += ["## Tablas", "", tabla_markdown(ragas, gen["resumen"]) if ragas else tabla_markdown({}, gen["resumen"])]
    sin = [i for i in gen["items"] if i.get("esperado_sin_info")]
    if sin:
        ok = sum(1 for i in sin if (i["respuesta"] or "").strip() == config.MENSAJE_SIN_INFO)
        partes += ["", f"Caso sin respuesta: {ok}/{len(sin)} respondieron exactamente «{config.MENSAJE_SIN_INFO}»"]
    texto = "\n".join(partes)
    print(texto)
    if a.salida:
        Path(a.salida).write_text(texto + "\n", encoding="utf-8")


# ====================== verificar referencias ======================
def _texto_documento(nombre):
    from extractous import Extractor

    import ingesta
    destino = unicodedata.normalize("NFC", nombre)
    ruta = next(p for p in (config.RAIZ / "data" / "documentos").rglob("*")
                if unicodedata.normalize("NFC", p.name) == destino)
    return ingesta.extraer(ruta, Extractor())[0]


def cmd_verificar(a):
    import consultas
    cat = consultas.cargar_catalogo()
    problemas = 0
    with config.conectar(config.BD_DW) as dw:
        for p in cargar_preguntas(a.preguntas):
            v = p["verificacion"]
            if "consulta" in v:
                c = cat[v["consulta"]]
                _, filas = consultas.ejecutar(c, v.get("parametros", {}), dw)
                dw.rollback()
                falta = faltan_valores(v["valores"], valores_numericos(filas))
                problemas += bool(falta)
                print(f"{p['id']} SQL {v['consulta']}: " + ("OK" if not falta else f"DIFIERE, no aparecen {falta}"))
            if "documento" in v:
                texto = _texto_documento(v["documento"])
                falta = [f for f in v["frases"] if not frase_presente(f, texto)]
                problemas += bool(falta)
                print(f"{p['id']} DOC {v['documento']}: " + ("OK" if not falta else f"NO aparece: {falta}"))
    print("\nTodo coincide. Si además las has leído, marca 'verificada_por_equipo': true." if not problemas else
          f"\n{problemas} referencia(s) no coinciden: corrígelas en {a.preguntas} (la referencia es lo que se "
          "compara con el sistema; si el DW real da otro valor, manda el DW).")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generar", help="fase 1: respuestas + mediciones con el LLM asignado")
    g.add_argument("--preguntas", default=str(config.RAIZ / "eval" / "preguntas.json"))
    g.add_argument("--solo", help="ids separados por coma, p. ej. E1,D2")
    g.add_argument("--modelo-llm", default=config.LLM)
    g.add_argument("--top-k", type=int, default=config.TOP_K)
    g.add_argument("--ef-search", type=int, default=config.EF_SEARCH)
    g.add_argument("--umbral", type=float, default=config.UMBRAL_SIMILITUD)
    g.add_argument("--salida")
    g.add_argument("--sufijo", default="", help="se añade al nombre del archivo (p. ej. _chunk200)")
    j = sub.add_parser("probar-juez", help="prueba mínima del juez")
    j.add_argument("--juez", default=config.JUEZ)
    e = sub.add_parser("evaluar", help="fase 2: RAGAS sobre las respuestas guardadas")
    e.add_argument("--entrada", required=True)
    e.add_argument("--juez", default=config.JUEZ)
    e.add_argument("--salida")
    e.add_argument("--reanudar", action="store_true")
    e.add_argument("--omitir-prueba", action="store_true")
    r = sub.add_parser("resumen", help="tablas en Markdown desde archivos guardados")
    r.add_argument("--respuestas", required=True)
    r.add_argument("--ragas")
    r.add_argument("--salida")
    v = sub.add_parser("verificar-referencias", help="comprueba las referencias contra el DW y los documentos")
    v.add_argument("--preguntas", default=str(config.RAIZ / "eval" / "preguntas.json"))
    a = ap.parse_args()
    sys.exit({"generar": cmd_generar, "probar-juez": cmd_probar_juez, "evaluar": cmd_evaluar,
              "resumen": cmd_resumen, "verificar-referencias": cmd_verificar}[a.cmd](a) or 0)


if __name__ == "__main__":
    main()
