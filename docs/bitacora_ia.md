# Bitácora de uso de IA – Tarea Extraclase RAG SuperMart (Equipo 1)

Esta bitácora tiene dos partes:

1. **Asistente de programación (Claude, de Anthropic):** cada tarea que le encargamos, qué produjo y
   cómo se validó. La entrada se escribe cuando el asistente termina la tarea; el campo
   **Validación** lo completa el equipo después de comprobarlo (mientras no lo haga, dice PENDIENTE).
2. **LLM asignado (Llama 3.2 1B vía Ollama):** prompts que se le enviaron y cómo se validaron sus
   respuestas (sección al final; se alimenta con `python src/rag.py --registrar ...`).

> Aviso de transparencia: el esqueleto del código se generó en una sesión de chat con Claude **sin
> acceso a PostgreSQL, Ollama ni a los paquetes del pipeline** (sin red). Por eso las pruebas que se
> pudieron ejecutar allí fueron solo las de lógica pura y las consultas SQL sobre SQLite (ver
> `tests/`). Todo lo que toca PostgreSQL, pgvector, Extractous, Ollama o RAGAS está **sin ejecutar**
> hasta que el equipo lo corra y complete la validación de cada entrada.

## Parte 1 – Asistente de programación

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
