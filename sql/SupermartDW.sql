--
-- ER/Studio 8.0 SQL Code Generation
-- Company :      UCLV
-- Project :      SupermartDW.DM1
--
-- Date Created : Thursday, October 15, 2026 17:11:26
-- Target DBMS : PostgreSQL 8.0
--

-- 
-- TABLE: dim_cliente 
--

CREATE TABLE dim_cliente(
    cliente_key       int4            NOT NULL,
    customer_id       int4            NOT NULL,
    nombre            varchar(100)    NOT NULL,
    email             varchar(100),
    edad              int4,
    rango_edad        varchar(15)     NOT NULL,
    region_cliente    varchar(15)     NOT NULL,
    fecha_registro    date,
    preferencias      varchar(500),
    PRIMARY KEY (cliente_key),
     UNIQUE (customer_id)
)
;



-- 
-- TABLE: dim_producto 
--

CREATE TABLE dim_producto(
    producto_key                int4              NOT NULL,
    producto_id                 int4              NOT NULL,
    nombre_producto             varchar(100)      NOT NULL,
    categoria                   varchar(30)       NOT NULL,
    precio_base                 numeric(12, 2),
    stock_minimo                int4,
    proveedor_id                int4,
    nombre_proveedor            varchar(100),
    pais_proveedor              varchar(50),
    fecha_contrato_proveedor    date,
    PRIMARY KEY (producto_key),
     UNIQUE (producto_id)
)
;



-- 
-- TABLE: dim_tiempo 
--

CREATE TABLE dim_tiempo(
    tiempo_key            int4           NOT NULL,
    fecha                 date           NOT NULL,
    dia_semana            int4           NOT NULL,
    nombre_dia_semana     varchar(10)    NOT NULL,
    dia_mes               int4           NOT NULL,
    semana_mes            int4           NOT NULL,
    dia_anio              int4           NOT NULL,
    semana_anio           int4           NOT NULL,
    mes                   int4           NOT NULL,
    nombre_mes            varchar(10)    NOT NULL,
    trimestre             int4           NOT NULL,
    anio                  int4           NOT NULL,
    es_festivo            char(1)        DEFAULT 'N' NOT NULL,
    es_vispera_festivo    char(1)        DEFAULT 'N' NOT NULL,
    PRIMARY KEY (tiempo_key),
     UNIQUE (fecha)
)
;



-- 
-- TABLE: dim_tienda 
--

CREATE TABLE dim_tienda(
    tienda_key       int4           NOT NULL,
    store_id         int4           NOT NULL,
    nombre_tienda    varchar(60)    NOT NULL,
    ciudad           varchar(50)    NOT NULL,
    region           varchar(15)    NOT NULL,
    PRIMARY KEY (tienda_key),
     UNIQUE (store_id)
)
;



-- 
-- TABLE: fact_ventas 
--

CREATE TABLE fact_ventas(
    tiempo_key         int4              NOT NULL,
    cliente_key        int4              NOT NULL,
    producto_key       int4              NOT NULL,
    tienda_key         int4              NOT NULL,
    order_id           int4              NOT NULL,
    cantidad           int4              NOT NULL,
    importe_bruto      numeric(14, 2)    NOT NULL,
    monto_descuento    numeric(14, 2)    DEFAULT 0 NOT NULL,
    importe_neto       numeric(14, 2)    NOT NULL,
    PRIMARY KEY (tiempo_key, cliente_key, producto_key, tienda_key, order_id)
)
;



-- 
-- INDEX: fk_fact_ventas_dim_tiempo 
--

CREATE INDEX fk_fact_ventas_dim_tiempo ON fact_ventas(tiempo_key)
;
-- 
-- INDEX: fk_fact_ventas_dim_cliente 
--

CREATE INDEX fk_fact_ventas_dim_cliente ON fact_ventas(cliente_key)
;
-- 
-- INDEX: fk_fact_ventas_dim_producto 
--

CREATE INDEX fk_fact_ventas_dim_producto ON fact_ventas(producto_key)
;
-- 
-- INDEX: fk_fact_ventas_dim_tienda 
--

CREATE INDEX fk_fact_ventas_dim_tienda ON fact_ventas(tienda_key)
;
-- 
-- TABLE: fact_ventas 
--

ALTER TABLE fact_ventas ADD CONSTRAINT fk_fact_ventas_dim_cliente 
    FOREIGN KEY (cliente_key)
    REFERENCES dim_cliente(cliente_key)
;

ALTER TABLE fact_ventas ADD CONSTRAINT fk_fact_ventas_dim_producto 
    FOREIGN KEY (producto_key)
    REFERENCES dim_producto(producto_key)
;

ALTER TABLE fact_ventas ADD CONSTRAINT fk_fact_ventas_dim_tiempo 
    FOREIGN KEY (tiempo_key)
    REFERENCES dim_tiempo(tiempo_key)
;

ALTER TABLE fact_ventas ADD CONSTRAINT fk_fact_ventas_dim_tienda 
    FOREIGN KEY (tienda_key)
    REFERENCES dim_tienda(tienda_key)
;


