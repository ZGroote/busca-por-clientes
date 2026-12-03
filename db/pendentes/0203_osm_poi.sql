SET LOCAL lock_timeout = '1s';

CREATE TABLE public.osm_poi (
    ingestion_run_id bigint NOT NULL REFERENCES public.ingestion_run(id),
    osm_type text NOT NULL CHECK (osm_type IN ('n', 'w', 'r')),
    osm_id bigint NOT NULL CHECK (osm_id > 0),
    osm_version integer NOT NULL CHECK (osm_version > 0),
    extract_date date NOT NULL,
    geom public.geometry(Point, 4326) NOT NULL,
    name text,
    brand text,
    amenity text,
    shop text,
    craft text,
    office text,
    healthcare text,
    website text,
    contact_website text,
    url text,
    opening_hours text,
    addr jsonb NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(addr) = 'object'),
    source_sha256 text NOT NULL CHECK (source_sha256 ~ '^[0-9a-f]{64}$'),
    PRIMARY KEY (extract_date, osm_type, osm_id)
);

CREATE INDEX osm_poi_geom_gix ON public.osm_poi USING gist (geom);
CREATE INDEX osm_poi_name_trgm_idx ON public.osm_poi
    USING gin (name public.gin_trgm_ops) WHERE name IS NOT NULL;
CREATE INDEX osm_poi_website_idx ON public.osm_poi (extract_date) WHERE website IS NOT NULL
    OR contact_website IS NOT NULL OR url IS NOT NULL;

CREATE TABLE public.osm_match_result (
    ingestion_run_id bigint NOT NULL REFERENCES public.ingestion_run(id),
    extract_date date NOT NULL,
    entity_id bigint NOT NULL REFERENCES public.entity (id),
    status text NOT NULL CHECK (status IN ('provavel', 'nao_casado', 'empate', 'nao_localizado')),
    nivel text CHECK (nivel IN ('exato', 'logradouro', 'cep')),
    distancia_m double precision CHECK (distancia_m >= 0),
    score real CHECK (score BETWEEN 0 AND 1),
    osm_type text,
    osm_id bigint,
    candidatos jsonb NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(candidatos) = 'array'),
    PRIMARY KEY (extract_date, entity_id),
    FOREIGN KEY (extract_date, osm_type, osm_id)
        REFERENCES public.osm_poi (extract_date, osm_type, osm_id),
    CHECK ((status = 'provavel') = (osm_type IS NOT NULL AND osm_id IS NOT NULL)),
    CHECK ((status = 'provavel') = (nivel IS NOT NULL AND score IS NOT NULL AND distancia_m IS NOT NULL))
);

CREATE INDEX osm_match_result_status_idx ON public.osm_match_result (extract_date, status, nivel);

DO $$
DECLARE
    app_role text := regexp_replace(current_user, '_owner$', '_app');
BEGIN
    IF app_role = current_user OR NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = app_role) THEN
        RAISE EXCEPTION 'Migração exige role _owner e role _app correspondente';
    END IF;
    EXECUTE format('REVOKE ALL ON public.osm_poi, public.osm_match_result FROM %I, PUBLIC', app_role);
    EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON public.osm_poi, public.osm_match_result TO %I', app_role);
END;
$$;
