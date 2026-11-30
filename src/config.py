"""Configuración central del proyecto.

Todo lo que se cambia en la defensa (chunk, top_k, ef_search, prompt) tiene aquí su
valor por defecto, y cada script lo puede sobrescribir por línea de comandos.
Las credenciales NO están en el código: salen de variables de entorno o de `.env`.
"""
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def cargar_env(ruta=None):
    """Lee un .env sencillo (CLAVE=valor). No pisa variables ya definidas en el entorno."""
    ruta = Path(ruta) if ruta else RAIZ / ".env"
    if not ruta.exists():
        return
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        clave, valor = linea.split("=", 1)
        os.environ.setdefault(clave.strip(), valor.strip().strip('"').strip("'"))


cargar_env()

# --- Bases de datos (siempre en local) ---
PGHOST = os.getenv("PGHOST", "localhost")
PGPORT = int(os.getenv("PGPORT", "5432"))
PGUSER = os.getenv("PGUSER", "postgres")
PGPASSWORD = os.getenv("PGPASSWORD")  # si es None, psycopg usa ~/.pgpass o el método del servidor
BD_DW = os.getenv("BD_DW", "supermart_dw")   # mercado de datos (modelo dimensional)
BD_DV = os.getenv("BD_DV", "supermart_dv")   # Data Vault
BD_VEC = os.getenv("BD_VEC", BD_DV)          # base donde vive la tabla doc_chunks (pgvector)

# --- Modelos ---
MODELO_EMB = os.getenv("MODELO_EMBEDDINGS", "sentence-transformers/all-MiniLM-L6-v2")
DIM_EMB = 384  # all-MiniLM-L6-v2 y paraphrase-multilingual-MiniLM-L12-v2 producen 384
LLM = os.getenv("LLM_GENERADOR", "llama3.2:1b")
JUEZ = os.getenv("JUEZ_RAGAS", "qwen2.5:3b")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
NUM_CTX = int(os.getenv("NUM_CTX", "4096"))      # contexto pequeño: la RAM es el límite
MAX_TOKENS_RESPUESTA = int(os.getenv("MAX_TOKENS_RESPUESTA", "300"))

# --- Parámetros que se tocan en la defensa ---
CHUNK_SIZE = 500
OVERLAP = 80
TOP_K = 5
CANDIDATOS = 20          # cuántos chunks pide cada búsqueda antes de fusionar con RRF
EF_SEARCH = 40           # precisión/velocidad del índice HNSW
RRF_K = 60
# Similitud coseno mínima para considerar que hay información. Calibrado con
# `python src/pruebas_manuales.py umbral` (ver README, sección "Umbral de «sin información»").
UMBRAL_SIMILITUD = 0.50 # calibrado con pruebas_manuales.py umbral (ver README)

MENSAJE_SIN_INFO = "No tengo información suficiente para responder."

PROMPT_SISTEMA = (
    "Eres un asistente de SuperMart. Responde SOLO con la información del CONTEXTO.\n"
    f"Si el contexto no contiene la respuesta, responde exactamente: '{MENSAJE_SIN_INFO}'\n"
    "Cita las fuentes al final con el formato [documento, fragmento N].\n"
    "Responde en español, en máximo 4 oraciones."
)


def conectar(bd):
    """Abre una conexión psycopg a la base `bd` (importa psycopg aquí para que los
    módulos puros se puedan probar sin tenerlo instalado).

    autocommit=True a propósito: así no quedan transacciones implícitas abiertas (p. ej. tras
    registrar pgvector) que se perderían al cerrar sin commit. Lo que debe ser atómico se
    escribe explícitamente con `with conn.transaction():` (ver ingesta.py y recuperacion.py)."""
    import psycopg
    return psycopg.connect(host=PGHOST, port=PGPORT, user=PGUSER,
                           password=PGPASSWORD, dbname=bd, autocommit=True)
