"""RAG de SuperMart: enrutador -> (SQL y/o búsqueda híbrida) -> Llama 3.2 1B -> respuesta con citas.

Ejemplos:
    python src/rag.py --pregunta "¿Cuánto vendió cada región?"
    python src/rag.py --pregunta "..." --top-k 3 --umbral 0.3 --prompt-archivo mi_prompt.txt
    python src/rag.py                       # modo interactivo
    python src/rag.py --pregunta "..." --solo-recuperacion     # sin llamar al LLM (ver el contexto)
"""
import argparse
import json
import re
import time
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache

import config
import consultas
import enrutador
import recuperacion


@dataclass
class Opciones:
    top_k: int = config.TOP_K
    candidatos: int = config.CANDIDATOS
    ef_search: int = config.EF_SEARCH
    umbral: float = config.UMBRAL_SIMILITUD
    modelo_llm: str = config.LLM
    num_ctx: int = config.NUM_CTX
    max_tokens: int = config.MAX_TOKENS_RESPUESTA
    prompt: str = config.PROMPT_SISTEMA
    solo_recuperacion: bool = False


# ---------- funciones puras (tests/test_rag.py) ----------
def item_sql(consulta, columnas, filas):
    return {"fuente": f"consulta:{consulta.nombre}", "fragmento": 1,
            "texto": consultas.a_texto(consulta, columnas, filas)}


def item_doc(fila):
    return {"fuente": fila["documento"], "fragmento": fila["chunk_idx"] + 1, "texto": fila["contenido"]}


def cita(item):
    return f"[{item['fuente']}, fragmento {item['fragmento']}]"


def formatear_contexto(items):
    return "\n\n".join(f"{cita(i)}\n{i['texto']}" for i in items)


def construir_mensajes(prompt, items, pregunta):
    usuario = f"CONTEXTO:\n{formatear_contexto(items)}\n\nPREGUNTA: {pregunta}"
    return [("system", prompt), ("human", usuario)]


def asegurar_citas(respuesta, items):
    """Un modelo de 1B a veces olvida citar o inventa el formato. Si la respuesta no contiene
    NINGUNA cita válida (que corresponda a un fragmento realmente usado), se añade una línea
    'Fuentes:' con los fragmentos del contexto. Esa línea la pone el código, no el modelo."""
    if respuesta.strip() == config.MENSAJE_SIN_INFO:
        return respuesta
    low = respuesta.lower()
    if any(cita(i).lower() in low for i in items):
        return respuesta
    return f"{respuesta.rstrip()}\n\nFuentes: " + ", ".join(cita(i) for i in items)


# ---------- recursos externos ----------
@lru_cache(maxsize=2)
def _llm(modelo, num_ctx, max_tokens):
    from langchain_ollama import ChatOllama
    # temperature=0: respuestas reproducibles, necesario para comparar y evaluar
    return ChatOllama(model=modelo, temperature=0, num_ctx=num_ctx, num_predict=max_tokens,
                      base_url=config.OLLAMA_URL)


def generar(mensajes, o):
    """Llama al LLM y devuelve (texto, tiempo_s, estadísticas de Ollama)."""
    t = time.perf_counter()
    resp = _llm(o.modelo_llm, o.num_ctx, o.max_tokens).invoke(mensajes)
    dt = time.perf_counter() - t
    m = getattr(resp, "response_metadata", {}) or {}
    stats = {"tokens_generados": m.get("eval_count"),
             "carga_modelo_s": (m.get("load_duration") or 0) / 1e9,
             "generacion_ollama_s": (m.get("eval_duration") or 0) / 1e9}
    if stats["tokens_generados"] and stats["generacion_ollama_s"]:
        stats["tokens_por_s"] = stats["tokens_generados"] / stats["generacion_ollama_s"]
    return resp.content.strip(), dt, stats


class Sistema:
    """Agrupa las conexiones y el modelo de embeddings para responder varias preguntas."""

    def __init__(self, opciones=None):
        self.o = opciones or Opciones()
        self.catalogo = consultas.cargar_catalogo()
        self.dw = config.conectar(config.BD_DW)
        self.dv = None                       # se abre solo si hace falta
        self.vec = config.conectar(config.BD_VEC)
        from pgvector.psycopg import register_vector
        register_vector(self.vec)            # una vez por conexión (necesario para pasar/leer vectores)
        self.entidades = enrutador.cargar_entidades(self.dw)
        self.dw.commit()
        recuperacion.cargar_modelo()         # se carga ya: así el tiempo de la 1ª pregunta no lo incluye

    def cerrar(self):
        for c in (self.dw, self.dv, self.vec):
            if c:
                c.close()

    def _conn(self, bd):
        if bd == "dw":
            return self.dw
        if self.dv is None:
            self.dv = config.conectar(config.BD_DV)
        return self.dv

    def responder(self, pregunta):
        o, t0 = self.o, time.perf_counter()
        ruta = enrutador.clasificar(pregunta, self.catalogo, self.entidades)
        items, columnas, filas, c = [], [], [], ruta["consulta"]
        if c:
            conn = self._conn(c.bd)
            columnas, filas = consultas.ejecutar(c, ruta["parametros"], conn)
            conn.commit()
            items.append(item_sql(c, columnas, filas))
        sim_max = None
        if ruta["tipo"] in ("documental", "mixta"):
            q = enrutador.consulta_documental(pregunta, c, columnas, filas)
            r = recuperacion.buscar(self.vec, q, "hibrida", o.top_k, o.candidatos, o.ef_search)
            sim_max = r["sim_max"]
            if sim_max is not None and sim_max >= o.umbral:   # si no, se descartan: sería ruido
                items += [item_doc(f) for f in r["resultados"]]
        t_rec = time.perf_counter() - t0

        salida = {"fecha": datetime.now().isoformat(timespec="seconds"), "pregunta": pregunta,
                  "tipo": ruta["tipo"], "consulta_sql": c.nombre if c else None,
                  "parametros": ruta["parametros"], "sim_max": sim_max, "umbral": o.umbral,
                  "contextos": [i["texto"] for i in items], "fuentes": [cita(i) for i in items],
                  "t_recuperacion_s": t_rec, "t_generacion_s": 0.0, "ollama": {},
                  "respuesta_modelo": None, "respuesta": None, "sin_info_por_umbral": False,
                  "modelo_llm": o.modelo_llm}
        if not items:   # ni SQL ni documentos relevantes: se responde sin gastar una llamada al LLM
            salida.update(respuesta=config.MENSAJE_SIN_INFO, sin_info_por_umbral=True)
        elif not o.solo_recuperacion:
            texto, dt, stats = generar(construir_mensajes(o.prompt, items, pregunta), o)
            salida.update(respuesta_modelo=texto, respuesta=asegurar_citas(texto, items),
                          t_generacion_s=dt, ollama=stats)
        salida["t_total_s"] = time.perf_counter() - t0
        return salida


def imprimir(s):
    print(f"\nTipo: {s['tipo']}" + (f" | consulta SQL: {s['consulta_sql']}" if s["consulta_sql"] else ""))
    if s["respuesta"]:
        print(f"\n{s['respuesta']}")
    else:
        print("\n(solo recuperación) Contexto:\n" + "\n\n".join(f"{f}\n{t}" for f, t in zip(s["fuentes"], s["contextos"])))
    print(f"\nFuentes: {', '.join(s['fuentes']) or '-'}")
    print(f"Tiempo: recuperación {s['t_recuperacion_s']:.2f} s | generación {s['t_generacion_s']:.2f} s "
          f"| total {s['t_total_s']:.2f} s" + (f" | sim_max={s['sim_max']:.3f}" if s["sim_max"] is not None else ""))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pregunta")
    ap.add_argument("--top-k", type=int, default=config.TOP_K)
    ap.add_argument("--candidatos", type=int, default=config.CANDIDATOS)
    ap.add_argument("--ef-search", type=int, default=config.EF_SEARCH)
    ap.add_argument("--umbral", type=float, default=config.UMBRAL_SIMILITUD,
                    help="similitud coseno mínima para usar documentos (por calibrar)")
    ap.add_argument("--modelo-llm", default=config.LLM)
    ap.add_argument("--num-ctx", type=int, default=config.NUM_CTX)
    ap.add_argument("--max-tokens", type=int, default=config.MAX_TOKENS_RESPUESTA)
    ap.add_argument("--prompt-archivo", help="archivo de texto con un prompt del sistema alternativo")
    ap.add_argument("--solo-recuperacion", action="store_true", help="no llama al LLM; muestra el contexto")
    ap.add_argument("--json", action="store_true", help="imprime el resultado completo en JSON")
    ap.add_argument("--registrar", nargs="?", const=str(config.RAIZ / "eval" / "resultados" / "consultas_manuales.jsonl"),
                    help="añade la interacción a un .jsonl (material para la bitácora de IA)")
    a = ap.parse_args()

    prompt = open(a.prompt_archivo, encoding="utf-8").read().strip() if a.prompt_archivo else config.PROMPT_SISTEMA
    o = Opciones(a.top_k, a.candidatos, a.ef_search, a.umbral, a.modelo_llm, a.num_ctx, a.max_tokens,
                 prompt, a.solo_recuperacion)
    sistema = Sistema(o)
    try:
        preguntas = [a.pregunta] if a.pregunta else iter(lambda: input("\nPregunta (vacío para salir): ").strip(), "")
        for p in preguntas:
            s = sistema.responder(p)
            if a.json:
                print(json.dumps(s, ensure_ascii=False, indent=2))
            else:
                imprimir(s)
            if a.registrar:
                with open(a.registrar, "a", encoding="utf-8") as f:
                    f.write(json.dumps(s, ensure_ascii=False) + "\n")
    finally:
        sistema.cerrar()


if __name__ == "__main__":
    main()
