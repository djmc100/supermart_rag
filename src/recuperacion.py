"""Búsqueda híbrida sobre doc_chunks: vectorial (pgvector, coseno, HNSW) + léxica (tsvector) + RRF.

Uso suelto (para probar y comparar modos):
    python src/recuperacion.py --consulta "plazo de reposición Molinos del Sur" --modo hibrida
    python src/recuperacion.py --consulta "..." --modo vectorial --top-k 10 --ef-search 100
"""
import argparse
import re
from functools import lru_cache

import config

SQL_VECTORIAL = """
    SELECT id, documento, titulo, chunk_idx, contenido, 1 - (embedding <=> %(v)s) AS sim
    FROM doc_chunks
    ORDER BY embedding <=> %(v)s
    LIMIT %(k)s"""

# ts_rank_cd tiene en cuenta cuán juntas están las palabras buscadas, no solo cuántas hay.
SQL_LEXICA = """
    SELECT id, documento, titulo, chunk_idx, contenido, ts_rank_cd(tsv, q) AS puntaje
    FROM doc_chunks, to_tsquery('spanish', %(q)s) AS q
    WHERE tsv @@ q
    ORDER BY puntaje DESC, id
    LIMIT %(k)s"""


# ---------- funciones puras (tests/test_recuperacion.py) ----------
def construir_tsquery(pregunta):
    """Convierte la pregunta en 'palabra1 | palabra2 | ...'.
    Con plainto_tsquery todas las palabras tendrían que estar en el chunk (AND) y una pregunta
    en lenguaje natural casi nunca cumpliría eso; con OR, ts_rank_cd ordena por cuántas aparecen.
    Se conservan las tildes porque el diccionario 'spanish' del índice las trata igual que en el texto."""
    pal = re.findall(r"[^\W_]+", pregunta.lower())
    return " | ".join(dict.fromkeys(p for p in pal if len(p) > 2))


def rrf(listas, k=config.RRF_K, top=config.TOP_K):
    """Reciprocal Rank Fusion: cada lista aporta 1/(k + rango) a cada id. No hace falta normalizar
    puntuaciones (el coseno y ts_rank_cd no están en la misma escala). Devuelve [(id, puntos)]."""
    puntos = {}
    for lista in listas:
        for rango, chunk_id in enumerate(lista, start=1):
            puntos[chunk_id] = puntos.get(chunk_id, 0) + 1 / (k + rango)
    return sorted(puntos.items(), key=lambda x: (-x[1], x[0]))[:top]


def fusionar(filas_vec, filas_lex, top_k=config.TOP_K, rrf_k=config.RRF_K):
    """Une los resultados de las dos búsquedas (listas de dicts con 'id') con RRF y anota,
    para cada chunk, su rango en cada lista (útil para explicar cuándo gana cada una)."""
    por_id = {}
    for lista, campo in ((filas_vec, "rango_vec"), (filas_lex, "rango_lex")):
        for rango, fila in enumerate(lista, start=1):
            por_id.setdefault(fila["id"], dict(fila))[campo] = rango
    ranking = rrf([[f["id"] for f in filas_vec], [f["id"] for f in filas_lex]], rrf_k, top_k)
    salida = []
    for chunk_id, puntos in ranking:
        fila = por_id[chunk_id]
        fila["rrf"] = puntos
        salida.append(fila)
    return salida


# ---------- acceso a datos ----------
@lru_cache(maxsize=2)
def cargar_modelo(nombre=config.MODELO_EMB):
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(nombre)


def _dicts(cur):
    cols = [d.name for d in cur.description]
    return [dict(zip(cols, f)) for f in cur.fetchall()]


def buscar(conn, consulta, modo="hibrida", top_k=config.TOP_K, candidatos=config.CANDIDATOS,
           ef_search=config.EF_SEARCH, rrf_k=config.RRF_K, modelo=None):
    """Devuelve {'resultados': [...], 'sim_max': float|None}.
    sim_max es la mayor similitud coseno entre los candidatos vectoriales: sirve para decidir
    si hay información suficiente (umbral) sin gastar una llamada al LLM."""
    # La conexión debe tener registrado el adaptador de pgvector (register_vector): lo hacen
    # Sistema.__init__ y main(), una sola vez por conexión.
    vec_filas, lex_filas = [], []
    with conn.transaction():
        if modo in ("hibrida", "vectorial"):
            modelo = modelo or cargar_modelo()
            v = modelo.encode([consulta], normalize_embeddings=True)[0]
            # set_config(..., true) vale solo para esta transacción
            conn.execute("SELECT set_config('hnsw.ef_search', %s, true)", (str(ef_search),))
            vec_filas = _dicts(conn.execute(SQL_VECTORIAL, {"v": v, "k": candidatos}))
        if modo in ("hibrida", "lexica"):
            q = construir_tsquery(consulta)
            if q:
                lex_filas = _dicts(conn.execute(SQL_LEXICA, {"q": q, "k": candidatos}))
    sim_max = max((f["sim"] for f in vec_filas), default=None)
    if modo == "vectorial":
        res = [dict(f, rango_vec=i) for i, f in enumerate(vec_filas[:top_k], start=1)]
    elif modo == "lexica":
        res = [dict(f, rango_lex=i) for i, f in enumerate(lex_filas[:top_k], start=1)]
    else:
        res = fusionar(vec_filas, lex_filas, top_k, rrf_k)
    return {"resultados": res, "sim_max": sim_max}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--consulta", required=True)
    ap.add_argument("--modo", choices=["hibrida", "vectorial", "lexica"], default="hibrida")
    ap.add_argument("--top-k", type=int, default=config.TOP_K)
    ap.add_argument("--candidatos", type=int, default=config.CANDIDATOS)
    ap.add_argument("--ef-search", type=int, default=config.EF_SEARCH)
    a = ap.parse_args()
    from pgvector.psycopg import register_vector
    with config.conectar(config.BD_VEC) as conn:
        register_vector(conn)
        r = buscar(conn, a.consulta, a.modo, a.top_k, a.candidatos, a.ef_search)
    print(f"modo={a.modo} top_k={a.top_k} sim_max={r['sim_max']}")
    for f in r["resultados"]:
        print(f"- [{f['documento']}, fragmento {f['chunk_idx'] + 1}] sim={f.get('sim')} "
              f"rango_vec={f.get('rango_vec')} rango_lex={f.get('rango_lex')} rrf={f.get('rrf')}")
        print("    " + f["contenido"][:160].replace("\n", " "))


if __name__ == "__main__":
    main()
