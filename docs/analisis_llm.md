# Análisis comparativo del LLM asignado: Llama 3.2 1B (1 página)

Pipeline con `temperature=0`, `top_k=5`, umbral 0,50 y 15 preguntas (5 estructuradas, 5 documentales, 5 mixtas) más 4 sin respuesta. Juez de RAGAS: `qwen2.5:7b` (Ollama, Google Colab). Datos crudos en `eval/resultados/`.

| Métrica | Valor |
|---|---|
| Tiempo medio de respuesta | 384 s (recuperación 1,6 s; generación 383 s). Estructuradas 210 s · documentales 428 s · mixtas 516 s |
| Velocidad de generación | 0,95 tokens/s de media (0,68–1,49); 79 tokens por respuesta de media |
| RAM de Ollama (suma de RSS) en reposo / pico | 36 MB / 19–37 MB por pregunta (**no representativa**, ver punto 1); RAM disponible en reposo: 736 MB |
| Faithfulness (global · E · D · M) | 0,570 · 0,500 · 0,600 · 0,610 |
| Answer relevancy (global · E · D · M) | 0,212 · 0,095 · 0,455 · 0,086 |
| Context precision (global · E · D · M) | 0,867 · 1,000 · 0,700 · 0,900 |
| Métricas de RAGAS que fallaron | 0 de 45 (sin NaN ni errores) |
| Caso sin respuesta | 4/4 con el mensaje exacto: 1 la resolvió el umbral (O1), 3 el modelo (O2, O3, O4) |

1. **Velocidad.** Casi todo el tiempo es generación. ~1 token/s es muy lento para un 1B y coincide con una laptop con solo 736 MB de RAM disponible: la causa más probable es la presión de memoria (no se midió el swap). Las estructuradas, con contexto corto, son las más rápidas. La RAM medida (19–37 MB) no refleja el modelo cargado: contrastar con `ollama ps`/`htop`.

2. **Calidad.** De las 15 preguntas contestables: 4 correctas (D1, D2, D4, M2), 2 parciales (E4, M3), 4 incorrectas (E2, E3, D5, M4) y 5 negativas indebidas (E1, E5, D3, M1, M5). Acierta más en las documentales (3 de 5) que en las estructuradas (ninguna del todo), aunque el contexto SQL traía la respuesta: en E2 y E3 eligió la fila equivocada y en E1 y E5 se negó. Además escribe mal las cifras («$937,71.83» por 93771.83).

3. **Alucinación (ejemplo real, D5).** Pregunta: «¿Qué garantía ofrece la ficha técnica de Audífonos Bluetooth Model-4?». El modelo respondió «una garantía de 1 año de uso y 1 año de garantía de defectos»; la ficha dice «Reposición inmediata ante cualquier falla de fábrica o sello defectuoso en un plazo de 30 días». Se detectó comparando con la referencia y con el PDF. La búsqueda solo trajo el fragmento 1 de la ficha (la línea de garantía está en el fragmento 2), así que debió negarse; RAGAS lo refleja con faithfulness 0 y context precision 0 (la única). Otro caso: en M4 inventa que la política exige «al menos 14,88 %».

4. **Sin respuesta.** Contestó el mensaje exacto en las 4, incluida O3 (política relevante que no fija ningún porcentaje: no inventó una cifra). Pero el umbral solo cortó O1 (6,5 s, sin LLM); O2, O3 y O4 lo superaron (0,649–0,685) y las resolvió el modelo (375–430 s cada una). No hay umbral que separe contestables (≥ 0,543) de fuera de dominio (hasta 0,666). Además el modelo usa el mismo mensaje cuando sí hay respuesta (5 de 15).

5. **Citas.** Solo 3 de 15 respuestas citaron por sí mismas (E2, E3, E4; E3 y E4 llegaron al tope de 300 tokens repitiendo el contexto). En 7 el código añadió la línea «Fuentes:»; las 5 negativas no llevan cita.

6. **Limitaciones del 1B.** Sigue mal «responde solo con el contexto» y «máximo 4 oraciones», copia contexto y pregunta, se contradice (M3 lista cinco proveedores y termina negándose) y lee mal tablas y cifras. Su español es comprensible: el problema es la lectura del contexto y la obediencia al prompt.

7. **Limitaciones de la evaluación.** 15 preguntas son una muestra pequeña y las referencias las redactó el asistente a partir de los datos y el equipo las verificó (`verificar-referencias` contra el DW real y lectura de los documentos). El juez 7b no dio NaN, pero es incoherente con las negativas: el mismo «No tengo información…» recibió faithfulness 0 en E1, E5, D3 y M5 y 1 en M1, y answer relevancy 0 en todas. Tiempos y RAM salen de una laptop sin memoria libre: no son comparables con otros equipos sin esa salvedad.
