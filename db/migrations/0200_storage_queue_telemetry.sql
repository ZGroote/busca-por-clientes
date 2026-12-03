SET LOCAL lock_timeout = '1s';

CREATE EXTENSION IF NOT EXISTS unaccent WITH SCHEMA public;
CREATE EXTENSION IF NOT EXISTS pg_trgm WITH SCHEMA public;

CREATE TABLE public.storage_pack (
    id text PRIMARY KEY,
    group_name text NOT NULL,
    local_path text NOT NULL,
    remote_path text NOT NULL,
    sha256 text NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
    size bigint NOT NULL CHECK (size >= 0),
    status text NOT NULL CHECK (status IN ('pending', 'uploaded', 'verified')),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    uploaded_at timestamptz,
    verified_at timestamptz
);

CREATE TABLE public.storage_object (
    sha256 text PRIMARY KEY CHECK (sha256 ~ '^[0-9a-f]{64}$'),
    size bigint NOT NULL CHECK (size >= 0),
    group_name text NOT NULL,
    pack_id text REFERENCES public.storage_pack (id),
    location text NOT NULL CHECK (location IN ('local', 'cold', 'both')),
    reproducible boolean NOT NULL,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    verified_at timestamptz
);

CREATE TABLE public.cache_entry (
    pack_id text PRIMARY KEY,
    size bigint NOT NULL CHECK (size >= 0),
    last_accessed double precision NOT NULL
);

CREATE TABLE public.agent_task (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tipo text NOT NULL,
    alvo text NOT NULL,
    prioridade integer NOT NULL DEFAULT 0,
    estado text NOT NULL DEFAULT 'pendente' CHECK (estado IN (
        'pendente', 'disponivel', 'em_execucao', 'aguardando_dependencia', 'aguardando_recurso',
        'aguardando_avaliacao', 'aprovada', 'rejeitada', 'falhou', 'cancelada'
    )),
    idempotency_key text NOT NULL UNIQUE DEFAULT gen_random_uuid()::text
        CHECK (btrim(idempotency_key) <> ''),
    tentativas integer NOT NULL DEFAULT 0,
    limite_tentativas integer NOT NULL DEFAULT 3 CHECK (limite_tentativas > 0),
    agente text,
    lease_until timestamptz,
    resultado jsonb,
    criado_em timestamptz NOT NULL DEFAULT now(),
    atualizado_em timestamptz NOT NULL DEFAULT now(),
    iniciado_em timestamptz,
    concluido_em timestamptz,
    CHECK (tentativas BETWEEN 0 AND limite_tentativas),
    CHECK ((estado = 'em_execucao') = (lease_until IS NOT NULL)),
    CHECK (estado <> 'em_execucao' OR (agente IS NOT NULL AND btrim(agente) <> ''))
);

CREATE INDEX agent_task_claim_idx ON public.agent_task (prioridade DESC, criado_em, id)
    WHERE estado IN ('pendente', 'disponivel', 'em_execucao')
      AND tentativas < limite_tentativas;
CREATE INDEX agent_task_expired_idx ON public.agent_task (lease_until, id)
    WHERE estado = 'em_execucao' AND tentativas = limite_tentativas;

-- O worker confirma a transação do claim antes de trabalhar. Na finalização,
-- confere agente, tentativas e lease vigente para recusar o resultado de um lease antigo.
CREATE FUNCTION public.claim_next_agent_task(p_agente text, p_lease_seconds integer)
RETURNS SETOF public.agent_task
LANGUAGE plpgsql
SET search_path = pg_catalog, public
AS $$
DECLARE
    claim_time timestamptz := statement_timestamp();
    expires_at timestamptz := claim_time + make_interval(secs => p_lease_seconds);
BEGIN
    IF p_agente IS NULL OR btrim(p_agente) = '' OR p_lease_seconds IS NULL OR p_lease_seconds <= 0 THEN
        RAISE EXCEPTION 'Claim exige agente e duração de lease positiva' USING ERRCODE = '22023';
    END IF;

    WITH exhausted AS (
        SELECT task.id
        FROM public.agent_task AS task
        WHERE task.estado = 'em_execucao' AND task.lease_until <= claim_time
          AND task.tentativas = task.limite_tentativas
        ORDER BY task.lease_until, task.id
        LIMIT 1
        FOR UPDATE SKIP LOCKED
    )
    UPDATE public.agent_task AS task
    SET estado = 'falhou', lease_until = NULL, atualizado_em = claim_time,
        concluido_em = claim_time
    FROM exhausted
    WHERE task.id = exhausted.id;

    RETURN QUERY
    WITH candidate AS (
        SELECT task.id
        FROM public.agent_task AS task
        WHERE task.tentativas < task.limite_tentativas
          AND (task.estado IN ('pendente', 'disponivel')
               OR (task.estado = 'em_execucao' AND task.lease_until <= claim_time))
        ORDER BY task.prioridade DESC, task.criado_em, task.id
        LIMIT 1
        FOR UPDATE SKIP LOCKED
    )
    UPDATE public.agent_task AS task
    SET estado = 'em_execucao', agente = p_agente, lease_until = expires_at,
        tentativas = task.tentativas + 1, atualizado_em = claim_time,
        iniciado_em = COALESCE(task.iniciado_em, claim_time)
    FROM candidate
    WHERE task.id = candidate.id
    RETURNING task.*;
END;
$$;

CREATE FUNCTION public.finish_agent_task(
    p_task_id bigint, p_agente text, p_tentativas integer,
    p_estado text, p_resultado jsonb DEFAULT NULL
)
RETURNS boolean
LANGUAGE plpgsql
SET search_path = pg_catalog, public
AS $$
DECLARE
    changed boolean;
BEGIN
    IF p_estado IS NULL OR p_estado NOT IN (
        'pendente', 'disponivel', 'aguardando_dependencia', 'aguardando_recurso',
        'aguardando_avaliacao', 'aprovada', 'rejeitada', 'falhou', 'cancelada'
    ) THEN
        RAISE EXCEPTION 'Estado final invÃ¡lido para tarefa' USING ERRCODE = '22023';
    END IF;

    UPDATE public.agent_task
    SET estado = p_estado, resultado = p_resultado, lease_until = NULL,
        atualizado_em = clock_timestamp(),
        concluido_em = CASE WHEN p_estado IN ('aprovada', 'rejeitada', 'falhou', 'cancelada')
                            THEN clock_timestamp() ELSE NULL END
    WHERE id = p_task_id AND estado = 'em_execucao' AND agente = p_agente
      AND tentativas = p_tentativas AND lease_until > clock_timestamp()
      AND (p_estado NOT IN ('pendente', 'disponivel') OR tentativas < limite_tentativas);
    changed := FOUND;
    RETURN changed;
END;
$$;

CREATE TABLE public.telemetry_event (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ts timestamptz NOT NULL DEFAULT now(),
    tipo text NOT NULL,
    tarefa_id bigint REFERENCES public.agent_task (id),
    agente text,
    execucao_id text,
    tokens_entrada bigint CHECK (tokens_entrada >= 0),
    tokens_saida bigint CHECK (tokens_saida >= 0),
    cpu_ms bigint CHECK (cpu_ms >= 0),
    gpu_ms bigint CHECK (gpu_ms >= 0),
    ram_pico_bytes bigint CHECK (ram_pico_bytes >= 0),
    duracao_ms bigint CHECK (duracao_ms >= 0),
    requisicoes bigint CHECK (requisicoes >= 0),
    trafego_bytes bigint CHECK (trafego_bytes >= 0),
    dados jsonb NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(dados) = 'object')
);

CREATE INDEX telemetry_event_task_ts_idx ON public.telemetry_event (tarefa_id, ts);

DO $$
DECLARE
    app_role text := regexp_replace(current_user, '_owner$', '_app');
BEGIN
    IF app_role = current_user OR NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = app_role) THEN
        RAISE EXCEPTION 'Migração exige role _owner e role _app correspondente';
    END IF;

    EXECUTE format('REVOKE ALL ON public.storage_object, public.storage_pack, public.cache_entry,
        public.agent_task, public.telemetry_event FROM %I, PUBLIC', app_role);
    EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON public.storage_object, public.storage_pack,
        public.cache_entry, public.agent_task, public.telemetry_event TO %I', app_role);
    EXECUTE format('REVOKE ALL ON SEQUENCE public.agent_task_id_seq, public.telemetry_event_id_seq
        FROM %I, PUBLIC', app_role);
    EXECUTE format('GRANT USAGE ON SEQUENCE public.agent_task_id_seq, public.telemetry_event_id_seq
        TO %I', app_role);
    EXECUTE format('REVOKE ALL ON FUNCTION public.claim_next_agent_task(text, integer)
        FROM %I, PUBLIC', app_role);
    EXECUTE format('GRANT EXECUTE ON FUNCTION public.claim_next_agent_task(text, integer)
        TO %I', app_role);
    EXECUTE format('REVOKE ALL ON FUNCTION public.finish_agent_task(bigint, text, integer, text, jsonb)
        FROM %I, PUBLIC', app_role);
    EXECUTE format('GRANT EXECUTE ON FUNCTION public.finish_agent_task(bigint, text, integer, text, jsonb)
        TO %I', app_role);
END;
$$;

-- O índice transacional bloqueia escrita em observation durante a construção.
-- Mantenha-o por último e limite sua duração para poder reagendar após o backfill.
SET LOCAL statement_timeout = '30s';
CREATE INDEX observation_nome_trgm_idx ON public.observation
    USING gin ((valor #>> '{}') public.gin_trgm_ops)
    WHERE atributo IN ('razao_social', 'nome_fantasia') AND jsonb_typeof(valor) = 'string';
