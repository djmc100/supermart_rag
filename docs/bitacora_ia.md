# Bitácora de uso de IA – Tarea Extraclase RAG SuperMart (Equipo 1)

Esta bitácora cubre el **asistente de programación (Claude, de Anthropic)**: cada tarea que se le
encargó, qué produjo y cómo se validó. La entrada se escribe cuando el asistente termina la tarea; el campo
**Validación** lo completa el equipo después de comprobarlo (mientras no lo haga, dice PENDIENTE).

Los prompts enviados al **LLM asignado (Llama 3.2 1B vía Ollama)** y cómo se validaron sus respuestas
están en [`bitacora_llm_asignado.md`](bitacora_llm_asignado.md) (se alimenta con `python src/rag.py --registrar`).

> Aviso de transparencia: el esqueleto del código se generó en una sesión de chat con Claude **sin
> acceso a PostgreSQL, Ollama ni a los paquetes del pipeline** (sin red). Por eso las pruebas que se
> pudieron ejecutar allí fueron solo las de lógica pura y las consultas SQL sobre SQLite (ver
> `tests/`). Todo lo que toca PostgreSQL, pgvector, Extractous, Ollama o RAGAS está **sin ejecutar**
> hasta que el equipo lo corra y complete la validación de cada entrada.

## Entradas

### 2026-11-21 – Estructura inicial del repositorio y Git
- Petición: preparar el repositorio `supermart_rag` con toda la estructura Git para subirlo luego a GitHub, a partir del zip con los datos, los trabajos PDI y los SQL ya hechos.
- Resultado: `git init`, `.gitignore` (excluye `.env`, entornos virtuales, `CLAUDE.md`, `.claude/`, modelos); primer commit con `data/`, `pentaho/` y `sql/`. Se renombraron 7 PDF de contratos cuyo nombre traía secuencias literales `#U00ed`/`#U00e1`/… (artefacto del zip) a sus caracteres reales (á, í, ó).
- Validación: PENDIENTE (el equipo comprueba que los nombres de los 25 contratos coinciden con los de su carpeta original y que el repo clona bien).
- Cambios posteriores: –

### 2026-11-21 – Fase 0: configuración y verificación de entorno
- Petición: dejar listo el entorno según el plan de trabajo (config, dependencias, variables de entorno).
- Resultado: `src/config.py` (parámetros por defecto, lectura de `.env`), `src/texto.py`, `requirements.txt` (sin versiones fijadas: no se pudo hacer `pip freeze` sin el entorno real), `.env.example`, `src/verificar_entorno.py` (muestra versiones y firmas reales de las APIs de RAGAS/Extractous/LangChain, estado de Ollama y de las bases).
- Validación: PENDIENTE (correr `python src/verificar_entorno.py` en la laptop y corregir lo que falte; luego `pip freeze > requirements.lock.txt` y fijar versiones).
- Cambios posteriores: –

### 2026-11-21 – Fase 1: consultas SQL estructuradas y evidencia del ETL
- Petición: escribir las consultas SQL útiles para las preguntas estructuradas (ventas por región, producto, tienda, clientes, etc.) y los scripts para contar filas por tabla como evidencia, sin que el LLM de 1B genere SQL.
- Resultado: `sql/consultas_estructuradas.sql` (15 consultas predefinidas con metadatos: palabras que las activan, parámetros, db), `src/consultas.py` (parser del catálogo, ejecución y formato del resultado), `sql/conteo_filas_dw.sql` y `sql/conteo_filas_dv.sql`, y pruebas `tests/test_consultas_sqlite.py`. Para poder probar las consultas sin PostgreSQL, `tests/helpers_sqlite.py` replica en SQLite la limpieza de PDI sobre los datos de `pentaho/datos/`.
- Hallazgos durante la tarea: (1) con la lógica de PDI se cargan 474 hechos (500 − 26 rechazados por cantidad ≤ 0), lo que coincide con los 26 registros de `pentaho/rechazados/`; (2) las tiendas del Excel son 8 (3 Occidente, 3 Centro, 2 Oriente), no las 12 del enunciado del caso; (3) el redondeo de PDI (`Math.round` de JavaScript) difiere en céntimos del de Python/pandas, por eso los valores de referencia se calcularon imitando el de JavaScript.
- Validación: PENDIENTE (el equipo ejecuta `psql -d supermart_dw -f sql/conteo_filas_dw.sql` y las consultas en el DW real y comprueba que los resultados coinciden con los de las pruebas; las pruebas con SQLite solo validan sintaxis y lógica, no el contenido real de PostgreSQL).
- Cambios posteriores: –

### 2026-11-21 – Fase 2: ingesta de documentos (Extractous, chunking, embeddings, pgvector)
- Petición: construir la ingesta según el plan: extracción con Extractous, chunking con `chunk_size`/`overlap` por línea de comandos, embeddings all-MiniLM-L6-v2, tabla `doc_chunks` en pgvector e ingesta idempotente.
- Resultado: `sql/init_pgvector.sql` (tabla con HNSW coseno, índice GIN sobre `tsvector` en español, `UNIQUE(documento, chunk_idx)`), `src/ingesta.py` (modo `--dry-run`, `--solo`, `--reiniciar` con confirmación) y `tests/test_ingesta.py`. Decisiones de diseño: se antepone el título del documento a cada chunk antes de vectorizar y de indexar léxicamente, porque los 25 contratos son casi idénticos y sin el nombre del proveedor sus chunks no se distinguirían; la idempotencia se logra borrando los chunks del documento y reinsertándolos en una misma transacción.
- Validación: PENDIENTE (el equipo debe: correr `psql -f sql/init_pgvector.sql`, `python src/ingesta.py --dry-run` y luego la ingesta real; comprobar `SELECT count(*) FROM doc_chunks` y que repetirla no cambia el conteo; confirmar que Extractous devuelve texto en los 200 documentos y que la API `extract_file_to_string` coincide con la versión instalada. Solo se probó aquí la lógica pura de chunking).
- Cambios posteriores: –

### 2026-11-21 – Fase 3: búsqueda híbrida (vectorial + léxica + RRF)
- Petición: implementar las tres consultas de la fase 3 (vectorial coseno con HNSW, léxica con tsvector y fusión con Reciprocal Rank Fusion), con `top_k` y `ef_search` parametrizables.
- Resultado: `src/recuperacion.py` (función `buscar` con modos `hibrida|vectorial|lexica`, `rrf`, `fusionar`, y un CLI para comparar modos a mano) y `tests/test_recuperacion.py`. Cambio respecto al plan: la consulta léxica usa `to_tsquery` con OR entre las palabras de la pregunta (en vez de `plainto_tsquery`, que exige todas las palabras a la vez y casi nunca devolvería resultados con preguntas en lenguaje natural); se justifica también en el README. `buscar` devuelve además `sim_max` (mayor similitud coseno) para el umbral de «sin información».
- Validación: PENDIENTE (el equipo debe probar 10 consultas con `python src/recuperacion.py --consulta ... --modo vectorial|lexica|hibrida`, anotar cuándo gana cada una —ejemplos para el informe—, comprobar que `SET hnsw.ef_search` surte efecto y que la consulta léxica con OR devuelve resultados sensatos en PostgreSQL real; solo se probaron aquí las funciones puras `construir_tsquery`, `rrf` y `fusionar`).
- Cambios posteriores: –

### 2026-11-21 – Fase 4: enrutador por reglas y RAG con Llama 3.2 1B
- Petición: implementar el enrutador (estructurada → SQL predefinido, documental → búsqueda híbrida, mixta → ambas), el prompt del sistema del plan, la llamada a Llama 3.2 1B con `temperature=0`, respuestas con citas, caso «sin información» y salida por consola; devolver también contextos y tiempos.
- Resultado: `src/enrutador.py` (reglas por palabras + detección de parámetros; una consulta se activa con ≥ 2 palabras coincidentes y puntúa más si la pregunta trae un parámetro que ella usa), `src/rag.py` (clase `Sistema`, CLI con `--top-k`, `--umbral`, `--ef-search`, `--prompt-archivo`, `--solo-recuperacion`, `--json`, `--registrar`), `tests/test_enrutador.py`, `tests/test_rag.py`, `tests/preguntas_ejemplo.py`. Decisiones: (1) para preguntas mixtas, la búsqueda documental se amplía con valores del resultado SQL (p. ej. el nombre del proveedor con más ventas) para encontrar *su* contrato; (2) si ni el SQL ni los documentos superan el umbral de similitud, se responde «No tengo información suficiente para responder.» sin llamar al LLM; (3) si el modelo no incluye ninguna cita válida, el código añade una línea «Fuentes:» (la respuesta cruda del modelo se guarda aparte en `respuesta_modelo`, y es la que se evalúa).
- Validación: PENDIENTE (el equipo debe ejecutar `python src/rag.py --pregunta ...` con Ollama y PostgreSQL reales; el umbral 0,25 es un valor inicial sin calibrar; la API de `langchain_ollama.ChatOllama` y los metadatos de `response_metadata` no se pudieron comprobar con la versión instalada. Solo se probó aquí la lógica pura: 47 pruebas, incluido el enrutamiento de las 15 preguntas de evaluación y de 4 fuera de dominio).
- Cambios posteriores: se añadió la palabra «ciudad» a `ventas_por_tienda` porque la pregunta E3 ganaba solo por orden del catálogo (empate 2–2).

### 2026-11-21 – Fase 5: dataset de 15 preguntas y evaluación con RAGAS (en fases)
- Petición: crear el dataset (5 estructuradas, 5 documentales, 5 mixtas, con respuesta de referencia), ejecutar el pipeline guardando respuestas/contextos/tiempos/RAM y evaluar con RAGAS usando un juez distinto del generador, en fases separadas y sin ocultar fallos del juez.
- Resultado: `eval/preguntas.json` (15 preguntas; cada una con `referencia`, `fuentes_esperadas` y `verificacion` —consulta SQL y valores esperados, o documento y frases literales—; todas con `verificada_por_equipo: false`), `eval/preguntas_sin_respuesta.json` (4 preguntas fuera de dominio, una de ellas —O3, porcentaje máximo de descuento— sobre un documento relevante que no contiene la cifra), `src/evaluacion.py` con subcomandos `generar` (mide tiempo y RAM de Ollama con muestreo cada 0,25 s), `probar-juez` (llamada mínima con JSON + ejemplo corto conocido; si falla, `evaluar` se cancela), `evaluar` (un solo worker, escritura incremental, `--reanudar`, NaN y errores registrados con su motivo), `resumen` y `verificar-referencias` (contrasta las referencias con el DW real y con los textos de los documentos); `tests/test_evaluacion.py` y `tests/test_dataset.py`. Las referencias estructuradas se calcularon con la réplica en SQLite de la limpieza de PDI; las documentales, de los textos extraídos de los PDF/DOCX (se comprobó que las 21 frases citadas aparecen literalmente). Se evalúa `respuesta_modelo` (sin la línea «Fuentes:» que añade el código).
- Validación: PENDIENTE (el equipo debe: ejecutar `python src/evaluacion.py verificar-referencias` contra su DW real —si los céntimos difieren, manda el DW y se corrige la referencia—, leer las referencias de los documentos y solo entonces marcarlas como verificadas; comprobar con `python src/verificar_entorno.py` que la API de RAGAS instalada coincide con la que usa el código (`ragas.metrics.collections`, `llm_factory`, `.ascore`, embeddings para `answer_relevancy`). Esta es la parte MÁS probable de requerir ajustes: se escribió sin poder consultar la versión instalada de RAGAS. Solo se probó aquí la lógica pura (promedios, fallos, tablas, archivos) y el dataset contra SQLite).
- Cambios posteriores: –

### 2026-11-21 – Fase 6-7: documentación y prueba del flujo completo
- Petición: escribir README (instalación, ejecución, cambios del stack justificados), manual de usuario, guía de defensa y las plantillas de evidencias del ETL y del análisis del LLM; dejar todo listo para probarlo.
- Resultado: `README.md`, `docs/manual_usuario.md`, `docs/guia_defensa.md`, `docs/evidencias_etl.md` (plantilla), `docs/analisis_llm.md` (**plantilla sin redactar a propósito**: el análisis de una página y el ejemplo de alucinación deben salir de resultados reales), `docs/bitacora_llm_asignado.md`, y `tests/test_rag_flujo.py` (flujo completo de `Sistema.responder` con BD y LLM simulados: umbral, mixtas, enriquecimiento de la búsqueda con el resultado SQL, citas, `--solo-recuperacion`). No se generó ninguna métrica, tiempo, resultado de RAGAS ni ejemplo de alucinación: no se ejecutó el LLM.
- Validación: PENDIENTE (el equipo sigue el README en una máquina limpia —prueba de reproducibilidad por alguien que no lo montó— y corrige lo que falle; comprueba los comandos de PDI/`kitchen.sh` y las rutas con su instalación real).
- Cambios posteriores: –

### 2026-11-21 – Revisión de código de las partes que no se pudieron ejecutar
- Petición: antes de entregar, releer el código que toca PostgreSQL/pgvector (no ejecutable en la sesión) buscando errores.
- Resultado: se corrigió un fallo de diseño real en `config.conectar`: con la conexión por defecto de psycopg (sin autocommit), `register_vector` deja una transacción implícita abierta y la ingesta podía cerrar la conexión sin `commit`, perdiendo los chunks. Ahora las conexiones usan `autocommit=True` y lo atómico va en `with conn.transaction():` (borrar+insertar por documento; `SET LOCAL hnsw.ef_search`). Además `register_vector` se llama una vez por conexión (`Sistema.__init__`, `recuperacion.main`, `ingesta.main`) y no en cada búsqueda.
- Validación: PENDIENTE (comprobar en la base real que tras `python src/ingesta.py` el conteo de `doc_chunks` persiste al abrir otra sesión de `psql` y que repetir la ingesta no cambia el número de filas).
- Cambios posteriores: –

### 2026-11-22 – Compatibilidad de ragas 0.4.3 con langchain-community 0.4.2
- Petición: `verificar_entorno.py` reportó que `ragas.llms.llm_factory` y las tres métricas no se pueden importar (`ModuleNotFoundError: langchain_community.chat_models.vertexai`). Versiones instaladas: ragas 0.4.3, langchain-community 0.4.2, langchain-core 1.8.0, langchain 1.5.0, langchain-ollama 1.1.0, openai 1.109.1.
- Resultado: diagnóstico: ragas importa a nivel de módulo `ChatVertexAI` desde un módulo que langchain-community 0.4 eliminó; no se usa Vertex AI (el juez es Ollama). Bajar langchain-community a 0.3.x se descartó porque exige langchain-core < 1.0 y rompería langchain 1.x y langchain-ollama 1.x. Se añadió `src/compat_ragas.py`: reintenta el import y, solo si falta un módulo `langchain_community.*`, registra un módulo vacío con clases de relleno; cualquier otro error se propaga. `src/evaluacion.py` y `src/verificar_entorno.py` lo usan antes de importar ragas y avisan si se aplicó. `tests/test_compat_ragas.py` (4 pruebas con módulos simulados).
- Validación: PENDIENTE (en la laptop: `python src/verificar_entorno.py` debe dejar de dar `[FALTA]` en ragas y mostrar las firmas reales de `llm_factory` y `ascore`; si aparece un error distinto, el parche no basta y hay que revisar la versión de ragas. Solo se probó con módulos simulados, no con ragas real).
- Cambios posteriores: –

### 2026-11-22 – Pruebas guiadas de recuperación y RAG (en lote)
- Petición: automatizar la parte «a mano» de las fases 3 y 4 del plan (comparar vectorial/léxica/híbrida con 10 consultas, calibrar el umbral de «sin información», probar el RAG con las preguntas fuera de dominio y registrar las interacciones) en lugar de hacerla consulta por consulta.
- Resultado: `src/pruebas_manuales.py` con tres subcomandos (`recuperacion`, `umbral`, `rag`), `eval/consultas_recuperacion.json` (10 consultas propuestas con el documento esperado por prefijo de nombre), marca `lo_resuelve_el_umbral` en `eval/preguntas_sin_respuesta.json` (O3 queda excluida de la calibración porque su documento es relevante), `tests/test_pruebas_manuales.py`, y sección nueva del README. El script solo ejecuta y tabula: no decide el umbral (propone un candidato solo si positivas y negativas se separan), no interpreta por qué gana cada modo y deja «Cómo se validó» en PENDIENTE en el borrador de bitácora.
- Validación: PENDIENTE (ejecutarlo contra la base real; revisar que las 10 consultas propuestas sean representativas y que el documento esperado de cada una sea correcto; el equipo elige el umbral y redacta las conclusiones. Solo se probaron aquí las funciones puras: rangos, ganador, análisis del umbral y formato de filas).
- Cambios posteriores: –
