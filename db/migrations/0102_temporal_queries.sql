CREATE FUNCTION public.temporal_analyze_publication()
RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
AS $$
BEGIN
    ANALYZE public.entity, public.observation, public.verification, public.snapshot,
            public.establishment_seen, public.ingestion_run;
END;
$$;

DO $$
DECLARE
    app_role text := regexp_replace(current_user, '_owner$', '_app');
BEGIN
    IF app_role = current_user OR NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = app_role) THEN
        RAISE EXCEPTION 'Migração exige role _owner e role _app correspondente';
    END IF;
    REVOKE ALL ON FUNCTION public.temporal_analyze_publication() FROM PUBLIC;
    EXECUTE format('GRANT EXECUTE ON FUNCTION public.temporal_analyze_publication() TO %I', app_role);
END;
$$;

CREATE FUNCTION public.publicar_lote(p_run bigint)
RETURNS void
LANGUAGE plpgsql SET search_path = pg_catalog, public
AS $$
BEGIN
    PERFORM FROM ingestion_run
    WHERE id = p_run AND estado = 'em_andamento' AND publicado_em IS NULL
    FOR NO KEY UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Lote % inexistente ou fechado para publicação', p_run USING ERRCODE = '23514';
    END IF;
    PERFORM temporal_analyze_publication();
    UPDATE ingestion_run SET estado = 'concluida' WHERE id = p_run;
END;
$$;

CREATE FUNCTION public.temporal_visible_run(p_run bigint, p_cutoff timestamptz, p_own bigint DEFAULT NULL)
RETURNS boolean
LANGUAGE sql STABLE SET search_path = pg_catalog, public
AS $$
    SELECT p_run IS NOT DISTINCT FROM p_own OR EXISTS (
        SELECT FROM ingestion_run r
        WHERE r.id = p_run AND r.estado = 'concluida' AND r.publicado_em <= p_cutoff
    );
$$;

CREATE FUNCTION public.temporal_last_confirmation(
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
         WHERE p_por_presenca AND s.fonte = o.fonte
           AND s.cobertura <> 'lacuna' AND s.referencia >= o.valido_desde_max
           AND (p_before IS NULL OR s.referencia < p_before)
           AND temporal_visible_run(s.ingestion_run_id, p_cutoff, p_own)
           AND NOT EXISTS (
               SELECT FROM observation later
               WHERE later.entity_id = o.entity_id AND later.atributo = o.atributo AND later.fonte = o.fonte
                 AND (later.valido_desde_max, later.id) > (o.valido_desde_max, o.id)
                 AND later.valido_desde_max <= s.referencia
                 AND temporal_visible_run(later.ingestion_run_id, p_cutoff, p_own)
                 AND NOT EXISTS (
                     SELECT FROM observation c WHERE c.corrige_id = later.id
                       AND temporal_visible_run(c.ingestion_run_id, p_cutoff, p_own)
                 )
           ))
    );
$$;

CREATE FUNCTION public.registrar_observacao(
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
        SELECT o.* INTO vigente FROM observation o
        WHERE o.entity_id = p_entity AND o.atributo = p_atributo AND o.fonte = p_fonte
          AND o.valido_desde_max <= p_referencia
          AND temporal_visible_run(o.ingestion_run_id, corte, p_run)
          AND NOT EXISTS (
              SELECT FROM observation c WHERE c.corrige_id = o.id
                AND temporal_visible_run(c.ingestion_run_id, corte, p_run)
          )
        ORDER BY o.valido_desde_max DESC, o.id DESC LIMIT 1;

        IF vigente.id IS NOT NULL
           AND ROW(vigente.valor, vigente.valor_geom, vigente.valor_entity_id, vigente.ausencia,
                   vigente.estado, vigente.precisao)
               IS NOT DISTINCT FROM ROW(p_valor, p_valor_geom, p_valor_entity_id, p_ausencia,
                                        p_estado, p_precisao)
           AND (NOT efetiva OR (vigente.data_efetiva_conhecida AND p_data_efetiva = vigente.valido_desde_max)) THEN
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

CREATE FUNCTION public.estado_em(
    p_data date, p_conhecido_ate timestamptz DEFAULT now(), p_regra_versao text DEFAULT NULL
)
RETURNS TABLE (
    entity_id bigint, atributo text, valor jsonb, ausencia text, observation_id bigint, fonte text,
    estado text, incerto boolean, candidatos jsonb, conflito boolean, motivo text,
    valido_desde_min date, valido_desde_max date, ultima_confirmacao date, regra_versao text
)
LANGUAGE plpgsql STABLE SET search_path = pg_catalog, public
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
        SELECT o.* FROM observation o JOIN ingestion_run r ON r.id = o.ingestion_run_id
        WHERE r.estado = 'concluida' AND r.publicado_em <= p_conhecido_ate
    ), applicable AS (
        SELECT ROW(o.*)::observation AS obs, o.entity_id, o.atributo, o.fonte, o.ausencia, o.id, o.estado,
            o.valido_desde_min, o.valido_desde_max, o.valido_desde_max <= p_data AS certain,
            COALESCE(o.valor, ST_AsGeoJSON(o.valor_geom)::jsonb,
                     CASE WHEN o.valor_entity_id IS NOT NULL THEN jsonb_build_object('entity_id', o.valor_entity_id) END)
                AS rendered
        FROM visible o
        WHERE NOT EXISTS (SELECT FROM visible c WHERE c.corrige_id = o.id)
          AND (o.valido_desde_max <= p_data OR o.valido_desde_min < p_data)
    ), per_kind AS (
        SELECT DISTINCT ON (a.entity_id, a.atributo, a.fonte, a.certain) a.*
        FROM applicable a
        ORDER BY a.entity_id, a.atributo, a.fonte, a.certain,
                 CASE WHEN a.certain THEN a.valido_desde_max END DESC,
                 CASE WHEN NOT a.certain THEN a.valido_desde_max END, a.id DESC
    ), paired AS (
        SELECT p.*, row_number() OVER w AS kind_rank, lead(p.id) OVER w AS next_id
        FROM per_kind p
        WINDOW w AS (PARTITION BY p.entity_id, p.atributo, p.fonte ORDER BY p.certain DESC)
    ), per_source AS (
        SELECT k.entity_id, k.atributo, k.fonte,
            CASE WHEN f.id IS NULL THEN k.rendered END AS rendered,
            CASE WHEN f.id IS NULL THEN k.ausencia END AS result_absence,
            CASE WHEN f.id IS NULL THEN k.id END AS result_id,
            k.estado AS source_state,
            k.estado IN ('nao_localizado', 'nao_verificado') AS weak_state,
            f.id IS NOT NULL AS uncertain,
            COALESCE(f.valido_desde_min, k.valido_desde_min) AS lower_date,
            COALESCE(f.valido_desde_max, k.valido_desde_max) AS upper_date,
            CASE WHEN f.id IS NOT NULL THEN jsonb_build_array(
                jsonb_build_object(
                    'valor', CASE WHEN k.certain THEN k.rendered END,
                    'ausencia', CASE WHEN k.certain THEN k.ausencia ELSE 'desconhecido' END,
                    'observation_id', CASE WHEN k.certain THEN k.id END, 'fonte', k.fonte
                ),
                jsonb_build_object('valor', f.rendered, 'ausencia', f.ausencia, 'observation_id', f.id, 'fonte', f.fonte)
            ) END AS options,
            temporal_last_confirmation(k.obs, p_conhecido_ate, NULL, NULL,
                (cfg.regras->'verificacao'->'por_presenca') ? k.fonte) AS confirmed,
            COALESCE((
                SELECT a.pos FROM jsonb_array_elements_text(COALESCE(
                    cfg.regras->'autoridade'->k.atributo, cfg.regras->'autoridade'->'default', '[]'::jsonb
                )) WITH ORDINALITY AS a(source, pos)
                WHERE a.source = k.fonte ORDER BY a.pos LIMIT 1
            ), 9223372036854775807) AS authority
        FROM paired k
        LEFT JOIN per_kind f ON f.id = CASE WHEN k.certain THEN k.next_id ELSE k.id END
        WHERE k.kind_rank = 1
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

CREATE FUNCTION public.estado_retrospectivo(p_data date)
RETURNS TABLE (
    entity_id bigint, atributo text, valor jsonb, ausencia text, observation_id bigint, fonte text,
    estado text, incerto boolean, candidatos jsonb, conflito boolean, motivo text,
    valido_desde_min date, valido_desde_max date, ultima_confirmacao date, regra_versao text
)
LANGUAGE sql STABLE SET search_path = pg_catalog, public
AS $$ SELECT * FROM estado_em(p_data, now()); $$;

CREATE FUNCTION public.estado_contemporaneo(p_data date, p_conhecido_ate timestamptz)
RETURNS TABLE (
    entity_id bigint, atributo text, valor jsonb, ausencia text, observation_id bigint, fonte text,
    estado text, incerto boolean, candidatos jsonb, conflito boolean, motivo text,
    valido_desde_min date, valido_desde_max date, ultima_confirmacao date, regra_versao text
)
LANGUAGE sql STABLE SET search_path = pg_catalog, public
AS $$ SELECT * FROM estado_em(p_data, p_conhecido_ate); $$;

CREATE FUNCTION public.consolidar()
RETURNS void
LANGUAGE plpgsql SET search_path = pg_catalog, public
AS $$
BEGIN
    LOCK TABLE consolidated_attribute IN SHARE ROW EXCLUSIVE MODE;
    DELETE FROM consolidated_attribute;
    INSERT INTO consolidated_attribute (
        entity_id, atributo, valor, observation_id_escolhida, regra_versao, motivo, conflito, calculado_em
    )
    SELECT e.entity_id, e.atributo, e.valor, e.observation_id, e.regra_versao, e.motivo, e.conflito, now()
    FROM estado_retrospectivo(current_date) e;
END;
$$;

CREATE FUNCTION public.presenca(p_entity bigint, p_fonte text, p_conhecido_ate timestamptz DEFAULT now())
RETURNS TABLE (referencia date, status text)
LANGUAGE sql STABLE SET search_path = pg_catalog, public
AS $$
    SELECT DISTINCT ON (date_trunc('month', s.referencia::timestamp)) s.referencia,
        CASE WHEN s.cobertura = 'lacuna' THEN 'lacuna'
             WHEN e.entity_id IS NOT NULL THEN 'presente'
             WHEN s.cobertura = 'completa' THEN 'ausente'
             ELSE 'desconhecido' END
    FROM snapshot s JOIN ingestion_run r ON r.id = s.ingestion_run_id
    LEFT JOIN establishment_seen e ON e.snapshot_id = s.id AND e.entity_id = p_entity
    WHERE s.fonte = p_fonte AND r.estado = 'concluida' AND r.publicado_em <= p_conhecido_ate
    ORDER BY date_trunc('month', s.referencia::timestamp), (s.cobertura = 'lacuna'),
             s.referencia DESC, s.id;
$$;
