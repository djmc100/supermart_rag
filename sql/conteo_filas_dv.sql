-- Evidencia del ETL (Data Vault). Ejecutar tras correr Job_Carga_DV:
--   psql -d supermart_dv -f sql/conteo_filas_dv.sql
SELECT 'hub_cliente' AS tabla, COUNT(*) AS filas FROM hub_cliente
UNION ALL SELECT 'hub_producto', COUNT(*) FROM hub_producto
UNION ALL SELECT 'hub_proveedor', COUNT(*) FROM hub_proveedor
UNION ALL SELECT 'hub_tienda', COUNT(*) FROM hub_tienda
UNION ALL SELECT 'link_venta', COUNT(*) FROM link_venta
UNION ALL SELECT 'link_producto_proveedor', COUNT(*) FROM link_producto_proveedor
UNION ALL SELECT 'sat_cliente', COUNT(*) FROM sat_cliente
UNION ALL SELECT 'sat_producto', COUNT(*) FROM sat_producto
UNION ALL SELECT 'sat_proveedor', COUNT(*) FROM sat_proveedor
UNION ALL SELECT 'sat_tienda', COUNT(*) FROM sat_tienda
UNION ALL SELECT 'sat_venta', COUNT(*) FROM sat_venta;

-- Trazabilidad: load_date y record_source presentes en todo (todas las cuentas deben dar 0)
SELECT
  (SELECT COUNT(*) FROM hub_cliente    WHERE load_date IS NULL OR record_source IS NULL) AS hub_cliente_sin_traza,
  (SELECT COUNT(*) FROM hub_producto   WHERE load_date IS NULL OR record_source IS NULL) AS hub_producto_sin_traza,
  (SELECT COUNT(*) FROM hub_proveedor  WHERE load_date IS NULL OR record_source IS NULL) AS hub_proveedor_sin_traza,
  (SELECT COUNT(*) FROM hub_tienda     WHERE load_date IS NULL OR record_source IS NULL) AS hub_tienda_sin_traza,
  (SELECT COUNT(*) FROM link_venta     WHERE load_date IS NULL OR record_source IS NULL) AS link_venta_sin_traza,
  (SELECT COUNT(*) FROM sat_venta      WHERE load_date IS NULL OR record_source IS NULL) AS sat_venta_sin_traza;
