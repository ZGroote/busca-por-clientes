CREATE OR REPLACE FUNCTION public.finish_agent_task(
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
        RAISE EXCEPTION 'Estado final inválido para tarefa' USING ERRCODE = '22023';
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
