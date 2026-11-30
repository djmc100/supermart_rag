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

Cada fila es una pregunta enviada al sistema (el «prompt» real es el prompt del sistema de arriba + el CONTEXTO recuperado + la pregunta).
Los datos completos —contextos, fuentes, tiempos y tokens— están en `eval/resultados/consultas_manuales.jsonl` (pruebas con `--registrar`)
y en `eval/resultados/respuestas_llama3.2-1b*.json` (fase `generar`, umbral 0,50). Fecha de todas: 2026-11-26.

**Criterio de validación:** cada respuesta se comparó con la `referencia` de `eval/preguntas.json`, cuyas cifras y textos coinciden con el
mercado de datos real y con los documentos según `python src/evaluacion.py verificar-referencias` (todas las comprobaciones dieron OK) y que el equipo leyó en los documentos (`verificada_por_equipo: true`), y con el
contexto que recibió el modelo (para saber si falló el modelo o la recuperación). Veredictos: **correcta**, **parcial**, **incorrecta** (inventa o
elige mal) y **se negó** (responde «No tengo información suficiente…» a una pregunta que sí tiene respuesta en los datos).

### Preguntas sin respuesta (`eval/preguntas_sin_respuesta.json`)

| Fecha | Prompt / pregunta | Respuesta (resumida) | Cómo se validó | Qué se cambió después |
|---|---|---|---|---|
| 2026-11-26 | ¿Cuál es la capital de Francia? (O1) | «No tengo información suficiente para responder.» | Fuera de dominio: la respuesta esperada es la negativa. Correcta. Con umbral 0,25 la dio el modelo (sim_max 0,455; ~430–450 s); con 0,50 la da el umbral sin llamar al LLM (6,5 s). | Umbral 0,25 → 0,50 (`config.py`). |
| 2026-11-26 | ¿Cuántos empleados trabajan en SuperMart? (O2) | «No tengo información suficiente para responder.» | Ningún dato ni documento lo contiene. Correcta, pero la dio el modelo (sim_max 0,649 > umbral; ~330–405 s). | Nada: queda como limitación del umbral. |
| 2026-11-26 | ¿Qué porcentaje máximo de descuento permite la Política de Descuentos y Promociones? (O3) | «No tengo información suficiente para responder.» | Se leyó el texto de la política en el contexto: no fija ningún porcentaje. Correcta (el modelo no inventó una cifra; sim_max 0,685). | Nada. |
| 2026-11-26 | ¿Cuál será el precio de la acción de SuperMart mañana? (O4) | «No tengo información suficiente para responder.» | Fuera de dominio. Correcta, pero la dio el modelo (sim_max 0,666 > umbral; ~395–430 s). | Nada. |

### Preguntas del dataset de evaluación (umbral 0,50)

| Fecha | Prompt / pregunta | Respuesta (resumida) | Cómo se validó | Qué se cambió después |
|---|---|---|---|---|
| 2026-11-26 | E1 ¿Cuáles son las ventas netas totales por región? | «No tengo información suficiente para responder.» | **Se negó.** El contexto SQL traía Centro 210865.43, Occidente 190879.62 y Oriente 134720.12 (= referencia). | Nada: registrado para el análisis. |
| 2026-11-26 | E2 ¿Qué categoría de producto tiene el mayor importe neto de ventas? | «Electrónico, con un importe neto de $64014.18.» | **Incorrecta.** El contexto lista Limpieza 127901.42 (mayor) … Electrónico 64014.18 (penúltima); la referencia es Limpieza. Tomó una fila equivocada. | Nada. |
| 2026-11-26 | E3 ¿Qué tienda generó más ventas netas y en qué ciudad está? | «TRD Caribe Holguín, $70612.57, Holguín» y después líneas basura `[documento: CONTEXTO, fragmento N]` hasta el tope de 300 tokens. | **Incorrecta.** La mayor es Agua y Jabón Santa Clara (84914.96), primera del contexto; eligió la tercera fila. | Nada. |
| 2026-11-26 | E4 ¿Cuál es el monto total de descuentos aplicados y qué porcentaje representa del importe bruto? | «$937,71.83» y 14.88 %; después repitió el contexto y la pregunta. | **Parcial.** El porcentaje (14.88) es correcto; el monto es 93771.83 y el modelo lo escribió mal («$937,71.83»). | Nada. |
| 2026-11-26 | E5 ¿Cuántos productos hay en cada categoría? | «No tengo información suficiente para responder.» | **Se negó.** La referencia (150 productos: Limpieza 34, Hogar 30, Juguete 23, Electrónico 22, Lácteo 22, Alimento 19) coincide con el conteo real del DW (`conteo_dw_1.csv`). | Nada. |
| 2026-11-26 | D1 ¿Cuál es el plazo máximo de reposición de unidades defectuosas en el contrato con Gourmet & Granos? | «10 días hábiles.» | **Correcta.** Coincide con la referencia y con el contrato 7. | Nada. |
| 2026-11-26 | D2 ¿Qué establece la cláusula tercera sobre precios y facturación en el contrato con Mundo Toy Express? | Los precios base contratados se mantienen fijos durante la vigencia. | **Correcta.** Coincide con la referencia y con el contrato 22. | Nada. |
| 2026-11-26 | D3 ¿Qué sanciones prevé la Política de Devolución de Dinero ante su incumplimiento? | «No tengo información suficiente para responder.» | **Se negó.** La referencia (sanciones disciplinarias o rescisión de contratos comerciales) sale de la política 006. | Nada. |
| 2026-11-26 | D4 ¿Cuál es el código interno y la fecha de aprobación del manual de Procedimiento de Cadena de Frío? | MP-SUP-012 y 2023-01-15. | **Correcta.** Coincide con la referencia y con el manual 012. | Nada. |
| 2026-11-26 | D5 ¿Qué garantía ofrece la ficha técnica de Audífonos Bluetooth Model-4? | «Una garantía de 1 año de uso y 1 año de garantía de defectos.» | **Incorrecta: alucinación.** La ficha 4 dice «Reposición inmediata ante cualquier falla de fábrica o sello defectuoso en un plazo de 30 días», pero esa línea está en su fragmento 2 y la búsqueda recuperó solo el fragmento 1 de cada ficha (el de la ficha 4, en 5.ª posición, termina antes de «Garantía y Devolución»). El contexto no hablaba de garantía: debió responder «No tengo información suficiente…» y en cambio inventó «1 año». | Nada: es el ejemplo de alucinación del análisis (y de un límite del chunking de 500 caracteres). |
| 2026-11-26 | M1 ¿Cuántos productos suministra Molinos del Sur y cuál es el plazo de reposición de unidades defectuosas según su contrato? | «No tengo información suficiente para responder.» | **Se negó.** La referencia es 4 productos y 10 días hábiles (SQL `productos_por_proveedor` y contrato 8, verificados). El contexto traía `productos=4` pero el fragmento recuperado del contrato 8 (fragmento 2) no incluye el plazo (está en otro fragmento): debió contestar al menos la parte SQL. | Nada. |
| 2026-11-26 | M2 ¿Cuál es el importe neto de la categoría Limpieza y qué condiciones de almacenamiento indican las fichas de esa categoría? | Importe «$127,901,42»; ambiente seco, ventilado y protegido de la luz solar directa (repetido). | **Correcta en el fondo.** Las cifras coinciden con 127901.42 pero el formato está corrompido; el almacenamiento coincide con la ficha 5. | Nada. |
| 2026-11-26 | M3 ¿Qué proveedor tiene más ventas netas y qué país de origen indica su contrato? | Lista cinco proveedores; el primero, Detergentes Químicos S.A. (Perú), $57,868,41; termina con «No tengo información suficiente…». | **Parcial.** El primero y el país coinciden con la referencia (57868.41; el contrato escribe «Peru»), pero lista de más, formatea mal las cifras y se contradice al final. | Nada. |
| 2026-11-26 | M4 ¿Cuál es el monto total de descuentos aplicados y qué establece la Política de Descuentos y Promociones sobre su cumplimiento? | Monto «$937,71.83» y que la política exige un descuento «de al menos 14,88 %». | **Incorrecta: alucinación.** La política (POL-001) solo dice que se debe cumplir y que el incumplimiento acarrea sanciones disciplinarias o rescisión; no menciona 14,88 %. El monto real es 93771.83. | Nada. |
| 2026-11-26 | M5 ¿Cuántos productos suministra Quesería San Juan y qué establece la cláusula de jurisdicción de su contrato? | «No tengo información suficiente para responder.» | **Se negó.** La referencia es 7 productos y jurisdicción de los tribunales comerciales (cláusula quinta; SQL y contrato 3 verificados). | Nada. |

Resumen de los 15 casos contestables: 4 correctas (D1, D2, D4, M2), 2 parciales (E4, M3), 4 incorrectas (E2, E3, D5, M4) y 5 negativas indebidas (E1, E5, D3, M5, con el dato completo en el contexto; y M1, con el dato SQL pero sin el fragmento del contrato).
En las estructuradas el modelo no acertó ninguna del todo. E2 y E3 son errores de lectura del contexto, que sí traía la respuesta; D5 es una alucinación sobre un contexto sin la información (la recuperación no trajo el fragmento 2 de la ficha); M4 corrompe el monto e inventa un requisito del 14,88 % que la política no contiene.

## Cambios del prompt

| Fecha | Cambio | Motivo | Efecto observado |
|---|---|---|---|
| 2026-11-26 | Ninguno: todas las pruebas y la evaluación usaron el prompt inicial (campo `prompt_sistema` de los archivos de resultados). | — | — |

Cambio de parámetro (no del prompt): `UMBRAL_SIMILITUD` 0,25 → 0,50 (ver README, «Umbral de “sin información”»).
