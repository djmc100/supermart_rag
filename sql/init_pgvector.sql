-- Tabla de chunks de documentos para la búsqueda híbrida.
-- Se crea en la base indicada por BD_VEC (por defecto supermart_dv):
--   psql -d supermart_dv -f sql/init_pgvector.sql
-- Es re-ejecutable (IF NOT EXISTS). Para recrearla desde cero: DROP TABLE doc_chunks; y volver a correrlo.
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS doc_chunks (
    id          BIGSERIAL PRIMARY KEY,
    documento   TEXT NOT NULL,          -- nombre del archivo: es lo que se cita
    titulo      TEXT NOT NULL,          -- nombre legible; se antepone a cada chunk (ver README)
    tipo        TEXT NOT NULL,          -- contratos | fichas_tecnicas | manuales | politicas
    chunk_idx   INT  NOT NULL,          -- posición del chunk dentro del documento (desde 0)
    contenido   TEXT NOT NULL,
    metadatos   JSONB,                  -- páginas, tipo de contenido, parámetros de chunking
    modelo_emb  TEXT NOT NULL,          -- modelo que generó el vector (trazabilidad del experimento)
    embedding   vector(384) NOT NULL,   -- all-MiniLM-L6-v2 -> 384 dimensiones
    -- Índice léxico: columna generada, se mantiene sola. Incluye el título para que el nombre
    -- del proveedor/producto cuente en la búsqueda por palabras.
    tsv         tsvector GENERATED ALWAYS AS (to_tsvector('spanish', titulo || ' ' || contenido)) STORED,
    UNIQUE (documento, chunk_idx)       -- clave que hace idempotente la ingesta
);

-- Búsqueda vectorial aproximada (HNSW, distancia coseno)
CREATE INDEX IF NOT EXISTS doc_chunks_emb_hnsw
    ON doc_chunks USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64);
-- Búsqueda léxica (índice invertido)
CREATE INDEX IF NOT EXISTS doc_chunks_tsv_gin ON doc_chunks USING gin (tsv);
