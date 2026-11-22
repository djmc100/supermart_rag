# Bitácora del LLM asignado (Llama 3.2 1B vía Ollama)

Aquí se registran los prompts que se enviaron a Llama 3.2 1B y **cómo se validó cada respuesta**.
Es obligatorio entregarla: se completa con interacciones reales.

## Prompt del sistema vigente

Definido en `src/config.py` (`PROMPT_SISTEMA`). Versión inicial (la del plan de trabajo):

```
Eres un asistente de SuperMart. Responde SOLO con la información del CONTEXTO.
Si el contexto no contiene la respuesta, responde exactamente: 'No tengo información suficiente para responder.'
Cita las fuentes al final con el formato [documento, fragmento N].
Responde en español, en máximo 4 oraciones.
```

Parámetros: `temperature=0`, `num_ctx=4096`, `num_predict=300`. Cada cambio del prompt debe anotarse abajo con la fecha y el motivo.

## Cómo registrar interacciones

```bash
python src/rag.py --pregunta "..." --registrar      # añade la interacción completa a eval/resultados/consultas_manuales.jsonl
```

Copia a la tabla las más importantes (pruebas manuales, casos de alucinación, preguntas fuera de dominio, modificaciones de la defensa).

## Interacciones

| Fecha | Prompt / pregunta | Respuesta (resumida) | Cómo se validó (consulta SQL, lectura del documento, otra fuente) | Qué se cambió después |
|---|---|---|---|---|
| | | | | |

## Cambios del prompt

| Fecha | Cambio | Motivo | Efecto observado |
|---|---|---|---|
| | | | |
