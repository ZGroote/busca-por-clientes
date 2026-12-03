-- ADR-009 R13: estado_em calcula a confirmação em conjunto.
-- ADR-009 R12: a referência da fonte tem prioridade dentro do recorte publicado.
-- Simples/MEI: evidence_ref usa receita:opcao-desde:AAAA-MM-DD como dado do intervalo;
-- o valor falso e a data efetiva permanecem sendo a exclusão.
CREATE OR REPLACE FUNCTION public.temporal_last_confirmation(
    o public.observation, p_cutoff timestamptz, p_own bigint, p_before date, p_por_presenca boolean
)
RETURNS date
LANGUAGE sql STABLE SET search_path = pg_catalog, public
AS $$
    SELECT greatest(
        CASE WHEN p_before IS NULL OR o.referencia < p_before THEN o.referencia END,
        (SELECT max(v.verificado_em)
         FROM verification v
         WHERE v.observation_id = o.id AND v.resultado = 'confirmado'
           AND (p_before IS NULL OR v.verificado_em < p_before)
           AND temporal_visible_run(v.ingestion_run_id, p_cutoff, p_own)),
        (SELECT max(s.referencia)
         FROM (
             SELECT o.entity_id AS id
             UNION ALL
             SELECT branch.id
             FROM entity subject JOIN entity branch
               ON branch.tipo = 'estabelecimento_cadastral'
               AND left(branch.chave_natural, 8) = subject.chave_natural
             WHERE subject.id = o.entity_id AND subject.tipo = 'pessoa_juridica'
         ) eligible JOIN establishment_seen e ON e.entity_id = eligible.id
         JOIN snapshot s ON s.id = e.snapshot_id
         JOIN ingestion_run origin ON origin.id = o.ingestion_run_id
         WHERE p_por_presenca AND s.fonte = o.fonte
           AND s.cobertura <> 'lacuna' AND s.referencia >= o.referencia
           AND (p_before IS NULL OR s.referencia < p_before)
           AND temporal_visible_run(s.ingestion_run_id, p_cutoff, p_own)
           AND NOT EXISTS (
               SELECT FROM observation later
               JOIN ingestion_run publication ON publication.id = later.ingestion_run_id
               WHERE later.entity_id = o.entity_id AND later.atributo = o.atributo AND later.fonte = o.fonte
                 -- Presença confirma o que a fonte já tinha declarado naquele snapshot.
                 AND later.referencia <= s.referencia
                 AND (later.referencia, COALESCE(publication.publicado_em, 'infinity'::timestamptz),
                          later.valido_desde_max, later.id)
                     > (o.referencia, COALESCE(origin.publicado_em, 'infinity'::timestamptz),
                          o.valido_desde_max, o.id)
                 AND temporal_visible_run(later.ingestion_run_id, p_cutoff, p_own)
                 AND NOT EXISTS (
                     SELECT FROM observation c WHERE c.corrige_id = later.id
                       AND temporal_visible_run(c.ingestion_run_id, p_cutoff, p_own)
                 )
           ))
    );
$$;

CREATE OR REPLACE FUNCTION public.registrar_observacao(
    p_entity bigint, p_atributo text, p_valor jsonb, p_fonte text, p_referencia date,
    p_run bigint, p_protocolo text, p_extrator text, p_data_efetiva date DEFAULT NULL,
    p_estado text DEFAULT 'confirmado', p_precisao smallint DEFAULT NULL,
    p_evidence_sha256 text DEFAULT NULL, p_evidence_ref text DEFAULT NULL,
    p_corrige_id bigint DEFAULT NULL, p_valor_geom public.geometry DEFAULT NULL,
    p_valor_entity_id bigint DEFAULT NULL, p_ausencia text DEFAULT NULL,
    p_origem_observation_id bigint DEFAULT NULL
)
RETURNS TABLE (observation_id bigint, verification_id bigint)
LANGUAGE plpgsql SET search_path = pg_catalog, public
AS $$
DECLARE
    existente observation%ROWTYPE;
    vigente observation%ROWTYPE;
    inferior date;
    superior date := COALESCE(p_data_efetiva, p_referencia);
    efetiva boolean := p_data_efetiva IS NOT NULL;
    corte timestamptz;
    por_presenca boolean := false;
BEGIN
    -- O importador processa snapshots por referência crescente.
    PERFORM pg_advisory_xact_lock(hashtextextended(jsonb_build_array(p_entity, p_atributo, p_fonte)::text, 0));
    PERFORM temporal_require_open_run(p_run);
    corte := clock_timestamp();

    IF p_atributo IN ('cnaes_secundarios', 'marcas') AND jsonb_typeof(p_valor) = 'array' THEN
        p_valor := temporal_canonical_set(p_valor);
    END IF;

    IF p_corrige_id IS NOT NULL THEN
        SELECT o.* INTO STRICT vigente FROM observation o
        WHERE o.id = p_corrige_id AND o.entity_id = p_entity AND o.atributo = p_atributo
          AND temporal_visible_run(o.ingestion_run_id, corte, p_run);
        IF NOT efetiva THEN
            inferior := vigente.valido_desde_min;
            superior := vigente.valido_desde_max;
            efetiva := vigente.data_efetiva_conhecida;
        END IF;
    END IF;

    SELECT o.* INTO existente FROM observation o
    WHERE o.ingestion_run_id = p_run AND o.entity_id = p_entity AND o.atributo = p_atributo AND o.fonte = p_fonte;
    IF FOUND THEN
        IF ROW(existente.valor, existente.valor_geom, existente.valor_entity_id, existente.ausencia,
               existente.referencia, existente.valido_desde_max, existente.data_efetiva_conhecida,
               existente.estado, existente.precisao, existente.protocolo_versao, existente.extrator_versao,
               existente.evidence_sha256, existente.evidence_ref, existente.corrige_id,
               existente.origem_observation_id)
           IS DISTINCT FROM
           ROW(p_valor, p_valor_geom, p_valor_entity_id, p_ausencia, p_referencia, superior, efetiva,
               p_estado, p_precisao, p_protocolo, p_extrator, p_evidence_sha256, p_evidence_ref,
               p_corrige_id, p_origem_observation_id) THEN
            RAISE EXCEPTION 'Conteúdo divergente para a mesma chave no lote %', p_run USING ERRCODE = '23505';
        END IF;
        RETURN NEXT;
        RETURN;
    END IF;

    SELECT COALESCE((r.regras->'verificacao'->'por_presenca') ? p_fonte, false)
    INTO por_presenca
    FROM resolution_config r ORDER BY r.carregado_em DESC, r.versao DESC LIMIT 1;

    IF p_corrige_id IS NULL THEN
        -- Deduplicação compara a última declaração, inclusive se a vigência for futura.
        SELECT o.* INTO vigente FROM observation o
        JOIN ingestion_run publication ON publication.id = o.ingestion_run_id
        WHERE o.entity_id = p_entity AND o.atributo = p_atributo AND o.fonte = p_fonte
          AND temporal_visible_run(o.ingestion_run_id, corte, p_run)
          AND NOT EXISTS (
              SELECT FROM observation c WHERE c.corrige_id = o.id
                AND temporal_visible_run(c.ingestion_run_id, corte, p_run)
          )
        ORDER BY o.referencia DESC, publication.publicado_em DESC NULLS FIRST,
                 o.valido_desde_max DESC, o.id DESC LIMIT 1;

        IF vigente.id IS NOT NULL
           AND ROW(vigente.valor, vigente.valor_geom, vigente.valor_entity_id, vigente.ausencia,
                   vigente.estado, vigente.precisao)
               IS NOT DISTINCT FROM ROW(p_valor, p_valor_geom, p_valor_entity_id, p_ausencia,
                                        p_estado, p_precisao)
           AND (NOT efetiva OR (vigente.data_efetiva_conhecida AND p_data_efetiva = vigente.valido_desde_max))
           AND (p_fonte <> 'receita_cnpj' OR p_atributo NOT IN ('opcao_simples', 'opcao_mei') OR
               (CASE WHEN vigente.evidence_ref LIKE 'receita:opcao-desde:%' THEN vigente.evidence_ref END)
               IS NOT DISTINCT FROM
               (CASE WHEN p_evidence_ref LIKE 'receita:opcao-desde:%' THEN p_evidence_ref END)) THEN
            IF NOT COALESCE(por_presenca, false) AND p_referencia <> vigente.referencia THEN
                INSERT INTO verification AS v (
                    observation_id, verificado_em, fonte, protocolo_versao, resultado, evidence_ref, ingestion_run_id
                ) VALUES (vigente.id, p_referencia, p_fonte, p_protocolo, 'confirmado', p_evidence_ref, p_run)
                ON CONFLICT ON CONSTRAINT verification_natural_key DO NOTHING
                RETURNING v.id INTO verification_id;
            END IF;
            RETURN NEXT;
            RETURN;
        END IF;

        IF NOT efetiva AND vigente.id IS NOT NULL THEN
            inferior := temporal_last_confirmation(vigente, corte, p_run, p_referencia, por_presenca);
        END IF;
    END IF;
    IF p_data_efetiva IS NOT NULL THEN
        inferior := p_data_efetiva;
    END IF;

    INSERT INTO observation AS o (
        entity_id, atributo, valor, valor_geom, valor_entity_id, ausencia, origem_observation_id,
        fonte, referencia, valido_desde_min, valido_desde_max, data_efetiva_conhecida,
        ingestion_run_id, evidence_sha256, evidence_ref, estado, precisao,
        protocolo_versao, extrator_versao, corrige_id
    ) VALUES (
        p_entity, p_atributo, p_valor, p_valor_geom, p_valor_entity_id, p_ausencia, p_origem_observation_id,
        p_fonte, p_referencia, inferior, superior, efetiva,
        p_run, p_evidence_sha256, p_evidence_ref, p_estado, p_precisao,
        p_protocolo, p_extrator, p_corrige_id
    )
    RETURNING o.id INTO observation_id;
    RETURN NEXT;
END;
$$;

CREATE FUNCTION public.temporal_inicio_intervalo(o public.observation)
RETURNS date
LANGUAGE sql STABLE STRICT SET search_path = pg_catalog, public
AS $$
    SELECT CASE WHEN o.fonte = 'receita_cnpj' AND o.atributo IN ('opcao_simples', 'opcao_mei')
                      AND o.valor = 'false'::jsonb AND o.data_efetiva_conhecida
                      AND o.evidence_ref ~ '^receita:opcao-desde:[0-9]{4}-[0-9]{2}-[0-9]{2}$'
                      AND pg_input_is_valid(right(o.evidence_ref, 10), 'date')
                THEN right(o.evidence_ref, 10)::date END;
$$;

CREATE FUNCTION public.estado_em(
    p_data date, p_conhecido_ate timestamptz, p_regra_versao text,
    p_entidades bigint[], p_atributos text[] DEFAULT NULL
)
RETURNS TABLE (
    entity_id bigint, atributo text, valor jsonb, ausencia text, observation_id bigint, fonte text,
    estado text, incerto boolean, candidatos jsonb, conflito boolean, motivo text,
    valido_desde_min date, valido_desde_max date, ultima_confirmacao date, regra_versao text
)
LANGUAGE plpgsql STABLE SET search_path = pg_catalog, public
SET plan_cache_mode = force_custom_plan
-- shortcut: evita loops quadráticos em per_source e conflicts com cardinalidade subestimada nas CTEs; rever se o plano corrigir a estimativa.
SET enable_nestloop = off
AS $$
DECLARE
    cfg resolution_config%ROWTYPE;
BEGIN
    SELECT r.* INTO cfg FROM resolution_config r
    WHERE CASE WHEN p_regra_versao IS NOT NULL THEN r.versao = p_regra_versao
               ELSE r.carregado_em <= p_conhecido_ate END
    ORDER BY r.carregado_em DESC, r.versao DESC LIMIT 1;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Configuração de resolução indisponível: %', COALESCE(p_regra_versao, 'vigente');
    END IF;

    RETURN QUERY
    WITH visible AS MATERIALIZED (
        SELECT o AS obs, o.id, o.corrige_id, r.publicado_em
        FROM observation o JOIN ingestion_run r ON r.id = o.ingestion_run_id
        WHERE r.estado = 'concluida' AND r.publicado_em <= p_conhecido_ate
          AND (p_entidades IS NULL OR o.entity_id = ANY(p_entidades))
          AND (p_atributos IS NULL OR o.atributo = ANY(p_atributos))
    ), applicable AS (
        SELECT o.entity_id, o.atributo, o.fonte, o.ausencia, o.id, o.estado,
            o.referencia, v.publicado_em, o.valido_desde_max AS sort_effective,
            CASE WHEN phase.active THEN option_period.start_date ELSE o.valido_desde_min END AS valido_desde_min,
            CASE WHEN phase.active THEN option_period.start_date ELSE o.valido_desde_max END AS valido_desde_max,
            phase.active OR o.valido_desde_max <= p_data AS certain,
            CASE WHEN phase.active THEN 'true'::jsonb
                 ELSE COALESCE(o.valor, ST_AsGeoJSON(o.valor_geom)::jsonb,
                      CASE WHEN o.valor_entity_id IS NOT NULL THEN jsonb_build_object('entity_id', o.valor_entity_id) END)
            END AS rendered
        FROM visible v
        CROSS JOIN LATERAL (SELECT (v.obs).*) o
        CROSS JOIN LATERAL (
            SELECT CASE WHEN o.fonte = 'receita_cnpj' AND o.atributo IN ('opcao_simples', 'opcao_mei')
                        THEN temporal_inicio_intervalo(v.obs) END AS start_date
        ) option_period
        CROSS JOIN LATERAL (
            SELECT COALESCE(option_period.start_date <= p_data AND p_data < o.valido_desde_max, false) AS active
        ) phase
        WHERE NOT EXISTS (SELECT FROM visible c WHERE c.corrige_id = v.id)
          AND (phase.active OR o.valido_desde_max <= p_data OR o.valido_desde_min < p_data)
    ), paired AS (
        SELECT a.*, row_number() OVER w AS source_rank,
            lead(a.id) OVER w AS prior_id, lead(a.rendered) OVER w AS prior_rendered,
            lead(a.ausencia) OVER w AS prior_absence
        FROM applicable a
        WINDOW w AS (PARTITION BY a.entity_id, a.atributo, a.fonte
                     ORDER BY a.referencia DESC, a.publicado_em DESC, a.sort_effective DESC, a.id DESC)
    ), live AS (
        SELECT v.id, (v.obs).entity_id AS entity_id, (v.obs).atributo AS atributo, (v.obs).fonte AS fonte,
            (v.obs).referencia AS referencia, v.publicado_em, (v.obs).valido_desde_max AS upper_date
        FROM visible v WHERE NOT EXISTS (SELECT FROM visible c WHERE c.corrige_id = v.id)
    ), blocked AS (
        -- A primeira referência posterior encerra a confirmação por presença.
        SELECT l.id, min(l.referencia) OVER (
            PARTITION BY l.entity_id, l.atributo, l.fonte
            ORDER BY l.referencia DESC, l.publicado_em DESC, l.upper_date DESC, l.id DESC
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS block
        FROM live l
    ), heads AS (
        SELECT p.id, p.entity_id, p.fonte, p.referencia, b.block
        FROM paired p JOIN blocked b ON b.id = p.id
        WHERE p.source_rank = 1
    ), seen_raw AS (
        SELECT e.entity_id, s.fonte, s.referencia
        FROM snapshot s JOIN ingestion_run r ON r.id = s.ingestion_run_id
        JOIN establishment_seen e ON e.snapshot_id = s.id
        WHERE s.cobertura <> 'lacuna' AND r.estado = 'concluida' AND r.publicado_em <= p_conhecido_ate
            AND (cfg.regras->'verificacao'->'por_presenca') ? s.fonte
    ), seen AS (
        SELECT x.entity_id, x.fonte, x.referencia FROM seen_raw x
        WHERE p_entidades IS NULL OR x.entity_id = ANY(p_entidades)
        UNION ALL
        SELECT company.id, x.fonte, x.referencia
        FROM seen_raw x JOIN entity branch ON branch.id = x.entity_id AND branch.tipo = 'estabelecimento_cadastral'
        JOIN entity company ON company.tipo = 'pessoa_juridica'
            AND company.chave_natural = left(branch.chave_natural, 8)
        WHERE p_entidades IS NULL OR company.id = ANY(p_entidades)
    ), last_seen AS (
        SELECT x.entity_id, x.fonte, max(x.referencia) AS referencia
        FROM seen x GROUP BY x.entity_id, x.fonte
    ), presence AS (
        SELECT h.id, l.referencia FROM heads h JOIN last_seen l USING (entity_id, fonte)
        WHERE h.block IS NULL AND l.referencia >= h.referencia
        UNION ALL
        SELECT h.id, max(x.referencia) FROM heads h JOIN seen x USING (entity_id, fonte)
        WHERE h.block IS NOT NULL AND x.referencia >= h.referencia AND x.referencia < h.block
        GROUP BY h.id
    ), verified AS (
        SELECT v.observation_id AS id, max(v.verificado_em) AS referencia
        FROM heads h JOIN verification v ON v.observation_id = h.id
        JOIN ingestion_run r ON r.id = v.ingestion_run_id
        WHERE v.resultado = 'confirmado' AND r.estado = 'concluida' AND r.publicado_em <= p_conhecido_ate
        GROUP BY v.observation_id
    ), confirmation AS (
        SELECT h.id, greatest(h.referencia, v.referencia, p.referencia) AS confirmed
        FROM heads h LEFT JOIN verified v ON v.id = h.id LEFT JOIN presence p ON p.id = h.id
    ), per_source AS (
        SELECT k.entity_id, k.atributo, k.fonte,
            CASE WHEN k.certain THEN k.rendered END AS rendered,
            CASE WHEN k.certain THEN k.ausencia END AS result_absence,
            CASE WHEN k.certain THEN k.id END AS result_id,
            k.estado AS source_state,
            k.estado IN ('nao_localizado', 'nao_verificado') AS weak_state,
            NOT k.certain AS uncertain,
            k.valido_desde_min AS lower_date,
            k.valido_desde_max AS upper_date,
            CASE WHEN NOT k.certain THEN jsonb_build_array(
                jsonb_build_object(
                    'valor', k.prior_rendered,
                    'ausencia', CASE WHEN k.prior_id IS NULL THEN 'desconhecido' ELSE k.prior_absence END,
                    'observation_id', k.prior_id, 'fonte', k.fonte
                ),
                jsonb_build_object('valor', k.rendered, 'ausencia', k.ausencia, 'observation_id', k.id, 'fonte', k.fonte)
            ) END AS options,
            conf.confirmed,
            COALESCE((
                SELECT a.pos FROM jsonb_array_elements_text(COALESCE(
                    cfg.regras->'autoridade'->k.atributo, cfg.regras->'autoridade'->'default', '[]'::jsonb
                )) WITH ORDINALITY AS a(source, pos)
                WHERE a.source = k.fonte ORDER BY a.pos LIMIT 1
            ), 9223372036854775807) AS authority
        FROM paired k JOIN confirmation conf ON conf.id = k.id
        WHERE k.source_rank = 1
    ), conflicts AS (
        SELECT s.entity_id, s.atributo, count(DISTINCT s.fonte) > 1 AND
            count(DISTINCT jsonb_build_array(v.item->'valor', v.item->'ausencia')) > 1 AS conflict
        FROM per_source s
        CROSS JOIN LATERAL jsonb_array_elements(COALESCE(s.options, jsonb_build_array(
            jsonb_build_object('valor', s.rendered, 'ausencia', s.result_absence)
        ))) AS v(item)
        WHERE NOT s.weak_state
        GROUP BY s.entity_id, s.atributo
    ), ranked AS (
        SELECT s.*, row_number() OVER w AS place, lead(s.weak_state) OVER w AS next_state,
            lead(s.authority) OVER w AS next_authority
        FROM per_source s
        WINDOW w AS (PARTITION BY s.entity_id, s.atributo ORDER BY s.weak_state, s.authority, s.fonte COLLATE "C")
    )
    SELECT r.entity_id, r.atributo, r.rendered, r.result_absence, r.result_id, r.fonte,
        CASE WHEN p_conhecido_ate::date - r.confirmed > COALESCE(
                    (cfg.freshness->'prazo_dias'->>r.atributo)::integer,
                    (cfg.freshness->'prazo_dias'->>'default')::integer
                ) THEN 'desatualizado' ELSE r.source_state END,
        r.uncertain, r.options, COALESCE(c.conflict, false),
        CASE WHEN r.next_state IS NULL THEN 'fonte_unica'
             WHEN r.weak_state <> r.next_state THEN 'estado'
             WHEN r.authority <> r.next_authority THEN 'precedencia'
             ELSE 'ordem_estavel' END,
        r.lower_date, r.upper_date, r.confirmed, cfg.versao
    FROM ranked r LEFT JOIN conflicts c ON (c.entity_id, c.atributo) = (r.entity_id, r.atributo)
    WHERE r.place = 1;
END;
$$;

CREATE OR REPLACE FUNCTION public.estado_em(
    p_data date, p_conhecido_ate timestamptz DEFAULT now(), p_regra_versao text DEFAULT NULL
)
RETURNS TABLE (
    entity_id bigint, atributo text, valor jsonb, ausencia text, observation_id bigint, fonte text,
    estado text, incerto boolean, candidatos jsonb, conflito boolean, motivo text,
    valido_desde_min date, valido_desde_max date, ultima_confirmacao date, regra_versao text
)
LANGUAGE sql STABLE SET search_path = pg_catalog, public
AS $$ SELECT * FROM estado_em(p_data, p_conhecido_ate, p_regra_versao, NULL, NULL); $$;
