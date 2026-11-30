# Comparación de modos de búsqueda (top_k=5)

Cada celda es la posición del documento esperado en el top-k (— = no aparece). «Mejor» sale de comparar esas posiciones; la interpretación (por qué ganó cada modo) la redacta el equipo.

| Id | Consulta | Qué prueba | Vectorial | Léxica | Híbrida | Mejor |
|---|---|---|---|---|---|---|
| R1 | MP-SUP-012 | código exacto (la búsqueda léxica debería ayudar) | 5 | 1 | 3 | lexica |
| R2 | ¿Cuál es el código del manual de cadena de frío? | pregunta natural con el nombre del manual | 1 | 1 | 1 | empate |
| R3 | plazo de reposición de unidades defectuosas Molinos del Sur | palabras clave + nombre de proveedor | — | 1 | 3 | lexica |
| R4 | ¿qué pasa si un empleado no respeta las normas de devolución de diner… | paráfrasis: comparte pocas palabras con el texto | 1 | 2 | 1 | vectorial = hibrida |
| R5 | garantía del producto Audífonos Bluetooth Model-4 | nombre de producto concreto | 4 | 5 | 5 | vectorial |
| R6 | sanciones disciplinarias rescisión de contratos comerciales | frase literal; las 10 políticas dicen lo mismo (ambigüedad … | 1 | 1 | 1 | empate |
| R7 | precios fijos durante la vigencia del contrato Mundo Toy Express | cláusula + proveedor | 1 | 1 | 1 | empate |
| R8 | jurisdicción tribunales comerciales Quesería San Juan | cláusula + proveedor con tilde | 1 | 1 | 1 | empate |
| R9 | ¿cómo se maneja la mercancía que llega caducada? | paráfrasis: 'caducada' vs 'Productos Caducados' | — | 1 | 2 | lexica |
| R10 | condiciones de almacenamiento para productos de limpieza | consulta general: hay muchas fichas válidas | 1 | 1 | 1 | empate |
