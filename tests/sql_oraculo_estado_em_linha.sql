-- Oraculo de teste (F1-07f): estado_em da 0105 com a confirmacao calculada linha a linha,
-- antes da reescrita em conjunto. Nao e migracao. Requer a 0105 aplicada.
CREATE FUNCTION public.estado_em_linha(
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
        SELECT v.obs, o.entity_id, o.atributo, o.fonte, o.ausencia, o.id, o.estado,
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
        CROSS JOIN LATERAL (SELECT temporal_inicio_intervalo(v.obs) AS start_date) option_period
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
            temporal_last_confirmation(k.obs, p_conhecido_ate, NULL, NULL,
                (cfg.regras->'verificacao'->'por_presenca') ? k.fonte) AS confirmed,
            COALESCE((
                SELECT a.pos FROM jsonb_array_elements_text(COALESCE(
                    cfg.regras->'autoridade'->k.atributo, cfg.regras->'autoridade'->'default', '[]'::jsonb
                )) WITH ORDINALITY AS a(source, pos)
                WHERE a.source = k.fonte ORDER BY a.pos LIMIT 1
            ), 9223372036854775807) AS authority
        FROM paired k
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
