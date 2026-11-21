-- Database generated with pgModeler (PostgreSQL Database Modeler).
-- pgModeler version: 1.1.0-beta1
-- PostgreSQL version: 16.0
-- Project Site: pgmodeler.io
-- Model Author: ---

-- Database creation must be performed outside a multi lined SQL file. 
-- These commands were put in this file only as a convenience.
-- 
-- object: supermart_dv | type: DATABASE --
-- DROP DATABASE IF EXISTS supermart_dv;
CREATE DATABASE supermart_dv
	ENCODING = 'UTF8'
	LC_COLLATE = 'es_CU'
	LC_CTYPE = 'es_CU'
	TABLESPACE = pg_default
	OWNER = postgres;
-- ddl-end --


-- object: public.hub_cliente | type: TABLE --
-- DROP TABLE IF EXISTS public.hub_cliente CASCADE;
CREATE TABLE public.hub_cliente (
	hub_cliente_hk character varying(32) NOT NULL,
	cliente_id bigint NOT NULL,
	load_date timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
	record_source character varying(100) NOT NULL,
	CONSTRAINT pk_hub_cliente PRIMARY KEY (hub_cliente_hk),
	CONSTRAINT uq_hub_cliente_bk UNIQUE (cliente_id)
);
-- ddl-end --
COMMENT ON TABLE public.hub_cliente IS E'Hub: clientes (clave de negocio customer_id, CRM)';
-- ddl-end --
ALTER TABLE public.hub_cliente OWNER TO postgres;
-- ddl-end --

-- object: public.hub_producto | type: TABLE --
-- DROP TABLE IF EXISTS public.hub_producto CASCADE;
CREATE TABLE public.hub_producto (
	hub_producto_hk character varying(32) NOT NULL,
	producto_id bigint NOT NULL,
	load_date timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
	record_source character varying(100) NOT NULL,
	CONSTRAINT pk_hub_producto PRIMARY KEY (hub_producto_hk),
	CONSTRAINT uq_hub_producto_bk UNIQUE (producto_id)
);
-- ddl-end --
COMMENT ON TABLE public.hub_producto IS E'Hub: productos (clave de negocio product_id, ERP)';
-- ddl-end --
ALTER TABLE public.hub_producto OWNER TO postgres;
-- ddl-end --

-- object: public.hub_proveedor | type: TABLE --
-- DROP TABLE IF EXISTS public.hub_proveedor CASCADE;
CREATE TABLE public.hub_proveedor (
	hub_proveedor_hk character varying(32) NOT NULL,
	proveedor_id bigint NOT NULL,
	load_date timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
	record_source character varying(100) NOT NULL,
	CONSTRAINT pk_hub_proveedor PRIMARY KEY (hub_proveedor_hk),
	CONSTRAINT uq_hub_proveedor_bk UNIQUE (proveedor_id)
);
-- ddl-end --
COMMENT ON TABLE public.hub_proveedor IS E'Hub: proveedores (clave de negocio proveedor_id, ERP)';
-- ddl-end --
ALTER TABLE public.hub_proveedor OWNER TO postgres;
-- ddl-end --

-- object: public.hub_tienda | type: TABLE --
-- DROP TABLE IF EXISTS public.hub_tienda CASCADE;
CREATE TABLE public.hub_tienda (
	hub_tienda_hk character varying(32) NOT NULL,
	tienda_id integer NOT NULL,
	load_date timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
	record_source character varying(100) NOT NULL,
	CONSTRAINT pk_hub_tienda PRIMARY KEY (hub_tienda_hk),
	CONSTRAINT uq_hub_tienda_bk UNIQUE (tienda_id)
);
-- ddl-end --
COMMENT ON TABLE public.hub_tienda IS E'Hub: tiendas (clave de negocio store_id, SIV)';
-- ddl-end --
ALTER TABLE public.hub_tienda OWNER TO postgres;
-- ddl-end --

-- object: public.link_venta | type: TABLE --
-- DROP TABLE IF EXISTS public.link_venta CASCADE;
CREATE TABLE public.link_venta (
	link_venta_hk character varying(32) NOT NULL,
	hub_cliente_hk character varying(32) NOT NULL,
	hub_producto_hk character varying(32) NOT NULL,
	hub_tienda_hk character varying(32) NOT NULL,
	order_id bigint NOT NULL,
	load_date timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
	record_source character varying(100) NOT NULL,
	CONSTRAINT pk_link_venta PRIMARY KEY (link_venta_hk)
);
-- ddl-end --
COMMENT ON TABLE public.link_venta IS E'Link: línea de venta entre cliente, producto y tienda';
-- ddl-end --
ALTER TABLE public.link_venta OWNER TO postgres;
-- ddl-end --

-- object: public.link_producto_proveedor | type: TABLE --
-- DROP TABLE IF EXISTS public.link_producto_proveedor CASCADE;
CREATE TABLE public.link_producto_proveedor (
	link_producto_proveedor_hk character varying(32) NOT NULL,
	hub_producto_hk character varying(32) NOT NULL,
	hub_proveedor_hk character varying(32) NOT NULL,
	load_date timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
	record_source character varying(100) NOT NULL,
	CONSTRAINT pk_link_producto_proveedor PRIMARY KEY (link_producto_proveedor_hk),
	CONSTRAINT uq_lpp UNIQUE (hub_producto_hk,hub_proveedor_hk)
);
-- ddl-end --
COMMENT ON TABLE public.link_producto_proveedor IS E'Link: relación entre producto y proveedor';
-- ddl-end --
ALTER TABLE public.link_producto_proveedor OWNER TO postgres;
-- ddl-end --

-- object: public.sat_cliente | type: TABLE --
-- DROP TABLE IF EXISTS public.sat_cliente CASCADE;
CREATE TABLE public.sat_cliente (
	hub_cliente_hk character varying(32) NOT NULL,
	load_date timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
	load_end_date timestamp,
	hash_diff character varying(32) NOT NULL,
	nombre character varying(255),
	email character varying(255),
	edad integer,
	region character varying(100),
	fecha_registro date,
	preferencias text[],
	record_source character varying(100) NOT NULL,
	CONSTRAINT pk_sat_cliente PRIMARY KEY (hub_cliente_hk,load_date)
);
-- ddl-end --
COMMENT ON TABLE public.sat_cliente IS E'Satellite de hub_cliente: datos del CRM';
-- ddl-end --
ALTER TABLE public.sat_cliente OWNER TO postgres;
-- ddl-end --

-- object: public.sat_producto | type: TABLE --
-- DROP TABLE IF EXISTS public.sat_producto CASCADE;
CREATE TABLE public.sat_producto (
	hub_producto_hk character varying(32) NOT NULL,
	load_date timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
	load_end_date timestamp,
	hash_diff character varying(32) NOT NULL,
	nombre_producto character varying(255),
	categoria character varying(100),
	precio_base numeric(12,2),
	stock_minimo integer,
	record_source character varying(100) NOT NULL,
	CONSTRAINT pk_sat_producto PRIMARY KEY (hub_producto_hk,load_date)
);
-- ddl-end --
COMMENT ON TABLE public.sat_producto IS E'Satellite de hub_producto: datos del ERP';
-- ddl-end --
ALTER TABLE public.sat_producto OWNER TO postgres;
-- ddl-end --

-- object: public.sat_proveedor | type: TABLE --
-- DROP TABLE IF EXISTS public.sat_proveedor CASCADE;
CREATE TABLE public.sat_proveedor (
	hub_proveedor_hk character varying(32) NOT NULL,
	load_date timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
	load_end_date timestamp,
	hash_diff character varying(32) NOT NULL,
	nombre_proveedor character varying(255),
	pais character varying(100),
	fecha_contrato date,
	record_source character varying(100) NOT NULL,
	CONSTRAINT pk_sat_proveedor PRIMARY KEY (hub_proveedor_hk,load_date)
);
-- ddl-end --
COMMENT ON TABLE public.sat_proveedor IS E'Satellite de hub_proveedor: datos del ERP';
-- ddl-end --
ALTER TABLE public.sat_proveedor OWNER TO postgres;
-- ddl-end --

-- object: public.sat_tienda | type: TABLE --
-- DROP TABLE IF EXISTS public.sat_tienda CASCADE;
CREATE TABLE public.sat_tienda (
	hub_tienda_hk character varying(32) NOT NULL,
	load_date timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
	load_end_date timestamp,
	hash_diff character varying(32) NOT NULL,
	ciudad character varying(100),
	region character varying(100),
	record_source character varying(100) NOT NULL,
	CONSTRAINT pk_sat_tienda PRIMARY KEY (hub_tienda_hk,load_date)
);
-- ddl-end --
COMMENT ON TABLE public.sat_tienda IS E'Satellite de hub_tienda: ciudad y región';
-- ddl-end --
ALTER TABLE public.sat_tienda OWNER TO postgres;
-- ddl-end --

-- object: public.sat_venta | type: TABLE --
-- DROP TABLE IF EXISTS public.sat_venta CASCADE;
CREATE TABLE public.sat_venta (
	link_venta_hk character varying(32) NOT NULL,
	load_date timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
	load_end_date timestamp,
	hash_diff character varying(32) NOT NULL,
	fecha_venta date,
	cantidad integer,
	precio_unitario numeric(12,2),
	descuento numeric(5,4),
	record_source character varying(100) NOT NULL,
	CONSTRAINT pk_sat_venta PRIMARY KEY (link_venta_hk,load_date)
);
-- ddl-end --
COMMENT ON TABLE public.sat_venta IS E'Satellite de link_venta: cantidad, precio y descuento';
-- ddl-end --
ALTER TABLE public.sat_venta OWNER TO postgres;
-- ddl-end --

-- object: fk_link_venta_cliente | type: CONSTRAINT --
-- ALTER TABLE public.link_venta DROP CONSTRAINT IF EXISTS fk_link_venta_cliente CASCADE;
ALTER TABLE public.link_venta ADD CONSTRAINT fk_link_venta_cliente FOREIGN KEY (hub_cliente_hk)
REFERENCES public.hub_cliente (hub_cliente_hk) MATCH SIMPLE
ON DELETE NO ACTION ON UPDATE NO ACTION;
-- ddl-end --

-- object: fk_link_venta_producto | type: CONSTRAINT --
-- ALTER TABLE public.link_venta DROP CONSTRAINT IF EXISTS fk_link_venta_producto CASCADE;
ALTER TABLE public.link_venta ADD CONSTRAINT fk_link_venta_producto FOREIGN KEY (hub_producto_hk)
REFERENCES public.hub_producto (hub_producto_hk) MATCH SIMPLE
ON DELETE NO ACTION ON UPDATE NO ACTION;
-- ddl-end --

-- object: fk_link_venta_tienda | type: CONSTRAINT --
-- ALTER TABLE public.link_venta DROP CONSTRAINT IF EXISTS fk_link_venta_tienda CASCADE;
ALTER TABLE public.link_venta ADD CONSTRAINT fk_link_venta_tienda FOREIGN KEY (hub_tienda_hk)
REFERENCES public.hub_tienda (hub_tienda_hk) MATCH SIMPLE
ON DELETE NO ACTION ON UPDATE NO ACTION;
-- ddl-end --

-- object: fk_lpp_producto | type: CONSTRAINT --
-- ALTER TABLE public.link_producto_proveedor DROP CONSTRAINT IF EXISTS fk_lpp_producto CASCADE;
ALTER TABLE public.link_producto_proveedor ADD CONSTRAINT fk_lpp_producto FOREIGN KEY (hub_producto_hk)
REFERENCES public.hub_producto (hub_producto_hk) MATCH SIMPLE
ON DELETE NO ACTION ON UPDATE NO ACTION;
-- ddl-end --

-- object: fk_lpp_proveedor | type: CONSTRAINT --
-- ALTER TABLE public.link_producto_proveedor DROP CONSTRAINT IF EXISTS fk_lpp_proveedor CASCADE;
ALTER TABLE public.link_producto_proveedor ADD CONSTRAINT fk_lpp_proveedor FOREIGN KEY (hub_proveedor_hk)
REFERENCES public.hub_proveedor (hub_proveedor_hk) MATCH SIMPLE
ON DELETE NO ACTION ON UPDATE NO ACTION;
-- ddl-end --

-- object: fk_sat_cliente_hub | type: CONSTRAINT --
-- ALTER TABLE public.sat_cliente DROP CONSTRAINT IF EXISTS fk_sat_cliente_hub CASCADE;
ALTER TABLE public.sat_cliente ADD CONSTRAINT fk_sat_cliente_hub FOREIGN KEY (hub_cliente_hk)
REFERENCES public.hub_cliente (hub_cliente_hk) MATCH SIMPLE
ON DELETE NO ACTION ON UPDATE NO ACTION;
-- ddl-end --

-- object: fk_sat_producto_hub | type: CONSTRAINT --
-- ALTER TABLE public.sat_producto DROP CONSTRAINT IF EXISTS fk_sat_producto_hub CASCADE;
ALTER TABLE public.sat_producto ADD CONSTRAINT fk_sat_producto_hub FOREIGN KEY (hub_producto_hk)
REFERENCES public.hub_producto (hub_producto_hk) MATCH SIMPLE
ON DELETE NO ACTION ON UPDATE NO ACTION;
-- ddl-end --

-- object: fk_sat_proveedor_hub | type: CONSTRAINT --
-- ALTER TABLE public.sat_proveedor DROP CONSTRAINT IF EXISTS fk_sat_proveedor_hub CASCADE;
ALTER TABLE public.sat_proveedor ADD CONSTRAINT fk_sat_proveedor_hub FOREIGN KEY (hub_proveedor_hk)
REFERENCES public.hub_proveedor (hub_proveedor_hk) MATCH SIMPLE
ON DELETE NO ACTION ON UPDATE NO ACTION;
-- ddl-end --

-- object: fk_sat_tienda_hub | type: CONSTRAINT --
-- ALTER TABLE public.sat_tienda DROP CONSTRAINT IF EXISTS fk_sat_tienda_hub CASCADE;
ALTER TABLE public.sat_tienda ADD CONSTRAINT fk_sat_tienda_hub FOREIGN KEY (hub_tienda_hk)
REFERENCES public.hub_tienda (hub_tienda_hk) MATCH SIMPLE
ON DELETE NO ACTION ON UPDATE NO ACTION;
-- ddl-end --

-- object: fk_sat_venta_link | type: CONSTRAINT --
-- ALTER TABLE public.sat_venta DROP CONSTRAINT IF EXISTS fk_sat_venta_link CASCADE;
ALTER TABLE public.sat_venta ADD CONSTRAINT fk_sat_venta_link FOREIGN KEY (link_venta_hk)
REFERENCES public.link_venta (link_venta_hk) MATCH SIMPLE
ON DELETE NO ACTION ON UPDATE NO ACTION;
-- ddl-end --


