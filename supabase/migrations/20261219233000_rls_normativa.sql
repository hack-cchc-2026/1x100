-- Águila / 1X100: Row Level Security en el catálogo normativo (esquema normativa).
-- PostgreSQL 15+ / Supabase. Requiere las migraciones *_normativa_*.sql previas.
--
-- Qué hace:
-- 1. Activa RLS en todas las tablas del esquema normativa, SIN políticas: ningún rol
--    sin BYPASSRLS (anon, authenticated, futuros roles de la API) puede leer filas.
-- 2. Las vistas *_operativa(s) pasan a security_invoker: aplican los permisos y el RLS
--    de quien consulta, no los del dueño. Siguen filtrando solo reglas validadas.
-- 3. Retira cualquier permiso de PUBLIC/anon/authenticated sobre el esquema (hoy no
--    tienen ninguno; queda explícito por si alguien expone el esquema en la API).
--
-- Quién sigue leyendo: el dueño de las tablas (o un superusuario). En Supabase es
-- postgres (dueño, BYPASSRLS), el único rol con USAGE sobre el esquema y el que usa
-- AGUILA_NORMATIVA_DSN para GET /api/v1/normativa/reglas. En Postgres local el
-- usuario que corrió las migraciones es el dueño y RLS no se le aplica.
-- No se usa FORCE ROW LEVEL SECURITY: dejaría al dueño sin filas en un Postgres
-- local cuyo dueño no tenga BYPASSRLS, y en Supabase no agrega protección
-- (postgres tiene BYPASSRLS y FORCE no lo detiene).
--
-- Si más adelante la PWA o la API de datos de Supabase deben leer reglas, agregar
-- una política explícita (por ejemplo, solo SELECT de estado = 'validada' para
-- authenticated) y el GRANT correspondiente en una migración nueva.
-- Una tabla nueva en el esquema normativa debe activar RLS en su propia migración.

BEGIN;

ALTER TABLE normativa.fuentes ENABLE ROW LEVEL SECURITY;
ALTER TABLE normativa.reglas ENABLE ROW LEVEL SECURITY;
ALTER TABLE normativa.resistencia_fuego ENABLE ROW LEVEL SECURITY;
ALTER TABLE normativa.factores_ocupacion ENABLE ROW LEVEL SECURITY;
ALTER TABLE normativa.escaleras_evacuacion ENABLE ROW LEVEL SECURITY;

ALTER VIEW normativa.reglas_operativas SET (security_invoker = true);
ALTER VIEW normativa.resistencia_fuego_operativa SET (security_invoker = true);
ALTER VIEW normativa.factores_ocupacion_operativos SET (security_invoker = true);
ALTER VIEW normativa.escaleras_evacuacion_operativas SET (security_invoker = true);

REVOKE ALL ON SCHEMA normativa FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA normativa FROM PUBLIC;

DO $$
DECLARE
    rol text;
BEGIN
    -- anon y authenticated solo existen en Supabase; en Postgres local se omiten.
    FOREACH rol IN ARRAY ARRAY['anon', 'authenticated'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = rol) THEN
            EXECUTE format('REVOKE ALL ON SCHEMA normativa FROM %I', rol);
            EXECUTE format('REVOKE ALL ON ALL TABLES IN SCHEMA normativa FROM %I', rol);
        END IF;
    END LOOP;
END
$$;

COMMIT;
