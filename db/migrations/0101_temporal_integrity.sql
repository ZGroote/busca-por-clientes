CREATE FUNCTION public.temporal_registrado_em()
RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, public
AS $$
BEGIN
    NEW.registrado_em := transaction_timestamp();
    RETURN NEW;
END;
$$;

CREATE TRIGGER observation_registrado_em BEFORE INSERT ON public.observation
    FOR EACH ROW EXECUTE FUNCTION public.temporal_registrado_em();
CREATE TRIGGER verification_registrado_em BEFORE INSERT ON public.verification
    FOR EACH ROW EXECUTE FUNCTION public.temporal_registrado_em();

CREATE FUNCTION public.temporal_protect_history()
RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, public
AS $$
DECLARE
    original jsonb;
    permission_row admin_authorization%ROWTYPE;
    authorization_setting text := current_setting('ics.admin_authorization_id', true);
BEGIN
    IF TG_OP <> 'TRUNCATE' AND TG_TABLE_NAME NOT IN ('admin_audit', 'admin_authorization')
       AND current_user = (SELECT pg_get_userbyid(c.relowner) FROM pg_class c WHERE c.oid = TG_RELID)
       AND authorization_setting ~ '^[0-9]{1,19}$' THEN
        SELECT a.* INTO permission_row FROM admin_authorization a
        WHERE a.id = authorization_setting::numeric AND a.escopo = TG_TABLE_NAME
          AND a.expira_em > clock_timestamp();
    END IF;
    IF permission_row.id IS NULL THEN
        RAISE EXCEPTION '% proibido em %', TG_OP, TG_TABLE_NAME USING ERRCODE = '42501';
    END IF;
    original := to_jsonb(OLD);
    INSERT INTO admin_audit (quem, quando, authorization_id, motivo, autorizado_por, tabela, ids,
                            acao, antes, antes_sha256)
    VALUES (current_user, clock_timestamp(), permission_row.id, permission_row.motivo,
            permission_row.autorizado_por, TG_TABLE_NAME,
            COALESCE(original->>'id', original->>'versao',
                     concat_ws(',', original->>'entity_id', original->>'snapshot_id')),
            TG_OP, CASE WHEN permission_row.categoria <> 'privacidade' THEN original END,
            encode(sha256(convert_to(original::text, 'UTF8')), 'hex'));
    IF TG_TABLE_NAME = 'observation' THEN
        DELETE FROM consolidated_attribute WHERE observation_id_escolhida = OLD.id;
    END IF;
    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    RETURN NEW;
END;
$$;

CREATE FUNCTION public.temporal_publication()
RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, public
AS $$
BEGIN
    NEW.publicado_em := NULL;
    IF TG_OP = 'UPDATE' AND OLD.publicado_em IS NOT NULL THEN
        NEW.publicado_em := OLD.publicado_em;
    ELSIF NEW.estado = 'concluida' THEN
        NEW.publicado_em := clock_timestamp();
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER ingestion_run_protect BEFORE UPDATE OR DELETE ON public.ingestion_run
    FOR EACH ROW WHEN (OLD.publicado_em IS NOT NULL)
    EXECUTE FUNCTION public.temporal_protect_history();
CREATE TRIGGER ingestion_run_publication BEFORE INSERT OR UPDATE ON public.ingestion_run
    FOR EACH ROW EXECUTE FUNCTION public.temporal_publication();

CREATE FUNCTION public.temporal_claim_run_snapshots()
RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, public, pg_temp
AS $$
BEGIN
    IF TG_OP = 'UPDATE' AND OLD.estado = NEW.estado THEN
        RETURN NEW;
    END IF;
    IF NEW.estado = 'concluida' THEN
        -- A chave única arbitra publicações concorrentes mesmo em snapshots de transação distintos.
        INSERT INTO public.published_snapshot (fonte, referencia, snapshot_id)
        SELECT s.fonte, s.referencia, s.id FROM public.snapshot s
        WHERE s.ingestion_run_id = NEW.id AND s.cobertura <> 'lacuna'
        ORDER BY s.fonte, s.referencia;
    ELSIF TG_OP = 'UPDATE' AND OLD.estado = 'concluida' THEN
        DELETE FROM public.published_snapshot p USING public.snapshot s
        WHERE s.id = p.snapshot_id AND s.ingestion_run_id = OLD.id;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER ingestion_run_claim_snapshots AFTER INSERT OR UPDATE OF estado ON public.ingestion_run
    FOR EACH ROW EXECUTE FUNCTION public.temporal_claim_run_snapshots();

CREATE FUNCTION public.temporal_refresh_snapshot_claim()
RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, public, pg_temp
AS $$
BEGIN
    DELETE FROM public.published_snapshot WHERE snapshot_id = OLD.id;
    IF NEW.cobertura <> 'lacuna' AND EXISTS (
        SELECT FROM public.ingestion_run r WHERE r.id = NEW.ingestion_run_id AND r.estado = 'concluida'
    ) THEN
        INSERT INTO public.published_snapshot (fonte, referencia, snapshot_id)
        VALUES (NEW.fonte, NEW.referencia, NEW.id);
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER snapshot_refresh_claim AFTER UPDATE ON public.snapshot
    FOR EACH ROW EXECUTE FUNCTION public.temporal_refresh_snapshot_claim();

CREATE FUNCTION public.temporal_require_open_run(p_run bigint)
RETURNS void
LANGUAGE plpgsql SET search_path = pg_catalog, public
AS $$
BEGIN
    -- A trava serializa a publicação com toda escrita que pertence ao lote.
    PERFORM FROM ingestion_run r
    WHERE r.id = p_run AND r.estado = 'em_andamento' AND r.publicado_em IS NULL
    FOR SHARE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Lote % inexistente ou fechado para escrita', p_run USING ERRCODE = '23514';
    END IF;
END;
$$;

CREATE FUNCTION public.temporal_check_run()
RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, public
AS $$
BEGIN
    PERFORM temporal_require_open_run(NEW.ingestion_run_id);
    RETURN NEW;
END;
$$;

CREATE TRIGGER observation_check_run BEFORE INSERT ON public.observation
    FOR EACH ROW EXECUTE FUNCTION public.temporal_check_run();
CREATE TRIGGER verification_check_run BEFORE INSERT ON public.verification
    FOR EACH ROW EXECUTE FUNCTION public.temporal_check_run();
CREATE TRIGGER snapshot_check_run BEFORE INSERT ON public.snapshot
    FOR EACH ROW EXECUTE FUNCTION public.temporal_check_run();

CREATE FUNCTION public.temporal_check_geo_source()
RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, public
AS $$
BEGIN
    IF NEW.origem_observation_id IS NOT NULL AND NOT EXISTS (
        SELECT FROM observation o WHERE o.id = NEW.origem_observation_id
          AND o.entity_id = NEW.entity_id AND o.atributo = 'endereco'
    ) THEN
        RAISE EXCEPTION 'A origem de geo deve ser um endereço da mesma entidade' USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER observation_geo_source BEFORE INSERT OR UPDATE ON public.observation
    FOR EACH ROW EXECUTE FUNCTION public.temporal_check_geo_source();

CREATE FUNCTION public.temporal_config_timestamp()
RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, public
AS $$
BEGIN
    NEW.carregado_em := clock_timestamp();
    RETURN NEW;
END;
$$;

CREATE TRIGGER resolution_config_timestamp BEFORE INSERT ON public.resolution_config
    FOR EACH ROW EXECUTE FUNCTION public.temporal_config_timestamp();

CREATE FUNCTION public.temporal_check_seen()
RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, public
AS $$
BEGIN
    IF NOT EXISTS (SELECT FROM entity e
                   WHERE e.id = NEW.entity_id AND e.tipo = 'estabelecimento_cadastral')
       OR NOT EXISTS (SELECT FROM snapshot s
                      WHERE s.id = NEW.snapshot_id AND s.cobertura <> 'lacuna') THEN
        RAISE EXCEPTION 'Presença exige estabelecimento cadastral e snapshot real'
            USING ERRCODE = '23514';
    END IF;
    IF TG_OP = 'INSERT' THEN
        PERFORM temporal_require_open_run((SELECT s.ingestion_run_id FROM snapshot s WHERE s.id = NEW.snapshot_id));
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER establishment_seen_check BEFORE INSERT OR UPDATE ON public.establishment_seen
    FOR EACH ROW EXECUTE FUNCTION public.temporal_check_seen();

DO $$
DECLARE
    app_role text := regexp_replace(current_user, '_owner$', '_app');
    rel text;
BEGIN
    IF app_role = current_user OR NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = app_role) THEN
        RAISE EXCEPTION 'Migração exige role _owner e role _app correspondente';
    END IF;

    FOREACH rel IN ARRAY ARRAY[
        'entity', 'observation', 'verification', 'snapshot',
        'establishment_seen', 'resolution_config', 'admin_audit', 'admin_authorization'
    ] LOOP
        EXECUTE format('CREATE TRIGGER protect_rows BEFORE UPDATE OR DELETE ON public.%I
                        FOR EACH ROW EXECUTE FUNCTION public.temporal_protect_history()', rel);
        EXECUTE format('CREATE TRIGGER protect_truncate BEFORE TRUNCATE ON public.%I
                        FOR EACH STATEMENT EXECUTE FUNCTION public.temporal_protect_history()', rel);
        EXECUTE format('REVOKE ALL ON public.%I FROM %I, PUBLIC', rel, app_role);
        IF rel <> 'admin_authorization' THEN
            EXECUTE format('GRANT SELECT ON public.%I TO %I', rel, app_role);
        END IF;
        IF rel NOT IN ('admin_audit', 'admin_authorization') THEN
            EXECUTE format('GRANT INSERT ON public.%I TO %I', rel, app_role);
        END IF;
    END LOOP;

    EXECUTE format('REVOKE ALL ON public.ingestion_run, public.consolidated_attribute FROM %I, PUBLIC', app_role);
    EXECUTE format('GRANT SELECT, INSERT ON public.ingestion_run TO %I', app_role);
    EXECUTE format('GRANT UPDATE (estado, erro, bytes, sha256_origem) ON public.ingestion_run TO %I', app_role);
    EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON public.consolidated_attribute TO %I', app_role);
    EXECUTE format('REVOKE ALL ON public.published_snapshot FROM %I, PUBLIC', app_role);
    EXECUTE format('REVOKE ALL ON FUNCTION public.temporal_claim_run_snapshots(),
        public.temporal_refresh_snapshot_claim() FROM %I, PUBLIC', app_role);
    EXECUTE format('REVOKE ALL ON SEQUENCE public.ingestion_run_id_seq, public.entity_id_seq,
        public.observation_id_seq, public.verification_id_seq, public.snapshot_id_seq,
        public.admin_audit_id_seq, public.admin_authorization_id_seq FROM %I, PUBLIC', app_role);
    EXECUTE format('GRANT USAGE ON SEQUENCE public.ingestion_run_id_seq, public.entity_id_seq,
        public.observation_id_seq, public.verification_id_seq, public.snapshot_id_seq TO %I', app_role);
END;
$$;
