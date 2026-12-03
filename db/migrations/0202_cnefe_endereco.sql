SET LOCAL lock_timeout = '1s';

-- Fonte: IBGE, CNEFE do Censo Demográfico 2022.
-- O SRID 4326 é o mesmo da geometria temporal. A carga transforma o ponto
-- se o SRC de origem for diferente. Número textual preserva sufixos; S/N vira NULL.
CREATE TABLE public.cnefe_endereco (
    fonte_sha256 text NOT NULL CHECK (fonte_sha256 ~ '^[0-9a-f]{64}$'),
    linha_origem integer NOT NULL CHECK (linha_origem > 0),
    cep text NOT NULL CHECK (cep ~ '^[0-9]{8}$'),
    logradouro_normalizado text NOT NULL CHECK (btrim(logradouro_normalizado) <> ''),
    numero text CHECK (btrim(numero) <> ''),
    nv_geo_coord smallint,
    cod_especie smallint,
    geom public.geometry(Point, 4326) NOT NULL,
    -- Hash do arquivo e ordinal do registro permitem recarga sem colapsar empates.
    PRIMARY KEY (fonte_sha256, linha_origem)
);

CREATE INDEX cnefe_endereco_casamento_idx ON public.cnefe_endereco
    (fonte_sha256, cep, logradouro_normalizado, numero);

DO $$
DECLARE
    app_role text := regexp_replace(current_user, '_owner$', '_app');
BEGIN
    IF app_role = current_user OR NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = app_role) THEN
        RAISE EXCEPTION 'Migração exige role _owner e role _app correspondente';
    END IF;
    EXECUTE format('REVOKE ALL ON public.cnefe_endereco FROM %I, PUBLIC', app_role);
    EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON public.cnefe_endereco TO %I', app_role);
END;
$$;
