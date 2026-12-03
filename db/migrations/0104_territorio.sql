SET LOCAL lock_timeout = '1s';

-- Fonte: IBGE, Malha de Setores Censitários e Divisões Intramunicipais (Censo Demográfico 2022).
-- O SRID 4326 é o mesmo do atributo temporal geo (F1-08). A carga transforma
-- geometrias de SIRGAS 2000 (4674) para 4326 via ST_Transform.

CREATE TABLE public.territorio_setor (
    fonte_sha256 text NOT NULL CHECK (fonte_sha256 ~ '^[0-9a-f]{64}$'),
    cd_setor text NOT NULL CHECK (btrim(cd_setor) <> ''),
    cd_bairro text CHECK (cd_bairro IS NULL OR btrim(cd_bairro) <> ''),
    geom public.geometry(MultiPolygon, 4326) NOT NULL,
    PRIMARY KEY (fonte_sha256, cd_setor)
);

CREATE TABLE public.territorio_bairro (
    fonte_sha256 text NOT NULL CHECK (fonte_sha256 ~ '^[0-9a-f]{64}$'),
    cd_bairro text NOT NULL CHECK (btrim(cd_bairro) <> ''),
    nome text NOT NULL CHECK (btrim(nome) <> ''),
    nome_normalizado text NOT NULL CHECK (btrim(nome_normalizado) <> ''),
    geom public.geometry(MultiPolygon, 4326) NOT NULL,
    PRIMARY KEY (fonte_sha256, cd_bairro)
);

CREATE INDEX territorio_setor_geom_gix ON public.territorio_setor USING GIST (geom);
CREATE INDEX territorio_bairro_geom_gix ON public.territorio_bairro USING GIST (geom);
CREATE INDEX territorio_bairro_nome_idx ON public.territorio_bairro (fonte_sha256, nome_normalizado);

DO $$
DECLARE
    app_role text := regexp_replace(current_user, '_owner$', '_app');
BEGIN
    IF app_role = current_user OR NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = app_role) THEN
        RAISE EXCEPTION 'Migração exige role _owner e role _app correspondente';
    END IF;
    EXECUTE format('REVOKE ALL ON public.territorio_setor, public.territorio_bairro FROM %I, PUBLIC', app_role);
    EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON public.territorio_setor, public.territorio_bairro TO %I', app_role);
END;
$$;
