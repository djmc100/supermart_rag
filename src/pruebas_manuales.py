"""Pruebas guiadas de la fase de recuperación y RAG (lo que en el plan se hace «a mano»), en lote.

  python src/pruebas_manuales.py recuperacion   # compara vectorial / léxica / híbrida con 10 consultas
  python src/pruebas_manuales.py umbral         # ayuda a calibrar el umbral de «sin información»
  python src/pruebas_manuales.py rag            # hace las preguntas al RAG, registra y prepara filas de bitácora

Estos comandos AUTOMATIZAN la ejecución y la tabulación. Lo que sigue siendo del equipo: leer los
resultados, decidir si una respuesta es correcta y escribir cómo se validó.
"""
import argparse
import json
import unicodedata
from datetime import datetime
from pathlib import Path

import config

RES = config.RAIZ / "eval" / "resultados"
MODOS = ("vectorial", "lexica", "hibrida")


# ====================== funciones puras (tests/test_pruebas_manuales.py) ======================
def nfc(texto):
    return unicodedata.normalize("NFC", texto)


def rango_esperado(resultados, prefijos):
    """Posición (desde 1) del primer resultado cuyo documento empieza por alguno de los prefijos; None si no está."""
    for i, f in enumerate(resultados, start=1):
        if any(nfc(f["documento"]).startswith(nfc(p)) for p in prefijos):
            return i
    return None


def ganador(rangos):
    """Qué modos dejan el documento esperado más arriba. `rangos`: {modo: posición|None}."""
    validos = {m: r for m, r in rangos.items() if r is not None}
    if not validos:
        return "ninguno"
    mejor = min(validos.values())
    gana = [m for m, r in validos.items() if r == mejor]
    return "empate" if len(gana) == len(rangos) else " = ".join(gana)


def analizar_umbral(positivas, negativas):
    """positivas: sim_max de preguntas que SÍ deben usar documentos; negativas: de las que deben rechazarse.
    Si todas las positivas superan a todas las negativas, existe un umbral que las separa y se propone
    el punto medio como CANDIDATO (hay que validarlo a mano)."""
    min_pos, max_neg = min(positivas, default=None), max(negativas, default=None)
    separable = min_pos is not None and max_neg is not None and min_pos > max_neg
    return {"min_positivas": min_pos, "max_negativas": max_neg, "separable": separable,
            "candidato": round((min_pos + max_neg) / 2, 2) if separable else None}


def celda(texto, limite=240):
    """Texto seguro para una celda de tabla Markdown: una línea, sin '|' y recortado."""
    t = " ".join(str(texto or "").split()).replace("|", "/")
    return t if len(t) <= limite else t[:limite - 1] + "…"


def fila_bitacora(item, referencia=None):
    ref = f" Referencia del dataset: {celda(referencia, 160)}" if referencia else ""
    return (f"| {item['fecha'][:10]} | {celda(item['pregunta'])} | {celda(item.get('respuesta'))} | "
            f"PENDIENTE: comprobar contra SQL / documento.{ref} | |")


def cargar_json(ruta):
    return json.loads(Path(ruta).read_text(encoding="utf-8"))


# ====================== comandos ======================
def _abrir_busqueda():
    from pgvector.psycopg import register_vector

    import recuperacion
    conn = config.conectar(config.BD_VEC)
    register_vector(conn)
    recuperacion.cargar_modelo()
    return conn, recuperacion


def cmd_recuperacion(a):
    conn, recuperacion = _abrir_busqueda()
    filas, md = [], ["| Id | Consulta | Qué prueba | Vectorial | Léxica | Híbrida | Mejor |", "|---|---|---|---|---|---|---|"]
    try:
        for c in cargar_json(a.consultas)["consultas"]:
            rangos, tops = {}, {}
            for modo in MODOS:
                r = recuperacion.buscar(conn, c["consulta"], modo, a.top_k)["resultados"]
                rangos[modo] = rango_esperado(r, c["esperado_prefijo"])
                tops[modo] = [f"{f['documento']}#{f['chunk_idx'] + 1}" for f in r[:3]]
            g = ganador(rangos)
            filas.append({**c, "rangos": rangos, "top3": tops, "mejor": g})
            fmt = lambda x: "—" if x is None else str(x)  # noqa: E731
            md.append(f"| {c['id']} | {celda(c['consulta'], 70)} | {celda(c['que_prueba'], 60)} | "
                      f"{fmt(rangos['vectorial'])} | {fmt(rangos['lexica'])} | {fmt(rangos['hibrida'])} | {g} |")
            print(md[-1])
    finally:
        conn.close()
    cabecera = [f"# Comparación de modos de búsqueda (top_k={a.top_k})", "",
                "Cada celda es la posición del documento esperado en el top-k (— = no aparece). "
                "«Mejor» sale de comparar esas posiciones; la interpretación (por qué ganó cada modo) la redacta el equipo.", ""]
    RES.mkdir(parents=True, exist_ok=True)
    (RES / "comparacion_modos.json").write_text(json.dumps(filas, ensure_ascii=False, indent=2), encoding="utf-8")
    (RES / "comparacion_modos.md").write_text("\n".join(cabecera + md) + "\n", encoding="utf-8")
    print(f"\nGuardado en {RES / 'comparacion_modos.md'} (y .json)")


def cmd_umbral(a):
    conn, recuperacion = _abrir_busqueda()
    ds = cargar_json(config.RAIZ / "eval" / "preguntas.json")["preguntas"]
    sin = cargar_json(config.RAIZ / "eval" / "preguntas_sin_respuesta.json")["preguntas"]
    filas = []
    try:
        for q in ds + sin:
            grupo = ("positiva" if q["tipo"] in ("documental", "mixta") else
                     "negativa" if q.get("lo_resuelve_el_umbral") else "informativa")
            sim = recuperacion.buscar(conn, q["pregunta"], "vectorial", 1)["sim_max"]
            filas.append({"id": q["id"], "tipo": q["tipo"], "grupo": grupo, "sim_max": sim, "pregunta": q["pregunta"]})
    finally:
        conn.close()
    filas.sort(key=lambda f: -(f["sim_max"] or 0))
    print("| Id | Tipo | Grupo | sim_max | Pregunta |\n|---|---|---|---|---|")
    for f in filas:
        print(f"| {f['id']} | {f['tipo']} | {f['grupo']} | {f['sim_max']:.3f} | {celda(f['pregunta'], 70)} |")
    r = analizar_umbral([f["sim_max"] for f in filas if f["grupo"] == "positiva"],
                        [f["sim_max"] for f in filas if f["grupo"] == "negativa"])
    print(f"\npositivas (deben usar documentos): sim_max mínima = {r['min_positivas']}\n"
          f"negativas (deben rechazarse):      sim_max máxima = {r['max_negativas']}\n"
          f"umbral actual en config.py: {config.UMBRAL_SIMILITUD}")
    print(f"=> Hay umbral que las separa. CANDIDATO: {r['candidato']} (valídalo a mano y ponlo en config.py y README)."
          if r["separable"] else
          "=> NO hay un umbral que separe positivas de negativas: se solapan. No cambies el umbral a ciegas; "
          "documéntalo como limitación y revisa qué preguntas se solapan.")
    print("Las 'informativas' (estructuradas y O3) no cuentan: no usan documentos o su documento SÍ es relevante.")
    RES.mkdir(parents=True, exist_ok=True)
    (RES / "umbral_calibracion.json").write_text(json.dumps({"filas": filas, "analisis": r}, ensure_ascii=False, indent=2), encoding="utf-8")


def cmd_rag(a):
    import rag
    archivos = a.preguntas or [str(config.RAIZ / "eval" / "preguntas_sin_respuesta.json"), str(config.RAIZ / "eval" / "preguntas.json")]
    sistema = rag.Sistema(rag.Opciones(top_k=a.top_k, umbral=a.umbral))
    registro = Path(a.registro)
    registro.parent.mkdir(parents=True, exist_ok=True)
    filas = []
    try:
        for ruta in archivos:
            for p in cargar_json(ruta)["preguntas"]:
                if a.solo and p["id"] not in a.solo.split(","):
                    continue
                s = sistema.responder(p["pregunta"])
                with open(registro, "a", encoding="utf-8") as f:
                    f.write(json.dumps({**s, "id": p["id"]}, ensure_ascii=False) + "\n")
                filas.append(fila_bitacora(s, p.get("referencia")))
                print(f"[{p['id']}] {s['tipo']:<12} {s['t_total_s']:.1f}s  {celda(s['respuesta'], 110)}")
    finally:
        sistema.cerrar()
    borrador = RES / "borrador_bitacora_llm.md"
    borrador.write_text("# Borrador de filas para docs/bitacora_llm_asignado.md\n\n"
                        "Copia las filas importantes a la tabla de la bitácora y COMPLETA «Cómo se validó» tras comprobarlas.\n\n"
                        "| Fecha | Prompt / pregunta | Respuesta (resumida) | Cómo se validó | Qué se cambió después |\n|---|---|---|---|---|\n"
                        + "\n".join(filas) + "\n", encoding="utf-8")
    print(f"\nInteracciones completas: {registro}\nFilas para la bitácora: {borrador}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("recuperacion")
    r.add_argument("--consultas", default=str(config.RAIZ / "eval" / "consultas_recuperacion.json"))
    r.add_argument("--top-k", type=int, default=config.TOP_K)
    sub.add_parser("umbral")
    g = sub.add_parser("rag")
    g.add_argument("--preguntas", nargs="*", help="archivos .json de preguntas (por defecto, sin_respuesta + las 15)")
    g.add_argument("--solo", help="ids separados por coma")
    g.add_argument("--top-k", type=int, default=config.TOP_K)
    g.add_argument("--umbral", type=float, default=config.UMBRAL_SIMILITUD)
    g.add_argument("--registro", default=str(RES / "consultas_manuales.jsonl"))
    a = ap.parse_args()
    {"recuperacion": cmd_recuperacion, "umbral": cmd_umbral, "rag": cmd_rag}[a.cmd](a)


if __name__ == "__main__":
    main()
