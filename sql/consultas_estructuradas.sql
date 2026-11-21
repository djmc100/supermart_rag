-- =====================================================================
-- Consultas estructuradas predefinidas (mercado de datos supermart_dw y Data Vault).
--
-- El LLM de 1B NO genera SQL: el enrutador (src/enrutador.py) elige una de estas consultas
-- por reglas y pasa su resultado como contexto al RAG.
--
-- Formato de cada bloque (lo lee src/consultas.py):
--   -- name:        identificador único (se usa en las citas: [consulta:nombre, fragmento 1])
--   -- db:          dw | dv
--   -- palabras:    palabras/frases (sin tildes) que activan la consulta; hacen falta >= 2
--   -- parametros:  parámetros OPCIONALES (si no vienen, la consulta no filtra por ellos)
--   -- requiere:    parámetros OBLIGATORIOS (si no se detectan en la pregunta, la consulta no corre)
--   -- enriquece:   columnas del resultado que se añaden a la búsqueda documental (preguntas mixtas)
--   -- descripcion: qué responde
-- Los parámetros se escriben %(nombre)s. El ::text permite que PostgreSQL deduzca el tipo
-- cuando el valor es NULL.
-- =====================================================================

-- name: ventas_por_region
-- db: dw
-- palabras: ventas, vendio, importe, ingresos, region, regiones, por region
-- parametros: region
-- descripcion: Importe neto de ventas por región (se puede filtrar a una región).
SELECT t.region,
       COUNT(*)            AS lineas_venta,
       SUM(f.cantidad)     AS unidades,
       SUM(f.importe_neto) AS importe_neto
FROM fact_ventas f
JOIN dim_tienda t ON t.tienda_key = f.tienda_key
WHERE (%(region)s::text IS NULL OR t.region = %(region)s)
GROUP BY t.region
ORDER BY importe_neto DESC;

-- name: ventas_por_categoria
-- db: dw
-- palabras: ventas, vendio, importe, ingresos, categoria, categorias, por categoria
-- parametros: categoria, region
-- descripcion: Importe neto de ventas por categoría de producto (filtrable por categoría y región).
SELECT p.categoria,
       COUNT(*)            AS lineas_venta,
       SUM(f.cantidad)     AS unidades,
       SUM(f.importe_neto) AS importe_neto
FROM fact_ventas f
JOIN dim_producto p ON p.producto_key = f.producto_key
JOIN dim_tienda   t ON t.tienda_key   = f.tienda_key
WHERE (%(categoria)s::text IS NULL OR p.categoria = %(categoria)s)
  AND (%(region)s::text    IS NULL OR t.region    = %(region)s)
GROUP BY p.categoria
ORDER BY importe_neto DESC;

-- name: ventas_por_tienda
-- db: dw
-- palabras: ventas, vendio, importe, ingresos, tienda, tiendas, sucursal, por tienda, ciudad
-- parametros: region, tienda
-- descripcion: Importe neto de ventas por tienda (con su ciudad y región).
SELECT t.nombre_tienda,
       t.ciudad,
       t.region,
       SUM(f.importe_neto) AS importe_neto
FROM fact_ventas f
JOIN dim_tienda t ON t.tienda_key = f.tienda_key
WHERE (%(region)s::text IS NULL OR t.region        = %(region)s)
  AND (%(tienda)s::text IS NULL OR t.nombre_tienda = %(tienda)s)
GROUP BY t.nombre_tienda, t.ciudad, t.region
ORDER BY importe_neto DESC;

-- name: top_productos
-- db: dw
-- palabras: producto mas vendido, productos mas vendidos, mas vendidos, top productos, mejores productos, productos con mas ventas
-- parametros: categoria
-- descripcion: Los 5 productos con mayor importe neto de ventas.
SELECT p.producto_id,
       p.nombre_producto,
       p.categoria,
       SUM(f.cantidad)     AS unidades,
       SUM(f.importe_neto) AS importe_neto
FROM fact_ventas f
JOIN dim_producto p ON p.producto_key = f.producto_key
WHERE (%(categoria)s::text IS NULL OR p.categoria = %(categoria)s)
GROUP BY p.producto_id, p.nombre_producto, p.categoria
ORDER BY importe_neto DESC, p.producto_id
LIMIT 5;

-- name: top_clientes
-- db: dw
-- palabras: clientes con mas compras, mejores clientes, cliente que mas compro, top clientes, clientes frecuentes, mas compras
-- descripcion: Los 5 clientes registrados con más compras (se excluyen las ventas sin cliente, customer_id = -1).
SELECT c.customer_id,
       c.nombre,
       c.region_cliente,
       COUNT(DISTINCT f.order_id) AS compras,
       SUM(f.importe_neto)        AS importe_neto
FROM fact_ventas f
JOIN dim_cliente c ON c.cliente_key = f.cliente_key
WHERE c.customer_id > 0
GROUP BY c.customer_id, c.nombre, c.region_cliente
ORDER BY compras DESC, importe_neto DESC, c.customer_id
LIMIT 5;

-- name: ventas_por_mes
-- db: dw
-- palabras: por mes, mensual, mensuales, cada mes, mes con mas ventas, meses, ventas del mes
-- descripcion: Importe neto de ventas por mes.
SELECT t.anio,
       t.mes,
       t.nombre_mes,
       SUM(f.importe_neto) AS importe_neto
FROM fact_ventas f
JOIN dim_tiempo t ON t.tiempo_key = f.tiempo_key
GROUP BY t.anio, t.mes, t.nombre_mes
ORDER BY t.anio, t.mes;

-- name: descuentos_total
-- db: dw
-- palabras: descuento, monto total de descuentos, porcentaje de descuento, cuanto se descontó, descontado
-- descripcion: Monto total de descuentos aplicados y su porcentaje sobre el importe bruto.
SELECT SUM(f.importe_bruto)    AS importe_bruto,
       SUM(f.monto_descuento)  AS monto_descuento,
       SUM(f.importe_neto)     AS importe_neto,
       ROUND(100.0 * SUM(f.monto_descuento) / NULLIF(SUM(f.importe_bruto), 0), 2) AS pct_descuento
FROM fact_ventas f;

-- name: impacto_descuentos_categoria
-- db: dw
-- palabras: descuento, impacto, por categoria, margen, categoria
-- descripcion: Importe bruto, descuento aplicado, importe neto y % de descuento por categoría.
SELECT p.categoria,
       SUM(f.importe_bruto)    AS importe_bruto,
       SUM(f.monto_descuento)  AS monto_descuento,
       SUM(f.importe_neto)     AS importe_neto,
       ROUND(100.0 * SUM(f.monto_descuento) / NULLIF(SUM(f.importe_bruto), 0), 2) AS pct_descuento
FROM fact_ventas f
JOIN dim_producto p ON p.producto_key = f.producto_key
GROUP BY p.categoria
ORDER BY monto_descuento DESC;

-- name: productos_por_categoria
-- db: dw
-- palabras: cuantos productos, numero de productos, cantidad de productos, productos hay, categoria, categorias, por categoria
-- parametros: categoria
-- descripcion: Cantidad de productos del catálogo por categoría.
SELECT p.categoria,
       COUNT(*) AS productos
FROM dim_producto p
WHERE (%(categoria)s::text IS NULL OR p.categoria = %(categoria)s)
GROUP BY p.categoria
ORDER BY productos DESC, p.categoria;

-- name: productos_por_proveedor
-- db: dw
-- palabras: cuantos productos, numero de productos, cantidad de productos, suministra, suministran, proveedor, abastece, surte
-- requiere: proveedor
-- descripcion: Cantidad de productos que suministra un proveedor, con su país (según el ERP).
SELECT p.nombre_proveedor,
       p.pais_proveedor,
       COUNT(*) AS productos
FROM dim_producto p
WHERE p.nombre_proveedor = %(proveedor)s
GROUP BY p.nombre_proveedor, p.pais_proveedor;

-- name: ventas_por_proveedor
-- db: dw
-- palabras: proveedor, proveedores, ventas, importe, vendio, mas ventas
-- enriquece: nombre_proveedor
-- descripcion: Los 5 proveedores con mayor importe neto de ventas de sus productos.
SELECT p.nombre_proveedor,
       p.pais_proveedor,
       SUM(f.importe_neto) AS importe_neto
FROM fact_ventas f
JOIN dim_producto p ON p.producto_key = f.producto_key
GROUP BY p.proveedor_id, p.nombre_proveedor, p.pais_proveedor
ORDER BY importe_neto DESC, p.proveedor_id
LIMIT 5;

-- name: tiendas_por_region
-- db: dw
-- palabras: cuantas tiendas, numero de tiendas, tiendas hay, tiendas tiene, tiendas por region
-- parametros: region
-- descripcion: Cantidad de tiendas por región (según las cargadas en dim_tienda).
SELECT t.region,
       COUNT(*) AS tiendas
FROM dim_tienda t
WHERE (%(region)s::text IS NULL OR t.region = %(region)s)
GROUP BY t.region
ORDER BY tiendas DESC, t.region;

-- name: clientes_por_rango_region
-- db: dw
-- palabras: rango de edad, edad, jovenes, adultos, mayores, segmentacion, clientes por region, cuantos clientes
-- parametros: region
-- descripcion: Clientes por región y rango de edad (Joven <36, Adulto 36-54, Mayor >54; la edad se calcula al cargar con PDI).
SELECT c.region_cliente,
       c.rango_edad,
       COUNT(*) AS clientes
FROM dim_cliente c
WHERE c.customer_id > 0
  AND (%(region)s::text IS NULL OR c.region_cliente = %(region)s)
GROUP BY c.region_cliente, c.rango_edad
ORDER BY c.region_cliente, c.rango_edad;

-- name: precio_medio_categoria_region
-- db: dw
-- palabras: precio medio, precio promedio, precios, precio por region, inconsistente, sobrevalorado
-- parametros: categoria
-- descripcion: Precio unitario medio vendido (importe bruto / cantidad) por categoría y región.
SELECT p.categoria,
       t.region,
       ROUND(SUM(f.importe_bruto) / NULLIF(SUM(f.cantidad), 0), 2) AS precio_unitario_medio
FROM fact_ventas f
JOIN dim_producto p ON p.producto_key = f.producto_key
JOIN dim_tienda   t ON t.tienda_key   = f.tienda_key
WHERE (%(categoria)s::text IS NULL OR p.categoria = %(categoria)s)
GROUP BY p.categoria, t.region
ORDER BY p.categoria, t.region;

-- name: dv_hubs_conteo
-- db: dv
-- palabras: data vault, hub, hubs, trazabilidad, load_date, record_source, registros en el data vault
-- descripcion: Registros por hub del Data Vault, primera carga y número de fuentes (trazabilidad).
SELECT 'hub_cliente' AS hub, COUNT(*) AS registros, MIN(load_date) AS primera_carga, COUNT(DISTINCT record_source) AS fuentes FROM hub_cliente
UNION ALL
SELECT 'hub_producto', COUNT(*), MIN(load_date), COUNT(DISTINCT record_source) FROM hub_producto
UNION ALL
SELECT 'hub_proveedor', COUNT(*), MIN(load_date), COUNT(DISTINCT record_source) FROM hub_proveedor
UNION ALL
SELECT 'hub_tienda', COUNT(*), MIN(load_date), COUNT(DISTINCT record_source) FROM hub_tienda;
