SET LOCAL search_path = public, pg_catalog;

CREATE TABLE public.ingestion_run (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    fonte text NOT NULL,
    url text NOT NULL,
    coletado_em timestamptz NOT NULL DEFAULT transaction_timestamp(),
    metodo text NOT NULL,
    sha256_origem text,
    bytes bigint CHECK (bytes >= 0),
    versao_codigo text NOT NULL,
    versao_schema text NOT NULL,
    estado text NOT NULL DEFAULT 'em_andamento'
        CHECK (estado IN ('em_andamento', 'concluida', 'falhou')),
    erro text,
    publicado_em timestamptz
);

CREATE TABLE public.entity (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tipo text NOT NULL,
    chave_natural text,
    criado_em timestamptz NOT NULL DEFAULT transaction_timestamp(),
    UNIQUE (tipo, chave_natural),
    CHECK (CASE tipo
        WHEN 'pessoa_juridica' THEN chave_natural IS NOT NULL AND chave_natural ~ '^[0-9A-Z]{8}$'
        WHEN 'estabelecimento_cadastral' THEN chave_natural IS NOT NULL AND chave_natural ~ '^[0-9A-Z]{12}[0-9]{2}$'
        WHEN 'unidade_fisica' THEN chave_natural IS NULL
        WHEN 'marca' THEN true
        WHEN 'grupo_empresarial' THEN true
        ELSE false
    END)
);

CREATE INDEX entity_establishment_cnpj_base_idx ON public.entity (left(chave_natural, 8))
    WHERE tipo = 'estabelecimento_cadastral';

CREATE FUNCTION public.temporal_canonical_set(p_valor jsonb)
RETURNS jsonb
LANGUAGE sql IMMUTABLE STRICT SET search_path = pg_catalog, public
AS $$
    SELECT COALESCE(jsonb_agg(items.item ORDER BY (items.item #>> '{}') COLLATE "C", items.item), '[]')
    FROM (SELECT DISTINCT item FROM jsonb_array_elements(p_valor) AS element(item)) items;
$$;

CREATE TABLE public.observation (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    entity_id bigint NOT NULL REFERENCES public.entity,
    atributo text NOT NULL,
    valor jsonb CHECK (valor <> 'null'::jsonb),
    valor_geom public.geometry(Point, 4326),
    valor_entity_id bigint REFERENCES public.entity,
    ausencia text CHECK (ausencia IN (
        'desconhecido', 'nao_informado', 'nao_aplicavel', 'removido', 'inexistente'
    )),
    origem_observation_id bigint REFERENCES public.observation,
    fonte text NOT NULL,
    referencia date NOT NULL,
    valido_desde_min date,
    valido_desde_max date NOT NULL,
    data_efetiva_conhecida boolean NOT NULL,
    registrado_em timestamptz NOT NULL,
    ingestion_run_id bigint NOT NULL REFERENCES public.ingestion_run,
    evidence_sha256 text,
    evidence_ref text,
    estado text NOT NULL DEFAULT 'confirmado' CHECK (estado IN (
        'confirmado', 'provavel', 'nao_localizado', 'nao_verificado',
        'conflitante', 'desatualizado', 'nao_aplicavel'
    )),
    precisao smallint,
    protocolo_versao text NOT NULL,
    extrator_versao text NOT NULL,
    corrige_id bigint CHECK (corrige_id <> id),
    CHECK (valido_desde_min <= valido_desde_max),
    CHECK (NOT data_efetiva_conhecida OR valido_desde_min IS NOT DISTINCT FROM valido_desde_max),
    CHECK (num_nonnulls(valor, valor_geom, valor_entity_id, ausencia) = 1),
    CHECK (ausencia IS NOT NULL OR CASE
        WHEN atributo = 'geo' THEN valor_geom IS NOT NULL
        WHEN left(atributo, 4) = 'rel_' THEN valor_entity_id IS NOT NULL
        WHEN atributo = 'endereco' THEN COALESCE(jsonb_typeof(valor) = 'object'
            AND valor ?& ARRAY['logradouro', 'numero', 'bairro', 'cep', 'municipio', 'uf'], false)
        WHEN atributo IN ('cnaes_secundarios', 'marcas') THEN CASE
            WHEN jsonb_typeof(valor) = 'array' THEN valor = public.temporal_canonical_set(valor)
            ELSE false END
        ELSE valor IS NOT NULL
    END),
    CHECK (origem_observation_id IS NULL OR atributo = 'geo'),
    UNIQUE (ingestion_run_id, entity_id, atributo, fonte),
    UNIQUE (id, entity_id, atributo),
    FOREIGN KEY (corrige_id, entity_id, atributo) REFERENCES public.observation (id, entity_id, atributo)
);

CREATE INDEX observation_vigencia_idx ON public.observation
    (entity_id, atributo, fonte, valido_desde_max DESC, registrado_em DESC, id DESC);
CREATE INDEX observation_correcao_idx ON public.observation (corrige_id, registrado_em)
    WHERE corrige_id IS NOT NULL;

CREATE TABLE public.verification (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    observation_id bigint NOT NULL REFERENCES public.observation,
    verificado_em date NOT NULL,
    registrado_em timestamptz NOT NULL,
    fonte text NOT NULL,
    protocolo_versao text NOT NULL,
    resultado text NOT NULL CHECK (resultado IN ('confirmado', 'divergente', 'nao_localizado', 'falha')),
    evidence_ref text,
    ingestion_run_id bigint NOT NULL REFERENCES public.ingestion_run,
    CONSTRAINT verification_natural_key UNIQUE (
        observation_id, verificado_em, fonte, protocolo_versao, resultado, ingestion_run_id
    )
);

CREATE TABLE public.snapshot (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    fonte text NOT NULL,
    referencia date NOT NULL,
    layout_versao text,
    manifesto_sha256 text,
    obtido_em timestamptz,
    cobertura text NOT NULL CHECK (cobertura IN ('completa', 'parcial', 'lacuna')),
    ingestion_run_id bigint NOT NULL REFERENCES public.ingestion_run,
    CHECK (cobertura = 'lacuna' OR
           (layout_versao IS NOT NULL AND manifesto_sha256 IS NOT NULL AND obtido_em IS NOT NULL))
);

CREATE UNIQUE INDEX snapshot_real_idx ON public.snapshot (ingestion_run_id, fonte, referencia)
    WHERE cobertura <> 'lacuna';
CREATE INDEX snapshot_referencia_idx ON public.snapshot (fonte, referencia);

CREATE TABLE public.published_snapshot (
    fonte text NOT NULL,
    referencia date NOT NULL,
    snapshot_id bigint NOT NULL UNIQUE REFERENCES public.snapshot ON DELETE CASCADE,
    PRIMARY KEY (fonte, referencia)
);

CREATE TABLE public.establishment_seen (
    entity_id bigint NOT NULL REFERENCES public.entity,
    snapshot_id bigint NOT NULL REFERENCES public.snapshot,
    PRIMARY KEY (entity_id, snapshot_id)
);

CREATE TABLE public.resolution_config (
    versao text PRIMARY KEY,
    regras jsonb NOT NULL,
    freshness jsonb NOT NULL,
    carregado_em timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE public.consolidated_attribute (
    entity_id bigint NOT NULL REFERENCES public.entity,
    atributo text NOT NULL,
    valor jsonb,
    observation_id_escolhida bigint,
    regra_versao text NOT NULL REFERENCES public.resolution_config,
    motivo text NOT NULL,
    conflito boolean NOT NULL,
    calculado_em timestamptz NOT NULL,
    PRIMARY KEY (entity_id, atributo),
    FOREIGN KEY (observation_id_escolhida, entity_id, atributo)
        REFERENCES public.observation (id, entity_id, atributo) ON DELETE CASCADE
);

CREATE TABLE public.admin_authorization (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    categoria text NOT NULL CHECK (categoria IN ('privacidade', 'seguranca', 'retencao', 'restauracao', 'migracao')),
    motivo text NOT NULL CHECK (motivo ~ '[^[:space:]]'),
    autorizado_por text NOT NULL CHECK (autorizado_por ~ '[^[:space:]]'),
    escopo text NOT NULL,
    expira_em timestamptz NOT NULL,
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE public.admin_audit (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    quem text NOT NULL,
    quando timestamptz NOT NULL,
    authorization_id bigint NOT NULL REFERENCES public.admin_authorization,
    motivo text NOT NULL,
    autorizado_por text NOT NULL,
    tabela text NOT NULL,
    ids text NOT NULL,
    acao text NOT NULL,
    antes jsonb,
    antes_sha256 text NOT NULL
);
