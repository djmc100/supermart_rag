# Evidencias del ETL (completar tras ejecutar PDI)

> Plantilla: pega aquí la salida **real** de los scripts. No rellenar con valores supuestos.

## Mercado de datos (`sql/conteo_filas_dw.sql`)

| Tabla | Filas obtenidas | Esperado según los datos fuente |
|---|---|---|
| dim_cliente | _(pegar)_ | 200 clientes + 1 fila «desconocido» (id −1), si PDI la crea |
| dim_producto | _(pegar)_ | 150 |
| dim_tienda | _(pegar)_ | 8 |
| dim_tiempo | _(pegar)_ | _(según el trabajo de PDI)_ |
| fact_ventas | _(pegar)_ | 474 (500 − 26 rechazadas por cantidad ≤ 0) |

## Data Vault (`sql/conteo_filas_dv.sql`)

| Tabla | Filas obtenidas |
|---|---|
| hub_cliente / hub_producto / hub_proveedor / hub_tienda | _(pegar)_ |
| link_venta / link_producto_proveedor | _(pegar)_ |
| sat_* | _(pegar)_ |

Trazabilidad (`load_date`, `record_source` presentes): _(pegar el resultado de la última consulta: todas las cuentas deben ser 0)_.

## Limpieza comprobada

- [ ] Fechas con dos formatos (`YYYY-MM-DD` y `DD/MM/YYYY`) unificadas.
- [ ] Ventas sin cliente asignadas al cliente desconocido (−1) (en los datos fuente: 39 de las 474 válidas).
- [ ] Precios con `$` y coma decimal convertidos a número.
- [ ] Descuentos fuera de [0, 1] puestos a 0.
- [ ] Categorías, regiones y países normalizados.
- [ ] 26 ventas con cantidad ≤ 0 en `pentaho/rechazados/`.

## Capturas y descripción de cada transformación

_(una captura y una frase por cada `.ktr`: T_dim_cliente, T_dim_producto, T_dim_tienda, T_dim_tiempo, T_fact_ventas, T_hub_*, T_link_*, T_sat_*)_
