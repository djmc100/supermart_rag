# Guía de defensa activa (corte del viernes 27 de noviembre, presencial)

Lista de preparación. Todos los integrantes deben poder explicar y modificar cualquier parte: puede tocarle a cualquiera.

## Antes del día
- [ ] Un solo comando de demostración: `python src/rag.py --pregunta "..."`.
- [ ] Respuestas guardadas por si Ollama va lento: `eval/resultados/respuestas_llama3.2-1b.json` y `python src/rag.py --registrar`.
- [ ] Ensayar una vez completa con cronómetro (demo + una modificación + explicación).
- [ ] Diapositiva comparativa: tiempo medio de respuesta, RAM en reposo y en ejecución, faithfulness y **un ejemplo real** de alucinación (sale de `eval/resultados/`, no se inventa).
- [ ] Todo corriendo con la RAM limpia: cerrar navegador y otras aplicaciones.

## Tres modificaciones para ensayar
Lo que sigue son **hipótesis de qué esperar y por qué**; en el ensayo hay que comprobarlas y anotar lo que realmente ocurre.

| Modificación | Cómo | Qué esperar (hipótesis) | Por qué |
|---|---|---|---|
| Chunk 500 → 200 | `python src/ingesta.py --chunk-size 200 --overlap 40` y repetir 2–3 preguntas | Más chunks y más cortos; cláusulas partidas entre chunks; cambia qué fragmentos salen en el top-k. | Un chunk más corto es más específico pero pierde contexto; el solape reduce el corte de frases. |
| Cambiar el prompt del sistema | `--prompt-archivo` con otro texto (p. ej. quitar la exigencia de citar o de responder «No tengo información…») | Cambia el formato, las citas y la tendencia a inventar fuera del contexto. | El modelo de 1B sigue instrucciones de forma débil: el prompt pesa mucho. |
| `top_k` 5 → 2 (o 10) | `--top-k 2` | Con menos fragmentos, respuesta más rápida pero puede faltar el dato; con más, más ruido y más RAM/tiempo. | El contexto va completo al LLM: más tokens = más lento. |

## Conceptos que debe saber explicar cada integrante
- **HNSW:** índice de vecinos más cercanos *aproximado* en forma de grafo por capas; `m` (conexiones por nodo) y `ef_construction` se fijan al crear el índice; `ef_search` (consulta) sube la precisión a costa de velocidad. Aquí con distancia coseno (`vector_cosine_ops`).
- **Índice invertido:** mapa término → lista de documentos/chunks donde aparece; en PostgreSQL, índice GIN sobre `tsvector`. La búsqueda léxica puntúa con `ts_rank_cd`.
- **RRF (Reciprocal Rank Fusion):** puntaje = Σ 1/(k + rango) sobre cada lista; une el ranking vectorial y el léxico sin normalizar sus puntuaciones (k = 60 aquí).
- **Faithfulness:** proporción de afirmaciones de la respuesta que se pueden inferir del contexto recuperado (mide alucinación).
- **Answer relevancy:** cuánto responde la respuesta a la pregunta (RAGAS genera preguntas a partir de la respuesta y compara su similitud con la original).
- **Context precision:** si los fragmentos recuperados relevantes están bien posicionados en el ranking.
- **Por qué enrutador por reglas y SQL predefinido:** el 1B clasifica y genera SQL con poca fiabilidad.
- **Umbral de similitud:** decide «sin información» antes de llamar al modelo; es un parámetro por calibrar.
