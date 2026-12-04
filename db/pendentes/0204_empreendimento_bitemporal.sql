SET LOCAL lock_timeout = '1s';

-- Extend the entity discriminator without scanning existing rows under a long lock.
ALTER TABLE public.entity DROP CONSTRAINT entity_check;
ALTER TABLE public.entity ADD CONSTRAINT entity_tipo_admissivel CHECK (CASE tipo
    WHEN 'pessoa_juridica' THEN chave_natural IS NOT NULL AND chave_natural ~ '^[0-9A-Z]{8}$'
    WHEN 'estabelecimento_cadastral' THEN chave_natural IS NOT NULL AND chave_natural ~ '^[0-9A-Z]{12}[0-9]{2}$'
    WHEN 'unidade_fisica' THEN chave_natural IS NULL
    WHEN 'marca' THEN true
    WHEN 'grupo_empresarial' THEN true
    WHEN 'empreendimento' THEN chave_natural IS NULL
    ELSE false
END) NOT VALID;

-- Keep each progress dimension in the existing append-only, bitemporal observation model.
ALTER TABLE public.observation ADD CONSTRAINT observation_empreendimento_etapas_check
CHECK (
    valor IS NULL OR CASE atributo
        WHEN 'etapa_regulatoria' THEN
            jsonb_typeof(valor) = 'string' AND valor #>> '{}' = ANY
                (ARRAY['em_aprovacao', 'aprovado', 'licenciado'])
        WHEN 'etapa_construtiva' THEN
            jsonb_typeof(valor) = 'string' AND valor #>> '{}' = ANY
                (ARRAY['nao_iniciada', 'em_execucao', 'concluida', 'paralisada'])
        WHEN 'etapa_comercial' THEN
            jsonb_typeof(valor) = 'string' AND valor #>> '{}' = ANY
                (ARRAY['pre_lancamento', 'lancamento', 'em_comercializacao', 'esgotado'])
        ELSE true
    END
) NOT VALID;

COMMENT ON CONSTRAINT observation_empreendimento_etapas_check ON public.observation IS
    'Etapas de empreendimento; cada dimensão é uma observação bitemporal independente.';

ALTER TABLE public.observation ADD CONSTRAINT observation_empreendimento_relacoes_check
CHECK (
    atributo NOT IN (
        'socia_da_spe', 'incorporadora_responsavel',
        'construtora_executora', 'marca_comercializadora'
    ) OR valor IS NULL OR (
        jsonb_typeof(valor) = 'object'
        AND valor ?& ARRAY['entity_id', 'papel']
        AND (valor - 'entity_id' - 'papel') = '{}'::jsonb
        AND CASE
            WHEN jsonb_typeof(valor->'entity_id') = 'number' THEN
                CASE WHEN (valor->>'entity_id') ~ '^[1-9][0-9]*$'
                     THEN (valor->>'entity_id')::numeric <= 9223372036854775807
                     ELSE false END
            ELSE false
        END
        AND jsonb_typeof(valor->'papel') = 'string'
        AND valor->>'papel' = atributo
    )
) NOT VALID;

COMMENT ON CONSTRAINT observation_empreendimento_relacoes_check ON public.observation IS
    'Relações bitemporais com evidência na observação; socia_da_spe liga PJ à sócia PJ e não significa controle.';
