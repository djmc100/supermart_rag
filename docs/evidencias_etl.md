# Evidencias del ETL

Salidas **reales** de `sql/conteo_filas_dw.sql` y `sql/conteo_filas_dv.sql`, ejecutados en PostgreSQL tras correr
`Job_Carga_DW.kjb` y `Job_Carga_DV.kjb` (valores copiados de las salidas CSV de las consultas, sin retocar).

## Mercado de datos (`sql/conteo_filas_dw.sql`)

| Tabla | Filas obtenidas | Esperado según los datos fuente |
|---|---|---|
| dim_cliente | 201 | 200 clientes + 1 fila «desconocido» (`cliente_key` 0, `customer_id` −1), que inserta el SQL «Preparar tablas DW» del job |
| dim_producto | 150 | 150 |
| dim_tienda | 8 | 8 |
| dim_tiempo | 1461 | 1461 (calendario del 2022-01-01 al 2025-12-31, generado en `T_dim_tiempo`) |
| fact_ventas | 474 | 474 (500 leídas − 26 rechazadas por cantidad ≤ 0) |

Las 26 ventas rechazadas quedan en `pentaho/rechazados/` (tres archivos, uno por transformación que filtra: `fact_ventas`, `link_venta` y `sat_venta`;
cada uno con 26 filas más la cabecera).

Limpieza: categorías (`SELECT categoria, COUNT(*) FROM dim_producto GROUP BY 1`) y regiones de cliente (`... FROM dim_cliente GROUP BY region_cliente`).

| Categoría | Productos | | Región del cliente | Clientes |
|---|---|---|---|---|
| Limpieza | 34 | | Oriente | 74 |
| Hogar | 30 | | Centro | 72 |
| Juguete | 23 | | Occidente | 54 |
| Electrónico | 22 | | Desconocido | 1 |
| Lácteo | 22 | | | |
| Alimento | 19 | | | |
| **Total** | **150** | | **Total** | **201** |

Solo quedan 6 categorías y 3 regiones (más la fila «Desconocido»): no sobrevive ninguna variante sin normalizar.

## Data Vault (`sql/conteo_filas_dv.sql`)

| Tabla | Filas obtenidas |
|---|---|
| hub_cliente | 201 (200 clientes + el cliente fantasma −1 de `T_hub_cliente`) |
| hub_producto | 150 |
| hub_proveedor | 25 |
| hub_tienda | 8 |
| link_venta | 474 |
| link_producto_proveedor | 150 |
| sat_cliente | 200 (`T_sat_cliente` solo lee `clientes.json`: el cliente −1 no tiene satélite) |
| sat_producto | 150 |
| sat_proveedor | 25 |
| sat_tienda | 8 |
| sat_venta | 474 |

Trazabilidad (`load_date` y `record_source` presentes): la consulta de control devolvió **0** en las seis cuentas que comprueba
(`hub_cliente`, `hub_producto`, `hub_proveedor`, `hub_tienda`, `link_venta`, `sat_venta`):

| hub_cliente_sin_traza | hub_producto_sin_traza | hub_proveedor_sin_traza | hub_tienda_sin_traza | link_venta_sin_traza | sat_venta_sin_traza |
|---|---|---|---|---|---|
| 0 | 0 | 0 | 0 | 0 | 0 |

Coherencia entre ambos modelos: 474 hechos en el mercado y 474 en `link_venta`/`sat_venta`; 150 productos y 8 tiendas en los dos; 200 clientes reales + el −1 en los dos.

## Limpieza comprobada

Solo se marcan los puntos que respaldan las salidas anteriores; el resto está pendiente de comprobar con una consulta sobre el DW.

- [ ] Fechas con dos formatos (`YYYY-MM-DD` y `DD/MM/YYYY`) unificadas.
- [ ] Ventas sin cliente asignadas al cliente desconocido (−1) (en los datos fuente: 39 de las 474 válidas).
- [ ] Precios con `$` y coma decimal convertidos a número.
- [ ] Descuentos fuera de [0, 1] puestos a 0.
- [x] Categorías y regiones normalizadas (tablas de arriba).
- [ ] Países normalizados.
- [x] 26 ventas con cantidad ≤ 0 en `pentaho/rechazados/` y `fact_ventas` con 474 filas.

## Descripción de cada transformación

Las frases salen de los pasos de cada `.ktr`/`.kjb`. Las capturas de pantalla de Spoon van en `docs/capturas/` (una por transformación, con el nombre del `.ktr`); **pendientes de añadir**.

### Mercado de datos (`Job_Carga_DW.kjb`: vacía las tablas, inserta el cliente desconocido y ejecuta las cinco transformaciones en este orden)

| Transformación | Qué hace |
|---|---|
| `T_dim_tienda` | Lee `tiendas.xlsx`, asigna la ciudad de cada tienda, selecciona columnas y carga `dim_tienda` con una clave sustituta (`tienda_key`). |
| `T_dim_producto` | Lee `productos.xlsx` y `proveedores.xlsx`; normaliza categoría y país, convierte el precio a número (quita `$` y cambia la coma decimal por punto), normaliza la fecha del contrato, limpia el nombre del producto y une el proveedor; carga `dim_producto` con `producto_key`. |
| `T_dim_cliente` | Lee `clientes.json`, aplica trim y mayúsculas/minúsculas, normaliza la región, calcula edad, rango de edad y preferencias y carga `dim_cliente` con `cliente_key`. |
| `T_dim_tiempo` | Genera con SQL un calendario diario (2022-2025) con día de la semana, semana, mes, trimestre, año y marca de festivos y vísperas; carga `dim_tiempo`. |
| `T_fact_ventas` | Lee `ventas.csv`; unifica las fechas, limpia precios y descuentos, calcula bruto, descuento y neto, busca `cliente_key`, `producto_key` y `tienda_key` (ventas sin cliente → −1) y carga `fact_ventas`; desvía a `pentaho/rechazados/` las filas con cantidad ≤ 0. |

### Data Vault (`Job_Carga_DV.kjb`: vacía las tablas y ejecuta las once transformaciones: hubs → links → satélites)

| Transformación | Qué hace |
|---|---|
| `T_hub_cliente` | Clave de negocio `customer_id` de `clientes.json` más el cliente fantasma −1; calcula `hub_cliente_hk` (hash), `load_date` y carga `hub_cliente`. |
| `T_hub_producto` | Clave de negocio de `productos.xlsx`; hash `hub_producto_hk`, `load_date` y carga `hub_producto`. |
| `T_hub_proveedor` | Clave de negocio de `proveedores.xlsx`; hash `hub_proveedor_hk`, `load_date` y carga `hub_proveedor`. |
| `T_hub_tienda` | Clave de negocio de `tiendas.xlsx`; hash `hub_tienda_hk`, `load_date` y carga `hub_tienda`. |
| `T_link_venta` | Lee `ventas.csv`, calcula los hashes de cliente, producto y tienda y el `link_venta_hk` de la relación, y carga `link_venta`; rechaza cantidad ≤ 0. |
| `T_link_producto_proveedor` | Relaciona cada producto de `productos.xlsx` con su proveedor mediante los hashes de ambos hubs y carga `link_producto_proveedor`. |
| `T_sat_cliente` | Limpia y normaliza los atributos de `clientes.json` (región incluida), calcula `hash_diff` y carga `sat_cliente`. |
| `T_sat_producto` | Normaliza categoría, precio y nombre de `productos.xlsx`, calcula `hash_diff` y carga `sat_producto`. |
| `T_sat_proveedor` | Normaliza nombre, país y fecha de contrato de `proveedores.xlsx`, calcula `hash_diff` y carga `sat_proveedor`. |
| `T_sat_tienda` | Asigna la ciudad de cada tienda de `tiendas.xlsx`, calcula `hash_diff` y carga `sat_tienda`. |
| `T_sat_venta` | Atributos de cada venta de `ventas.csv` (fecha, cantidad, precio y descuento) ligados a `link_venta_hk`, con `hash_diff`, `load_date` y `record_source`; carga `sat_venta` y rechaza cantidad ≤ 0. |
