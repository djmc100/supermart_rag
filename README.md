# SuperMart RAG – Tarea Extraclase Integradora (Equipo 1 · Llama 3.2 1B)

Sistemas de Información · 4.º año de Ciencia de la Computación · curso 2026-2027.

Pipeline completo sobre el caso SuperMart: **fuentes → ETL en Pentaho → mercado de datos + Data Vault (PostgreSQL) →
documentos (PDF/DOCX) → chunking → embeddings → pgvector → búsqueda híbrida → RAG con Llama 3.2 1B → evaluación con RAGAS.**
Todo corre **de forma nativa en Linux** (sin Docker) y en local: Ollama y PostgreSQL en `localhost`.

```
 ventas.csv, clientes.json,            ┌────────────────────────┐
 productos/proveedores/tiendas.xlsx ──►│ Pentaho PDI (.ktr/.kjb)│──► supermart_dw (mercado)  ┐
                                       └────────────────────────┘──► supermart_dv (Data Vault)│ SQL predefinido
 PDF/DOCX (contratos, fichas,                                                                 ▼
 políticas, manuales) ─► Extractous ─► chunks ─► MiniLM ─► doc_chunks (pgvector+tsvector) ─► ENRUTADOR ─► Llama 3.2 1B ─► respuesta + citas
                                                                  búsqueda híbrida (RRF) ──────┘ (reglas)
```

## 1. Qué LLM y qué orquestador se usaron

| Componente | Elección |
|---|---|
| LLM asignado | **Llama 3.2 1B** (`llama3.2:1b`) vía Ollama, `temperature=0` |
| Orquestación | **LangChain**: se usa `langchain_ollama.ChatOllama` para llamar al modelo. La cadena RAG (enrutar → recuperar → armar contexto → generar → citar) está escrita a mano en `src/rag.py` para que cada paso se pueda explicar y modificar en la defensa. |
| Juez de RAGAS | **`qwen2.5:7b`** vía Ollama (distinto del generador, `temperature=0`). El juez era de libre elección; `qwen2.5:3b` se probó antes y no dio buenos resultados. La fase `evaluar` se ejecutó en **Google Colab** (el resto del pipeline, en la laptop). |
| Embeddings | `sentence-transformers/all-MiniLM-L6-v2` (384 dim.) |

## 2. Cambios respecto al stack base (justificación)

El stack obligatorio (Pentaho, PostgreSQL + pgvector, Extractous, sentence-transformers, RAGAS) **no se cambió**. Estas son las decisiones propias:

| Decisión | Por qué |
|---|---|
| Búsqueda léxica con `tsvector` de PostgreSQL (no BM25 en Python) | Todo queda dentro de la base, sin otro índice que mantener ni cargar en RAM (la laptop tiene ~1,9 GB libres). |
| Consulta léxica con `to_tsquery` y **OR** entre palabras (no `plainto_tsquery`) | `plainto_tsquery` exige que estén *todas* las palabras de la pregunta en el chunk; con preguntas en lenguaje natural casi nunca devolvería nada. Con OR, `ts_rank_cd` ordena por cuántas aparecen y por su cercanía. |
| El título del documento se antepone a cada chunk (para el embedding y para `tsv`) | Los 25 contratos son casi idénticos: sin el nombre del proveedor, un chunk de la «cláusula cuarta» no se distingue del de otro contrato. |
| `doc_chunks` vive en `supermart_dv` (configurable con `BD_VEC`) | La orientación indica pgvector «para el Data Vault y los embeddings». |
| Enrutador por reglas y SQL predefinido | Un modelo de 1B clasifica mal y genera SQL poco fiable (ver `sql/consultas_estructuradas.sql`). |
| Umbral de similitud (**0,50**) → «No tengo información suficiente para responder.» sin llamar al LLM | Evita que el modelo de 1B invente cuando no se recuperó nada relevante. Está calibrado con datos reales, pero las similitudes se solapan: ver la sección «Umbral de “sin información”». |
| Si el modelo no cita, el código añade una línea `Fuentes:` | Un 1B olvida el formato de cita; esa línea la escribe el código (el modelo no se evalúa por ella: RAGAS usa `respuesta_modelo`). |
| `langchain-huggingface` y `rank-bm25` no se usan | Aparecen en `requirements.lock.txt` (están instaladas en el entorno) pero el código no las importa: los embeddings se calculan directamente con sentence-transformers y la búsqueda léxica es `tsvector`. |
| Parche de compatibilidad `src/compat_ragas.py` | Con `ragas 0.4.3` y `langchain-community 0.4.2`, `import ragas` falla (`ModuleNotFoundError: langchain_community.chat_models.vertexai`) aunque no se use Vertex AI. El parche registra un módulo vacío solo para esos imports; bajar `langchain-community` a 0.3.x se descartó porque obligaba a bajar `langchain-core` y rompía `langchain`/`langchain-ollama` 1.x. |

## 3. Requisitos

- Linux. Hardware de referencia (muy limitado): **3,7 GB de RAM** (~1,9 GB disponibles) y 6 GB de swap. Solo **un modelo cargado a la vez**.
- PostgreSQL 16 con la extensión **pgvector**, Ollama, Python 3.10+, Pentaho Data Integration (Spoon/Kitchen).
- Internet **solo una vez** para descargar paquetes y modelos (`llama3.2:1b` ≈ 1,3 GB; juez `qwen2.5:7b` (varios GB; en este equipo corrió en Google Colab); MiniLM ≈ 90 MB). Si hay un cortafuegos (OpenSnitch) que bloquee la descarga, crea una regla temporal.

## 4. Instalación paso a paso

```bash
# 1) Ollama y los modelos (necesita internet una vez)
curl -fsSL https://ollama.com/install.sh | sh
# Limitar a un modelo cargado a la vez (sistema con systemd):
sudo systemctl edit ollama        # añadir bajo [Service]:
#   Environment="OLLAMA_MAX_LOADED_MODELS=1"
#   Environment="OLLAMA_NUM_PARALLEL=1"
sudo systemctl restart ollama
ollama pull llama3.2:1b
ollama pull qwen2.5:7b            # juez de RAGAS (solo fase `evaluar`; necesita ≥ 8 GB libres: aquí se usó Google Colab)

# 2) PostgreSQL + pgvector (ajusta 16 a tu versión)
sudo apt install postgresql-16 postgresql-16-pgvector

# 3) Entorno Python
python3 -m venv .venv && source .venv/bin/activate     # o tu entorno existente
pip install -r requirements.txt
# Modelo de embeddings (una vez, con internet):
python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')"

# 4) Credenciales (NO se suben a Git)
cp .env.example .env && nano .env

# 5) Comprobar que todo está listo
python src/verificar_entorno.py
```

> `requirements.txt` tiene fijadas las versiones directas que se probaron (extractous 0.3.0, ragas 0.4.3, langchain 1.5.0, …) y
> `requirements.lock.txt` es el `pip freeze` completo del entorno real (incluye librerías CUDA que instala `torch`; en una máquina
> sin GPU basta con `pip install -r requirements.txt`).

## 5. Crear las bases y cargarlas con Pentaho

```bash
# Mercado de datos
createdb -U postgres supermart_dw
psql -U postgres -d supermart_dw -f sql/SupermartDW.sql

# Data Vault. Atención: SupermartDV.sql empieza con CREATE DATABASE ... LC_COLLATE='es_CU'.
# Si tu sistema no tiene ese locale falla: crea la base con  createdb -U postgres supermart_dv
# y ejecuta el script sin las primeras líneas de CREATE DATABASE.
psql -U postgres -f sql/SupermartDV.sql

# Tabla de documentos (pgvector) en la base BD_VEC (por defecto supermart_dv)
psql -U postgres -d supermart_dv -f sql/init_pgvector.sql
```

Los trabajos de PDI leen las credenciales de las variables `PG_USER` y `PG_PASS` (están en los `.ktr`/`.kjb`; no hay contraseñas en el repo).
Defínelas en `~/.kettle/kettle.properties`:

```
PG_USER=postgres
PG_PASS=tu_clave
```

Luego, desde Spoon o con Kitchen (la ruta de `kitchen.sh` depende de dónde instalaste PDI):

```bash
kitchen.sh -file=pentaho/Trabajos/Job_Carga_DW.kjb -level=Basic
kitchen.sh -file=pentaho/Trabajos/Job_Carga_DV.kjb -level=Basic
```

Evidencia del ETL (guárdala en `docs/evidencias_etl.md`):

```bash
psql -U postgres -d supermart_dw -f sql/conteo_filas_dw.sql
psql -U postgres -d supermart_dv -f sql/conteo_filas_dv.sql
```

Según la lógica de PDI sobre los datos fuente, `fact_ventas` debe quedar con **474 filas** (500 leídas − 26 rechazadas por cantidad ≤ 0, que quedan en `pentaho/rechazados/`). Confirmado con los conteos reales: ver `docs/evidencias_etl.md`.

## 6. Ejecutar el pipeline

```bash
# Ingesta de los 200 documentos (idempotente: repetirla no duplica)
python src/ingesta.py --dry-run                    # solo extrae y trocea (sin BD ni embeddings)
python src/ingesta.py                              # chunk_size=500, overlap=80
python src/ingesta.py --chunk-size 200 --overlap 40

# Probar la recuperación por separado (para comparar vectorial / léxica / híbrida)
python src/recuperacion.py --consulta "plazo de reposición Molinos del Sur" --modo vectorial
python src/recuperacion.py --consulta "plazo de reposición Molinos del Sur" --modo lexica
python src/recuperacion.py --consulta "plazo de reposición Molinos del Sur" --modo hibrida

# Preguntar (un solo comando)
python src/rag.py --pregunta "¿Cuáles son las ventas netas totales por región?"
python src/rag.py                                  # modo interactivo
python src/rag.py --pregunta "..." --solo-recuperacion   # ver el contexto sin llamar al LLM
python src/rag.py --pregunta "..." --registrar     # guarda la interacción para la bitácora de IA
```

### Pruebas guiadas de recuperación y RAG (en lote, no una a una)

```bash
python src/pruebas_manuales.py recuperacion   # 10 consultas (eval/consultas_recuperacion.json) en los 3 modos -> eval/resultados/comparacion_modos.md
python src/pruebas_manuales.py umbral         # sim_max de las 15 preguntas + 4 sin respuesta -> candidato de umbral
python src/pruebas_manuales.py rag            # pregunta todo al RAG, registra y prepara filas -> eval/resultados/borrador_bitacora_llm.md
```

- `recuperacion` automatiza la tabla «cuándo gana la vectorial y cuándo la léxica»: muestra en qué posición aparece el documento esperado con cada modo. Las consultas son una propuesta: cámbialas o amplíalas. La explicación de *por qué* gana cada modo la redactas tú (ejemplos para el informe).
- `umbral` imprime la similitud máxima de cada pregunta. Si todas las que deben usar documentos superan a todas las que deben rechazarse, propone el punto medio como **candidato** (si se solapan, no propone nada: documéntalo como limitación). O3 se excluye del cálculo a propósito: su documento es relevante, así que solo puede resolverla el modelo. Pon el valor elegido en `UMBRAL_SIMILITUD` (`src/config.py`) y anota el criterio aquí.
- `rag` deja las respuestas completas en `eval/resultados/consultas_manuales.jsonl` y un borrador de filas para `docs/bitacora_llm_asignado.md` con «Cómo se validó» en **PENDIENTE**: lo completas tú tras comprobar cada respuesta contra SQL o el documento.

### Umbral de «sin información» (`UMBRAL_SIMILITUD = 0.50`)

Calibrado con `python src/pruebas_manuales.py umbral`, que calcula la similitud coseno máxima (`sim_max`) de cada pregunta
(salida cruda en `eval/resultados/umbral_calibracion.json`):

| Grupo | sim_max |
|---|---|
| Contestables con documentos (D1–D5 y M1–M5) | de 0,543 (M3, la más baja) a 0,751 (M5) |
| Deben rechazarse (fuera de dominio) | O4 0,666 · O2 0,649 · O1 0,455 |
| O3 (la política es relevante, pero no trae la cifra) | 0,685 |
| Estructuradas (E1–E5; usan SQL, no documentos) | 0,462–0,584 (no cuentan) |

El script no encuentra ningún umbral que separe las contestables de las que deben rechazarse (0,543 < 0,666): **se solapan**. Se fijó
**0,50**, por debajo de la contestable más baja, para que el umbral no descarte ninguna pregunta que sí tiene respuesta. Efecto medido
sobre las 4 preguntas sin respuesta (`eval/resultados/respuestas_llama3.2-1b_sin_respuesta.json`): el umbral solo corta **O1**
(6,5 s, sin llamar al LLM); **O2, O3 y O4** superan el umbral y las resuelve el propio Llama respondiendo «No tengo información
suficiente para responder.» (unos 375–430 s cada una). Con el valor inicial 0,25 el umbral no cortaba ninguna. Los 4 casos acertaron,
pero 3 de 4 dependen del modelo y no del umbral: es una limitación documentada (ver `docs/analisis_llm.md`). Se puede cambiar en la
defensa con `--umbral`.

## 7. Evaluación (en fases; ver `src/evaluacion.py`)

```bash
python src/evaluacion.py verificar-referencias      # referencias del dataset vs DW real y documentos
python src/evaluacion.py generar                    # fase 1: Llama 1B responde y se miden tiempo y RAM
python src/evaluacion.py generar --preguntas eval/preguntas_sin_respuesta.json --sufijo _sin_respuesta
ollama stop llama3.2:1b                             # libera la RAM antes del juez
python src/evaluacion.py probar-juez                # prueba mínima del juez: si falla, NO seguir
python src/evaluacion.py evaluar --entrada eval/resultados/respuestas_llama3.2-1b.json --juez qwen2.5:7b   # lento en CPU
python src/evaluacion.py resumen --respuestas eval/resultados/respuestas_llama3.2-1b.json \
       --ragas eval/resultados/ragas_llama3.2-1b__qwen2.5-7b.json --salida eval/resultados/resumen_llama3.2-1b.md
```

- Cierra el navegador y otras aplicaciones al generar y al evaluar. La fase `evaluar` solo lee el archivo guardado: puede correr en otra máquina con más RAM (con `qwen2.5:7b` si tiene ≥ 8 GB libres).
- RAGAS en CPU es **lento**: lánzalo por la noche o por lotes (`--reanudar` continúa donde se quedó).
- Si el juez devuelve NaN o JSON inválido, **no se oculta**: queda en el archivo con su motivo y el resumen lo lista.
- Los archivos de `eval/resultados/` son datos crudos: no se editan a mano.
- `answer_relevancy` necesita embeddings; se usa el mismo MiniLM local. La API de embeddings de RAGAS cambia entre versiones: si falla, `evaluar` lo registra y el motivo sale en el resumen.

**Mediciones para la diapositiva comparativa:** `generar` guarda tiempo medio, RAM de Ollama en reposo (modelo cargado, sin consulta) y pico durante la respuesta. Compleméntalo mirando `htop` y `ollama ps` durante la defensa.

## 8. Parámetros que se cambian en la defensa

| Cambio | Cómo |
|---|---|
| Tamaño de chunk / solape | `python src/ingesta.py --chunk-size 200 --overlap 40` (re-ingesta sin duplicar) |
| Prompt del sistema | `python src/rag.py --pregunta "..." --prompt-archivo mi_prompt.txt` (o editar `PROMPT_SISTEMA` en `src/config.py`) |
| `top_k` / `ef_search` / umbral | `--top-k 3`, `--ef-search 100`, `--umbral 0.3` |
| Modelo de embeddings (experimento extra) | `python src/ingesta.py --modelo sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` y `MODELO_EMBEDDINGS=...` en `.env` (también 384 dim.) |

Ver `docs/guia_defensa.md`.

## 9. Pruebas automáticas

```bash
python -m unittest discover -s tests -v
```

Cubren: chunking, `tsquery`, RRF y fusión, enrutador (las 15 preguntas + 4 fuera de dominio), citas, métricas/resúmenes, coherencia del dataset y las 15 consultas SQL ejecutadas **sobre SQLite** con los datos reales del caso (réplica de la limpieza de PDI en `tests/helpers_sqlite.py`).
**No cubren** PostgreSQL/pgvector, Extractous, Ollama ni RAGAS: eso solo se valida ejecutando el pipeline real (ver la columna «Validación» de `docs/bitacora_ia.md`).

## 10. Estructura del repositorio

```
README.md  requirements.txt  requirements.lock.txt  .env.example  .gitignore
docs/      bitacora_ia.md  bitacora_llm_asignado.md  manual_usuario.md  analisis_llm.md  guia_defensa.md  evidencias_etl.md
pentaho/   Trabajos/ Transformaciones/ datos/ rechazados/
sql/       SupermartDW.sql SupermartDV.sql Gobernanza_supermart_dv.sql init_pgvector.sql
           consultas_estructuradas.sql conteo_filas_dw.sql conteo_filas_dv.sql
data/documentos/   contratos/ fichas_tecnicas/ manuales/ politicas/   (originales, no modificar)
src/       config.py texto.py consultas.py enrutador.py ingesta.py recuperacion.py rag.py evaluacion.py
           pruebas_manuales.py compat_ragas.py verificar_entorno.py
eval/      preguntas.json preguntas_sin_respuesta.json consultas_recuperacion.json resultados/
tests/
```

## 11. Límites y hallazgos conocidos (para el análisis)

- Los documentos están muy **plantillados**: los 25 contratos solo cambian en el nombre, el país, el ID y la fecha; las políticas tienen tres apartados genéricos y los manuales, pasos genéricos. Muchas preguntas documentales son, por tanto, difíciles de distinguir por contenido y dependen del título del documento.
- El caso de estudio habla de 12 tiendas y 6 categorías en 3 regiones; los datos fuente traen **8 tiendas** (3 Occidente, 3 Centro, 2 Oriente). Las respuestas siguen los datos cargados.
- La edad y el rango de edad de `dim_cliente` se calculan con la fecha de la carga (PDI usa la fecha actual), así que cambian con el tiempo.
- MiniLM está entrenado sobre todo en inglés; con documentos en español rinde peor. El modelo multilingüe es un experimento extra (sección 8).
- Un modelo de 1B puede ignorar el contexto y alucinar aunque el prompt sea estricto: es parte del análisis (`docs/analisis_llm.md`), que se redacta **con resultados reales**.
- **Tiempos y RAM medidos en una laptop con ~0,7 GB de RAM disponible en reposo** (`ram_disponible_reposo_mb` en `respuestas_llama3.2-1b.json`): Llama 3.2 1B tardó de media ~384 s por pregunta (~1 token/s). Con esa presión de memoria el sistema paginó y la RAM de Ollama que mide `evaluacion.py` (suma del RSS de los procesos `ollama`) salió de solo 19–37 MB, un valor que no representa el consumo real del modelo: contrástalo con `ollama ps` y `htop` antes de citarlo (ver `docs/analisis_llm.md`).
- El umbral de similitud no separa las preguntas fuera de dominio de las contestables (sección 6, «Umbral de “sin información”»): las preguntas sin respuesta O2, O3 y O4 las resuelve el modelo, no el umbral.

## 12. Subir a GitHub

```bash
git remote add origin git@github.com:USUARIO/supermart_rag.git
git push -u origin main
```

`.env`, entornos virtuales, `CLAUDE.md` y `.claude/` están en `.gitignore`. Los commits usan un autor genérico (`Equipo 1 - Sistemas de Informacion`).
Para poner el autor real **antes del primer `git push`** (esto reescribe la historia, así que no lo hagas después de publicarla) y **conservando las fechas originales**:

```bash
git config user.name "Tu Nombre" && git config user.email "tu_correo@ejemplo.com"
git rebase -r --root --exec 'git commit --amend --no-edit --author="Tu Nombre <tu_correo@ejemplo.com>"'
git log --format='%h %an <%ae> %ad' --date=short     # comprobar
```

(No uses `--reset-author`: pondría la fecha de hoy a todos los commits.)

## 13. Reproducibilidad

Antes de entregar, que **una persona que no lo haya montado** clone el repo en una máquina limpia (o usuario nuevo) y siga solo este README. Todo lo que falle se corrige aquí.
