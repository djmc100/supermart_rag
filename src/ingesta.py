"""Ingesta de documentos: Extractous -> chunking -> embeddings -> tabla doc_chunks (pgvector).

Ejemplos:
    python src/ingesta.py                                  # parámetros por defecto (500 / 80)
    python src/ingesta.py --chunk-size 200 --overlap 40    # modificación típica de la defensa
    python src/ingesta.py --dry-run                        # solo extrae y trocea, sin BD ni embeddings
    python src/ingesta.py --solo Contrato                  # solo los documentos cuyo nombre contenga 'Contrato'

Es idempotente: antes de insertar los chunks de un documento se borran los suyos (misma transacción),
así repetirla no duplica nada y cambiar chunk_size no deja chunks viejos.
"""
import argparse
import re
import sys
from pathlib import Path

import config

EXTENSIONES = {".pdf", ".docx"}


# ---------- funciones puras (se prueban en tests/test_ingesta.py) ----------
def limpiar_texto(texto):
    """Quita ruido de la extracción: saltos de página, espacios repetidos y líneas en blanco de más."""
    texto = texto.replace("\f", "\n").replace("\r", "")
    texto = re.sub(r"[ \t]+", " ", texto)
    texto = re.sub(r" *\n *", "\n", texto)
    return re.sub(r"\n{3,}", "\n\n", texto).strip()


def chunkear(texto, tam=config.CHUNK_SIZE, solape=config.OVERLAP):
    """Trocea por caracteres: ventanas de `tam` que avanzan `tam - solape`.
    El solape evita perder una frase que cae justo en la frontera entre dos chunks."""
    if tam <= 0 or not 0 <= solape < tam:
        raise ValueError(f"Parámetros inválidos: chunk_size={tam}, overlap={solape} (overlap debe ser < chunk_size)")
    paso = tam - solape
    trozos = (texto[i:i + tam] for i in range(0, len(texto), paso))
    return [t.strip() for t in trozos if t.strip()]


def titulo_de(nombre_archivo):
    """'Contrato_Proveedor_3_Quesería_San_Juan.pdf' -> 'Contrato Proveedor 3 Quesería San Juan'."""
    base = Path(nombre_archivo).stem
    return re.sub(r"\s+", " ", base.replace("_", " ")).strip()


def tipo_de(ruta, base):
    """El tipo es la carpeta de primer nivel dentro de data/documentos (contratos, manuales, ...)."""
    partes = Path(ruta).relative_to(base).parts
    return partes[0] if len(partes) > 1 else "otros"


def preparar_filas(nombre, tipo, texto, metadatos, tam, solape):
    """Devuelve una fila por chunk (sin el vector todavía). `texto_emb` es lo que se convierte en
    vector: el título va delante porque los contratos son casi idénticos entre sí y, sin el nombre
    del proveedor, un chunk de la cláusula cuarta no se distinguiría del de otro contrato."""
    titulo = titulo_de(nombre)
    filas = []
    for i, trozo in enumerate(chunkear(limpiar_texto(texto), tam, solape)):
        filas.append({"documento": nombre, "titulo": titulo, "tipo": tipo, "chunk_idx": i,
                      "contenido": trozo, "texto_emb": f"{titulo}\n{trozo}",
                      "metadatos": {**metadatos, "chunk_size": tam, "overlap": solape}})
    return filas


# ---------- partes que dependen de librerías externas ----------
def listar_documentos(base, filtro=None):
    docs = sorted(p for p in Path(base).rglob("*") if p.suffix.lower() in EXTENSIONES)
    return [p for p in docs if not filtro or filtro.lower() in p.name.lower()]


def extraer(ruta, extractor):
    """Extractous devuelve (texto, metadatos). Se conserva solo lo útil para citar."""
    texto, meta = extractor.extract_file_to_string(str(ruta))

    def primero(clave):
        v = meta.get(clave)
        return v[0] if isinstance(v, list) and v else v

    datos = {"paginas": primero("xmpTPg:NPages"), "content_type": primero("Content-Type")}
    return texto, {k: v for k, v in datos.items() if v is not None}


INSERTAR = """INSERT INTO doc_chunks (documento, titulo, tipo, chunk_idx, contenido, metadatos, modelo_emb, embedding)
              VALUES (%(documento)s, %(titulo)s, %(tipo)s, %(chunk_idx)s, %(contenido)s, %(metadatos)s,
                      %(modelo_emb)s, %(embedding)s)"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--docs", default=str(config.RAIZ / "data" / "documentos"))
    ap.add_argument("--chunk-size", type=int, default=config.CHUNK_SIZE)
    ap.add_argument("--overlap", type=int, default=config.OVERLAP)
    ap.add_argument("--modelo", default=config.MODELO_EMB, help="modelo de sentence-transformers")
    ap.add_argument("--solo", help="procesar solo documentos cuyo nombre contenga este texto")
    ap.add_argument("--dry-run", action="store_true", help="no usa BD ni embeddings: solo muestra estadísticas")
    ap.add_argument("--reiniciar", action="store_true", help="TRUNCATE de doc_chunks (pide confirmación)")
    ap.add_argument("--batch", type=int, default=32, help="tamaño de lote para los embeddings")
    a = ap.parse_args()

    docs = listar_documentos(a.docs, a.solo)
    if not docs:
        sys.exit(f"No hay documentos en {a.docs}")

    from extractous import Extractor
    extractor = Extractor()

    conn = modelo = None
    Jsonb = None
    if not a.dry_run:
        from pgvector.psycopg import register_vector
        from psycopg.types.json import Jsonb
        from sentence_transformers import SentenceTransformer
        modelo = SentenceTransformer(a.modelo)
        conn = config.conectar(config.BD_VEC)
        register_vector(conn)
        if a.reiniciar:
            if input("Esto BORRA todos los chunks. Escribe 'si' para continuar: ").strip().lower() != "si":
                sys.exit("Cancelado.")
            conn.execute("TRUNCATE doc_chunks RESTART IDENTITY")
            conn.commit()

    total = 0
    for ruta in docs:
        texto, meta = extraer(ruta, extractor)
        filas = preparar_filas(ruta.name, tipo_de(ruta, a.docs), texto, meta, a.chunk_size, a.overlap)
        if not filas:
            print(f"AVISO: {ruta.name} no produjo texto (¿PDF escaneado?)")
            continue
        if not a.dry_run:
            vectores = modelo.encode([f["texto_emb"] for f in filas], batch_size=a.batch,
                                     normalize_embeddings=True)  # normalizado: coseno = producto punto
            for f, v in zip(filas, vectores):
                f["embedding"], f["modelo_emb"] = v, a.modelo
                f["metadatos"] = Jsonb(f["metadatos"])   # columna JSONB
            with conn.transaction():
                conn.execute("DELETE FROM doc_chunks WHERE documento = %s", (ruta.name,))
                with conn.cursor() as cur:
                    cur.executemany(INSERTAR, filas)
        total += len(filas)
        print(f"{ruta.name}: {len(filas)} chunks")

    print(f"\nTotal: {len(docs)} documentos, {total} chunks "
          f"(chunk_size={a.chunk_size}, overlap={a.overlap}){' [dry-run]' if a.dry_run else ''}")
    if conn:
        n = conn.execute("SELECT count(*) FROM doc_chunks").fetchone()[0]
        print(f"Filas en doc_chunks: {n}")
        conn.close()


if __name__ == "__main__":
    main()
