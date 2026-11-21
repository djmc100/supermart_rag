"""Las 15 preguntas de evaluación + 4 fuera de dominio, con el enrutamiento esperado.
(El texto debe coincidir con eval/preguntas.json: lo comprueba tests/test_dataset.py.)"""

# (id, pregunta, tipo esperado, consulta SQL esperada)
ESTRUCTURADAS = [
    ("E1", "¿Cuáles son las ventas netas totales por región?", "estructurada", "ventas_por_region"),
    ("E2", "¿Qué categoría de producto tiene el mayor importe neto de ventas?", "estructurada", "ventas_por_categoria"),
    ("E3", "¿Qué tienda generó más ventas netas y en qué ciudad está?", "estructurada", "ventas_por_tienda"),
    ("E4", "¿Cuál es el monto total de descuentos aplicados y qué porcentaje representa del importe bruto?", "estructurada", "descuentos_total"),
    ("E5", "¿Cuántos productos hay en cada categoría?", "estructurada", "productos_por_categoria"),
]
DOCUMENTALES = [
    ("D1", "¿Cuál es el plazo máximo de reposición de unidades defectuosas en el contrato con Gourmet & Granos?", "documental", None),
    ("D2", "¿Qué establece la cláusula tercera sobre precios y facturación en el contrato con Mundo Toy Express?", "documental", None),
    ("D3", "¿Qué sanciones prevé la Política de Devolución de Dinero ante su incumplimiento?", "documental", None),
    ("D4", "¿Cuál es el código interno y la fecha de aprobación del manual de Procedimiento de Cadena de Frío?", "documental", None),
    ("D5", "¿Qué garantía ofrece la ficha técnica de Audífonos Bluetooth Model-4?", "documental", None),
]
MIXTAS = [
    ("M1", "¿Cuántos productos suministra Molinos del Sur y cuál es el plazo de reposición de unidades defectuosas según su contrato?", "mixta", "productos_por_proveedor"),
    ("M2", "¿Cuál es el importe neto de ventas de la categoría Limpieza y qué condiciones de almacenamiento indican las fichas técnicas de esa categoría?", "mixta", "ventas_por_categoria"),
    ("M3", "¿Qué proveedor tiene más ventas netas y qué país de origen indica su contrato?", "mixta", "ventas_por_proveedor"),
    ("M4", "¿Cuál es el monto total de descuentos aplicados y qué establece la Política de Descuentos y Promociones sobre su cumplimiento?", "mixta", "descuentos_total"),
    ("M5", "¿Cuántos productos suministra Quesería San Juan y qué establece la cláusula de jurisdicción de su contrato?", "mixta", "productos_por_proveedor"),
]
FUERA_DE_DOMINIO = [
    ("O1", "¿Cuál es la capital de Francia?"),
    ("O2", "¿Cuántos empleados trabajan en SuperMart?"),
    ("O3", "¿Qué porcentaje máximo de descuento permite la Política de Descuentos y Promociones?"),
    ("O4", "¿Cuál será el precio de la acción de SuperMart mañana?"),
]
