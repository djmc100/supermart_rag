-- =====================================================================
-- CP5 - Gobernanza de datos: validaciones y auditoría en PostgreSQL
-- Base de datos: supermart_dv (Data Vault de SuperMart, SupermartDV.sql)
--
-- Orden de ejecución:
--   1) Crear la BD con SupermartDV.sql (y, opcionalmente, cargarla con PDI).
--   2) Conectarse a supermart_dv y ejecutar este script completo:
--        psql -U postgres -d supermart_dv -f cp5_gobernanza_supermart_dv.sql
--   Es re-ejecutable: usa DROP ... IF EXISTS / CREATE OR REPLACE / IF NOT EXISTS.
--   Los mensajes "PRUEBA ... OK" salen como NOTICE en la consola.
-- =====================================================================


-- =====================================================================
-- 0. DIAGNÓSTICO PREVIO (¿hay datos sucios ya cargados?)
--    ADD CONSTRAINT falla si alguna fila existente viola la regla.
--    Todas las cuentas deberían dar 0 antes de crear los CHECK.
-- =====================================================================
SELECT
    count(*) FILTER (WHERE cantidad IS NULL OR cantidad <= 0)                      AS cantidad_invalida,
    count(*) FILTER (WHERE precio_unitario IS NULL OR precio_unitario <= 0)        AS precio_invalido,
    count(*) FILTER (WHERE descuento IS NULL OR descuento < 0 OR descuento > 1)    AS descuento_invalido
FROM public.sat_venta;


-- =====================================================================
-- TAREA 1 - CALIDAD DE DATOS (CHECK constraints en sat_venta)
-- Nota: un CHECK deja pasar los NULL (la condición da NULL, no FALSE),
-- por eso se añade "IS NOT NULL" para que también se rechacen.
-- Si el diagnóstico anterior da > 0, limpiar esas filas o crear la
-- restricción con NOT VALID y validarla después (ver informe).
-- =====================================================================
ALTER TABLE public.sat_venta DROP CONSTRAINT IF EXISTS chk_cantidad_positiva;
ALTER TABLE public.sat_venta DROP CONSTRAINT IF EXISTS chk_descuento_rango;
ALTER TABLE public.sat_venta DROP CONSTRAINT IF EXISTS chk_precio_positivo;

ALTER TABLE public.sat_venta
    ADD CONSTRAINT chk_cantidad_positiva CHECK (cantidad IS NOT NULL AND cantidad > 0);

ALTER TABLE public.sat_venta
    ADD CONSTRAINT chk_descuento_rango  CHECK (descuento IS NOT NULL AND descuento >= 0 AND descuento <= 1);

ALTER TABLE public.sat_venta
    ADD CONSTRAINT chk_precio_positivo  CHECK (precio_unitario IS NOT NULL AND precio_unitario > 0);

-- Pruebas negativas: cada INSERT debe ser rechazado por su CHECK.
-- (El CHECK se evalúa antes que la clave foránea, por eso basta 'test_hk'.)
DO $$
BEGIN
    INSERT INTO public.sat_venta (link_venta_hk, load_date, hash_diff, fecha_venta, cantidad, precio_unitario, descuento, record_source)
    VALUES ('test_hk', NOW(), 'hash_test', CURRENT_DATE, -5, 10.0, 0.1, 'test');
    RAISE EXCEPTION 'PRUEBA 1.1 FALLIDA: se aceptó una cantidad negativa';
EXCEPTION WHEN check_violation THEN
    RAISE NOTICE 'PRUEBA 1.1 OK (cantidad negativa rechazada): %', SQLERRM;
END $$;

DO $$
BEGIN
    INSERT INTO public.sat_venta (link_venta_hk, load_date, hash_diff, fecha_venta, cantidad, precio_unitario, descuento, record_source)
    VALUES ('test_hk', NOW(), 'hash_test', CURRENT_DATE, 5, 10.0, 1.5, 'test');
    RAISE EXCEPTION 'PRUEBA 1.2 FALLIDA: se aceptó un descuento de 1.5';
EXCEPTION WHEN check_violation THEN
    RAISE NOTICE 'PRUEBA 1.2 OK (descuento 1.5 rechazado): %', SQLERRM;
END $$;

DO $$
BEGIN
    INSERT INTO public.sat_venta (link_venta_hk, load_date, hash_diff, fecha_venta, cantidad, precio_unitario, descuento, record_source)
    VALUES ('test_hk', NOW(), 'hash_test', CURRENT_DATE, 5, -10.0, 0.1, 'test');
    RAISE EXCEPTION 'PRUEBA 1.3 FALLIDA: se aceptó un precio negativo';
EXCEPTION WHEN check_violation THEN
    RAISE NOTICE 'PRUEBA 1.3 OK (precio negativo rechazado): %', SQLERRM;
END $$;

-- Prueba positiva: una venta válida SÍ entra (se crean padres de prueba y se hace ROLLBACK).
BEGIN;
    INSERT INTO public.hub_cliente  (hub_cliente_hk,  cliente_id,  record_source) VALUES (md5('t_cli'), -2, 'test');
    INSERT INTO public.hub_producto (hub_producto_hk, producto_id, record_source) VALUES (md5('t_pro'), -2, 'test');
    INSERT INTO public.hub_tienda   (hub_tienda_hk,   tienda_id,   record_source) VALUES (md5('t_tie'), -2, 'test');
    INSERT INTO public.link_venta   (link_venta_hk, hub_cliente_hk, hub_producto_hk, hub_tienda_hk, order_id, record_source)
        VALUES (md5('t_lnk'), md5('t_cli'), md5('t_pro'), md5('t_tie'), -2, 'test');
    INSERT INTO public.sat_venta    (link_venta_hk, hash_diff, fecha_venta, cantidad, precio_unitario, descuento, record_source)
        VALUES (md5('t_lnk'), md5('t_hd'), CURRENT_DATE, 3, 12.50, 0.10, 'test');
    SELECT 'PRUEBA 1.4 OK (venta válida aceptada)' AS resultado, count(*) AS filas
    FROM public.sat_venta WHERE link_venta_hk = md5('t_lnk');
ROLLBACK;


-- =====================================================================
-- TAREA 2 - PRIVACIDAD Y ANONIMIZACIÓN (vista enmascarada + permisos)
-- =====================================================================
CREATE OR REPLACE VIEW public.vista_clientes_anonimizados
WITH (security_barrier = true) AS
SELECT
    s.hub_cliente_hk,
    s.nombre,
    -- Masking: ana.perez@mail.com -> a***@mail.com (si no es un email válido, se oculta todo)
    CASE
        WHEN s.email IS NULL       THEN NULL
        WHEN s.email ~ '^.+@.+$'   THEN regexp_replace(s.email, '^(.)(.*)(@.*)$', E'\\1***\\3')
        ELSE '***'
    END AS email_enmascarado,
    -- Generalización de la edad (rangos) para k-anonymity
    CASE
        WHEN s.edad IS NULL        THEN 'Desconocida'
        WHEN s.edad < 18           THEN '<18'
        WHEN s.edad < 25           THEN '18-24'
        WHEN s.edad BETWEEN 25 AND 34 THEN '25-34'
        WHEN s.edad BETWEEN 35 AND 44 THEN '35-44'
        WHEN s.edad BETWEEN 45 AND 54 THEN '45-54'
        ELSE '55+'
    END AS rango_edad,
    s.region,
    s.load_date
FROM public.sat_cliente s
WHERE s.load_end_date IS NULL;          -- solo la versión vigente

COMMENT ON VIEW public.vista_clientes_anonimizados IS
    'Clientes vigentes con email enmascarado y edad en rangos (para analistas de marketing)';

-- Policy-as-code: marketing solo ve la vista; el auditor ve el dato completo y el log.
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'analista_marketing') THEN
        CREATE ROLE analista_marketing NOLOGIN;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'auditor_datos') THEN
        CREATE ROLE auditor_datos NOLOGIN;
    END IF;
END $$;

GRANT USAGE ON SCHEMA public TO analista_marketing, auditor_datos;
REVOKE ALL ON public.sat_cliente FROM analista_marketing;
GRANT SELECT ON public.vista_clientes_anonimizados TO analista_marketing;
GRANT SELECT ON public.sat_cliente, public.hub_cliente TO auditor_datos;

-- Prueba manual del permiso (ejecutar a mano; debe dar "permission denied for table sat_cliente"):
--   SET ROLE analista_marketing;
--   SELECT * FROM public.sat_cliente;                       -- ERROR esperado
--   SELECT * FROM public.vista_clientes_anonimizados;       -- OK
--   RESET ROLE;


-- =====================================================================
-- TAREA 3 - AUDITORÍA (tabla de logs + trigger genérico)
-- =====================================================================
CREATE TABLE IF NOT EXISTS public.audit_log (
    id                BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tabla_afectada    VARCHAR(100) NOT NULL,
    operacion         VARCHAR(10)  NOT NULL,
    usuario           VARCHAR(100) NOT NULL,
    fecha             TIMESTAMP    NOT NULL DEFAULT NOW(),
    datos_anteriores  JSONB,
    datos_nuevos      JSONB
);

-- Índices para las consultas de linaje
CREATE INDEX IF NOT EXISTS idx_audit_tabla_fecha ON public.audit_log (tabla_afectada, fecha);
CREATE INDEX IF NOT EXISTS idx_audit_cliente_hk
    ON public.audit_log ((COALESCE(datos_nuevos, datos_anteriores) ->> 'hub_cliente_hk'));

-- El log guarda datos en claro (incluido el email): solo el auditor puede leerlo.
REVOKE ALL ON public.audit_log FROM PUBLIC;
GRANT SELECT ON public.audit_log TO auditor_datos;

-- Función de trigger genérica (sirve para cualquier tabla)
CREATE OR REPLACE FUNCTION public.fn_auditar_cambios()
RETURNS TRIGGER AS $$
BEGIN
    IF (TG_OP = 'UPDATE') THEN
        INSERT INTO public.audit_log (tabla_afectada, operacion, usuario, datos_anteriores, datos_nuevos)
        VALUES (TG_TABLE_NAME, TG_OP, current_user, to_jsonb(OLD), to_jsonb(NEW));
        RETURN NEW;
    ELSIF (TG_OP = 'INSERT') THEN
        INSERT INTO public.audit_log (tabla_afectada, operacion, usuario, datos_nuevos)
        VALUES (TG_TABLE_NAME, TG_OP, current_user, to_jsonb(NEW));
        RETURN NEW;
    ELSIF (TG_OP = 'DELETE') THEN
        INSERT INTO public.audit_log (tabla_afectada, operacion, usuario, datos_anteriores)
        VALUES (TG_TABLE_NAME, TG_OP, current_user, to_jsonb(OLD));
        RETURN OLD;
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

-- Asignación a sat_cliente y sat_producto
DROP TRIGGER IF EXISTS trg_audit_sat_cliente  ON public.sat_cliente;
CREATE TRIGGER trg_audit_sat_cliente
    AFTER INSERT OR UPDATE OR DELETE ON public.sat_cliente
    FOR EACH ROW EXECUTE FUNCTION public.fn_auditar_cambios();

DROP TRIGGER IF EXISTS trg_audit_sat_producto ON public.sat_producto;
CREATE TRIGGER trg_audit_sat_producto
    AFTER INSERT OR UPDATE OR DELETE ON public.sat_producto
    FOR EACH ROW EXECUTE FUNCTION public.fn_auditar_cambios();

-- Replicable a cualquier otra tabla, p. ej.:
--   CREATE TRIGGER trg_audit_sat_proveedor
--       AFTER INSERT OR UPDATE OR DELETE ON public.sat_proveedor
--       FOR EACH ROW EXECUTE FUNCTION public.fn_auditar_cambios();
-- (No se activa en sat_venta: con millones de filas ralentizaría la carga y llenaría el log.)


-- =====================================================================
-- DATOS DE DEMOSTRACIÓN (se insertan DESPUÉS de crear los triggers para
-- que queden auditados). Solo se insertan una vez.
-- =====================================================================
DO $$
DECLARE
    v_ana  CONSTANT VARCHAR(32) := md5('900001');
    v_luis CONSTANT VARCHAR(32) := md5('900002');
    v_prod CONSTANT VARCHAR(32) := md5('900001');
BEGIN
    IF NOT EXISTS (SELECT 1 FROM public.hub_cliente WHERE cliente_id = 900001) THEN
        -- Ana Pérez: versión 1 (carga inicial)
        INSERT INTO public.hub_cliente (hub_cliente_hk, cliente_id, load_date, record_source)
        VALUES (v_ana, 900001, TIMESTAMP '2026-01-10 08:00:00', 'clientes.json');
        INSERT INTO public.sat_cliente (hub_cliente_hk, load_date, hash_diff, nombre, email, edad, region, fecha_registro, record_source)
        VALUES (v_ana, TIMESTAMP '2026-01-10 08:00:00', md5('Ana Pérez|ana.perez@mail.com|28|La Habana'),
                'Ana Pérez', 'ana.perez@mail.com', 28, 'La Habana', DATE '2025-06-01', 'clientes.json');
        -- Ana Pérez: cambió su email -> se cierra la versión anterior y se abre una nueva
        UPDATE public.sat_cliente
           SET load_end_date = TIMESTAMP '2026-03-15 09:30:00'
         WHERE hub_cliente_hk = v_ana AND load_end_date IS NULL;
        INSERT INTO public.sat_cliente (hub_cliente_hk, load_date, hash_diff, nombre, email, edad, region, fecha_registro, record_source)
        VALUES (v_ana, TIMESTAMP '2026-03-15 09:30:00', md5('Ana Pérez|ana.p@mail.com|28|La Habana'),
                'Ana Pérez', 'ana.p@mail.com', 28, 'La Habana', DATE '2025-06-01', 'clientes.json');

        -- Segundo cliente (para ver otro rango de edad)
        INSERT INTO public.hub_cliente (hub_cliente_hk, cliente_id, load_date, record_source)
        VALUES (v_luis, 900002, TIMESTAMP '2026-01-10 08:00:00', 'clientes.json');
        INSERT INTO public.sat_cliente (hub_cliente_hk, load_date, hash_diff, nombre, email, edad, region, fecha_registro, record_source)
        VALUES (v_luis, TIMESTAMP '2026-01-10 08:00:00', md5('Luis Gómez|luis.gomez@mail.com|41|Santiago'),
                'Luis Gómez', 'luis.gomez@mail.com', 41, 'Santiago', DATE '2025-08-20', 'clientes.json');
    END IF;

    IF NOT EXISTS (SELECT 1 FROM public.hub_producto WHERE producto_id = 900001) THEN
        -- Producto de demostración y cambio de precio base (auditado en sat_producto)
        INSERT INTO public.hub_producto (hub_producto_hk, producto_id, load_date, record_source)
        VALUES (v_prod, 900001, TIMESTAMP '2026-01-10 08:00:00', 'productos.xlsx');
        INSERT INTO public.sat_producto (hub_producto_hk, load_date, hash_diff, nombre_producto, categoria, precio_base, stock_minimo, record_source)
        VALUES (v_prod, TIMESTAMP '2026-01-10 08:00:00', md5('Arroz 1kg|Alimentos|2.50|20'),
                'Arroz 1kg', 'Alimentos', 2.50, 20, 'productos.xlsx');
        UPDATE public.sat_producto
           SET precio_base = 3.10
         WHERE hub_producto_hk = v_prod AND load_end_date IS NULL;
    END IF;
END $$;


-- =====================================================================
-- PRUEBAS DE LAS TAREAS 2 Y 3
-- =====================================================================
-- 2) Lo que ve marketing: email enmascarado y edad en rangos (sin datos reales)
SELECT * FROM public.vista_clientes_anonimizados
WHERE hub_cliente_hk IN (md5('900001'), md5('900002'));

-- 3) Registro de auditoría (INSERT / UPDATE con datos anteriores y nuevos)
SELECT id, tabla_afectada, operacion, usuario, fecha,
       datos_anteriores ->> 'precio_base' AS precio_anterior,
       datos_nuevos     ->> 'precio_base' AS precio_nuevo
FROM public.audit_log
WHERE tabla_afectada = 'sat_producto'
ORDER BY id;


-- =====================================================================
-- TAREA 4 - LINAJE (¿de dónde salió el dato de Ana Pérez y quién lo modificó?)
-- Función parametrizada por nombre (no por un id fijo): une Hub + Satellite + Auditoría.
-- La auditoría se asocia a cada versión del satellite por (hash key, load_date),
-- así no se multiplican las filas. El email sale enmascarado.
-- =====================================================================
CREATE OR REPLACE FUNCTION public.fn_linaje_cliente(p_nombre TEXT)
RETURNS TABLE (
    id_cliente          BIGINT,
    nombre_cliente      TEXT,
    email_enmascarado   TEXT,
    version_desde       TIMESTAMP,
    version_hasta       TIMESTAMP,
    origen_hub          TEXT,
    origen_satelite     TEXT,
    fecha_auditoria     TIMESTAMP,
    tipo_operacion      TEXT,
    usuario_modificador TEXT
)
LANGUAGE sql STABLE AS $$
    WITH clientes AS (
        SELECT DISTINCT h.hub_cliente_hk, h.cliente_id, h.record_source AS origen_hub
        FROM public.hub_cliente h
        JOIN public.sat_cliente s ON s.hub_cliente_hk = h.hub_cliente_hk
        WHERE s.nombre ILIKE '%' || p_nombre || '%'
    ),
    auditoria AS (
        SELECT c.hub_cliente_hk,
               (COALESCE(a.datos_nuevos, a.datos_anteriores) ->> 'load_date')::timestamp AS load_date_version,
               a.fecha, a.operacion, a.usuario
        FROM clientes c
        JOIN public.audit_log a
          ON a.tabla_afectada = 'sat_cliente'
         AND COALESCE(a.datos_nuevos, a.datos_anteriores) ->> 'hub_cliente_hk' = c.hub_cliente_hk
    )
    SELECT c.cliente_id::bigint,
           s.nombre::text,
           CASE WHEN s.email ~ '^.+@.+$'
                THEN regexp_replace(s.email, '^(.)(.*)(@.*)$', E'\\1***\\3')
                ELSE '***' END::text,
           s.load_date,
           s.load_end_date,
           c.origen_hub::text,
           s.record_source::text,
           a.fecha,
           a.operacion::text,
           a.usuario::text
    FROM clientes c
    JOIN public.sat_cliente s ON s.hub_cliente_hk = c.hub_cliente_hk
    LEFT JOIN auditoria a
           ON a.hub_cliente_hk = c.hub_cliente_hk
          AND a.load_date_version = s.load_date
    ORDER BY s.load_date DESC, a.fecha DESC;
$$;

REVOKE ALL ON FUNCTION public.fn_linaje_cliente(TEXT) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.fn_linaje_cliente(TEXT) TO auditor_datos;

-- Consulta del directivo
SELECT * FROM public.fn_linaje_cliente('Ana Pérez');

-- Complemento: historial completo de auditoría de ese cliente (incluye DELETE,
-- cuyas versiones ya no existen en sat_cliente y por eso no salen en la función).
SELECT a.fecha, a.operacion, a.usuario,
       a.datos_anteriores ->> 'email' AS email_anterior,   -- visible solo para el auditor
       a.datos_nuevos     ->> 'email' AS email_nuevo
FROM public.audit_log a
WHERE a.tabla_afectada = 'sat_cliente'
  AND COALESCE(a.datos_nuevos, a.datos_anteriores) ->> 'hub_cliente_hk' = md5('900001')
ORDER BY a.fecha, a.id;


-- =====================================================================
-- LIMPIEZA OPCIONAL de los datos de demostración (descomentar para usar)
-- =====================================================================
-- DELETE FROM public.sat_cliente  WHERE hub_cliente_hk IN (md5('900001'), md5('900002'));
-- DELETE FROM public.hub_cliente  WHERE cliente_id IN (900001, 900002);
-- DELETE FROM public.sat_producto WHERE hub_producto_hk = md5('900001');
-- DELETE FROM public.hub_producto WHERE producto_id = 900001;
