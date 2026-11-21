-- Evidencia del ETL (mercado de datos). Ejecutar tras correr Job_Carga_DW:
--   psql -d supermart_dw -f sql/conteo_filas_dw.sql
-- Guardar la salida en docs/evidencias_etl.md. Valores esperables (según los datos fuente y la lógica
-- de PDI): 474 filas en fact_ventas (500 leídas - 26 rechazadas por cantidad <= 0).
SELECT 'dim_cliente'  AS tabla, COUNT(*) AS filas FROM dim_cliente
UNION ALL SELECT 'dim_producto', COUNT(*) FROM dim_producto
UNION ALL SELECT 'dim_tienda',   COUNT(*) FROM dim_tienda
UNION ALL SELECT 'dim_tiempo',   COUNT(*) FROM dim_tiempo
UNION ALL SELECT 'fact_ventas',  COUNT(*) FROM fact_ventas;

-- Limpieza: no deben quedar categorías ni regiones sin normalizar
SELECT categoria, COUNT(*) FROM dim_producto GROUP BY categoria ORDER BY 2 DESC;
SELECT region_cliente, COUNT(*) FROM dim_cliente GROUP BY region_cliente ORDER BY 2 DESC;
