# Manual de usuario – Asistente de consultas de SuperMart

Pensado para quien **no programó** el sistema. Con él puedes preguntar en lenguaje natural por las ventas, clientes y productos de SuperMart y por lo que dicen los contratos, fichas técnicas, políticas y manuales.

## 1. Cómo hacer una pregunta

Abre una terminal en la carpeta del proyecto, activa el entorno (`source .venv/bin/activate`) y ejecuta:

```bash
python src/rag.py --pregunta "¿Cuáles son las ventas netas totales por región?"
```

o, para hacer varias preguntas seguidas:

```bash
python src/rag.py
```

(escribe la pregunta y pulsa Enter; deja la línea vacía para salir). Antes, comprueba que Ollama y PostgreSQL están en marcha.

## 2. Qué tipos de preguntas entiende

| Tipo | De dónde sale la respuesta | Ejemplos |
|---|---|---|
| **Datos** (ventas, clientes, productos, descuentos) | Consultas ya preparadas sobre la base de datos | «¿Qué tienda generó más ventas netas?» · «¿Cuántos productos hay en cada categoría?» |
| **Documentos** (contratos, fichas, políticas, manuales) | Búsqueda en los 200 documentos | «¿Qué sanciones prevé la Política de Devolución de Dinero?» · «¿Qué garantía ofrece la ficha técnica de Audífonos Bluetooth Model-4?» |
| **Mixtas** | Las dos cosas a la vez | «¿Cuántos productos suministra Molinos del Sur y qué plazo de reposición indica su contrato?» |

Consejos: nombra el proveedor, la categoría, la región o el documento tal como aparecen (p. ej. «Molinos del Sur», «Limpieza», «Oriente»); haz una pregunta concreta por vez; el sistema **no** hace cálculos nuevos que no estén entre sus consultas preparadas.

## 3. Cómo leer la respuesta

```
Tipo: mixta | consulta SQL: productos_por_proveedor

<respuesta en español, máximo 4 oraciones>

Fuentes: [consulta:productos_por_proveedor, fragmento 1], [Contrato_Proveedor_8_Molinos_del_Sur.pdf, fragmento 2]
Tiempo: recuperación 0.40 s | generación 3.10 s | total 3.50 s
```

- **Tipo:** cómo interpretó tu pregunta (datos, documentos o ambas).
- **Fuentes / citas:** `[documento, fragmento N]` indica de qué archivo y de qué trozo salió la información. Para datos, `consulta:nombre` es la consulta SQL usada. **Siempre conviene abrir la fuente y comprobar** las cifras importantes: el modelo es pequeño (1B) y puede equivocarse al redactar.
- Si ves una línea **«Fuentes:» al final** separada de la respuesta, la añadió el programa porque el modelo no citó por su cuenta.

## 4. Qué significa «No tengo información suficiente para responder.»

El sistema no encontró en los datos ni en los documentos nada lo bastante relacionado con tu pregunta, o el contexto no contiene la respuesta. **No es un error:** es preferible a una respuesta inventada. Qué puedes hacer: reformular con otras palabras, nombrar el documento o proveedor concretos, o comprobar que lo que preguntas realmente está en los documentos (p. ej. los documentos de políticas no fijan porcentajes de descuento).

## 5. Limitaciones

- El modelo es pequeño (Llama 3.2 1B): puede mezclar datos, ignorar parte del contexto o responder con seguridad algo incorrecto. **Verifica con las fuentes.**
- Las respuestas sobre datos reflejan lo cargado en las bases (8 tiendas, 474 líneas de venta válidas); las ventas con cantidad negativa o cero (devoluciones) se rechazaron en el ETL.
- Es lento en equipos modestos: una respuesta puede tardar varios segundos.
- Solo responde en español y sobre SuperMart.

## 6. Problemas frecuentes

| Síntoma | Qué revisar |
|---|---|
| Error de conexión a la base | ¿Está PostgreSQL activo? ¿Están bien las credenciales de `.env`? |
| Error al llamar al modelo | ¿Está Ollama activo (`ollama list`) y descargado `llama3.2:1b`? |
| Muy lento o se cuelga el equipo | Cierra el navegador y otras aplicaciones; comprueba la RAM con `free -h`. |
| «No tengo información suficiente» en todo | ¿Se hizo la ingesta de documentos (`python src/ingesta.py`)? |
| Algo no funciona y no sabes por qué | `python src/verificar_entorno.py` |
