# Análisis comparativo del LLM asignado: Llama 3.2 1B (1 página)

> **PLANTILLA SIN REDACTAR A PROPÓSITO.** Este análisis debe escribirse a partir de resultados reales
> (`eval/resultados/*.json` y `resumen_*.md`), no de suposiciones. Cada afirmación debe poder rastrearse a un
> dato o a un ejemplo concreto del equipo. Borra estas notas al redactar y no superes una página.

## Datos de partida (completar con `python src/evaluacion.py resumen ...`)

| Métrica | Valor |
|---|---|
| Tiempo promedio de respuesta (s) | |
| RAM de Ollama en reposo / en ejecución (MB) | |
| Faithfulness promedio (global y por tipo) | |
| Answer relevancy / context precision | |
| Métricas de RAGAS que fallaron (NaN) y por qué | |
| Caso sin respuesta: aciertos / total (`preguntas_sin_respuesta.json`) | |
| Juez usado y su configuración | |

## Puntos que debe cubrir el texto
1. **Velocidad:** tiempos de recuperación vs. generación; tokens/s (`ollama.tokens_por_s` en los resultados); efecto de la RAM limitada.
2. **Calidad de las respuestas:** en qué tipo de pregunta (estructurada, documental, mixta) acierta más y menos; ejemplos concretos.
3. **Tendencia a alucinar:** faithfulness y casos revisados a mano. **Documentar un ejemplo real:** pregunta, respuesta del modelo, lo que decía realmente el dato o documento (cómo se detectó).
4. **Caso sin respuesta:** ¿responde exactamente «No tengo información suficiente para responder.»? ¿Qué pasó con O3 (documento relevante pero sin la cifra)? ¿Cuántos casos los resolvió el umbral y cuántos el modelo?
5. **Citas:** cuántas respuestas citaron por sí mismas y en cuántas añadió la línea «Fuentes:» el código.
6. **Limitaciones por ser un modelo de 1B** observadas (seguir instrucciones, usar el contexto, español).
7. **Limitaciones de la evaluación:** fiabilidad del juez (¿NaN?, ¿juez más grande?), 15 preguntas = muestra pequeña, referencias redactadas por el equipo.
