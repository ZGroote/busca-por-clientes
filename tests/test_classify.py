"""Contrato F1-09 com regras sintéticas e PostgreSQL descartável."""

import hashlib
import json
import os
import re
import unicodedata
from datetime import date

import psycopg
import pytest
from psycopg import sql

from test_schema_temporal import ROOT, _config, _entity, _publish, _record, _run, cluster  # noqa: F401


REF = date(2026, 10, 14)
RULES = """
versao = "sintetica"

[segmentos]
restaurantes = { nome = "Restaurantes", relevancia = "alta", operacao = "presencial" }
padarias = { nome = "Padarias", relevancia = "media", operacao = "presencial" }
barbearias = { nome = "Barbearias", relevancia = "alta", operacao = "presencial" }
saloes = { nome = "Salões", relevancia = "media", operacao = "presencial" }
digital = { nome = "Digital", relevancia = "media", operacao = "digital" }
vedado = { nome = "Vedado", relevancia = "nao_aplicavel", operacao = "presencial" }
outros = { nome = "Outros", relevancia = "baixa", operacao = "indefinida" }

[cnae]
"5611201" = { segmento = "restaurantes", descricao = "Sintético", fonte = "https://example.invalid", acesso = "2026-12-03" }
"1091102" = { segmento = "padarias", descricao = "Sintético", fonte = "https://example.invalid", acesso = "2026-12-03" }
"9602501" = { segmento = "saloes", descricao = "Sintético", fonte = "https://example.invalid", acesso = "2026-12-03", por_nome = { barbearias = ["BARBER"] }, desempate = ["restaurantes", "padarias"] }
"4790301" = { segmento = "digital", descricao = "Sintético", fonte = "https://example.invalid", acesso = "2026-12-03" }
"6462000" = { segmento = "vedado", descricao = "Sintético", fonte = "https://example.invalid", acesso = "2026-12-03" }
"4711301" = { segmento = "restaurantes", descricao = "Sintético", fonte = "https://example.invalid", acesso = "2026-12-03" }

[natureza]
nao_aplicavel = ["1*", "3999"]

[tipo_operacao]
cnaes_digitais = ["4711301"]
cnaes_sem_ponto = ["6462000", "4711301", "1091102"]
termos_residenciais = ["APTO", "APARTAMENTO", "CASA", "FUNDOS", "BLOCO"]
"""

BASE = {
    "cnae_principal": "5611201", "situacao_cadastral": "02",
    "natureza_juridica": "2062", "opcao_mei": False,
    "endereco": {"logradouro": "Rua Sintética", "complemento": "Sala 2"},
}
ATTRIBUTES = ("segmento", "relevancia_comercial", "tipo_operacao")


@pytest.fixture
def api():
    from ics import classify

    return classify


@pytest.fixture
def rules_path(tmp_path):
    path = tmp_path / "segmentos.toml"
    path.write_bytes(RULES.encode("utf-8"))
    return path


@pytest.fixture
def rules(api, rules_path):
    return api.load_rules(rules_path)


def _assert_classification(result, expected):
    assert tuple(result[key] for key in ATTRIBUTES) == expected
    assert set(result["motivos"]) == set(ATTRIBUTES)
    assert all(isinstance(reason, str) and reason.strip() for reason in result["motivos"].values())


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({}, ("restaurantes", "alta", "fisico_provavel")),
        ({"situacao_cadastral": "08", "cnae_principal": "4790301"},
         ("digital", "nao_aplicavel", "nao_verificado")),
        ({"situacao_cadastral": None}, ("restaurantes", "nao_aplicavel", "nao_verificado")),
        ({"natureza_juridica": "1031", "endereco": None},
         ("restaurantes", "nao_aplicavel", "sem_operacao_verificavel")),
        ({"natureza_juridica": "3999"}, ("restaurantes", "nao_aplicavel", "fisico_provavel")),
        ({"natureza_juridica": "2199"}, ("restaurantes", "alta", "fisico_provavel")),
        ({"cnae_principal": "6462000", "endereco": None},
         ("vedado", "nao_aplicavel", "sem_operacao_verificavel")),
        ({"cnae_principal": "1091102"}, ("padarias", "media", "sem_operacao_verificavel")),
        ({"endereco": {"logradouro": "", "complemento": "Sala 2"}},
         ("restaurantes", "baixa", "sem_operacao_verificavel")),
        ({"opcao_mei": True, "endereco": {"logradouro": "Rua", "complemento": "Ápto. 6"}},
         ("restaurantes", "media", "sem_operacao_verificavel")),
        ({"opcao_mei": True, "cnae_principal": "4790301",
          "endereco": {"logradouro": "Rua", "complemento": "Blóco-C"}},
         ("digital", "baixa", "digital_provavel")),
        ({"opcao_mei": True, "endereco": {"logradouro": "Rua", "complemento": "CASARÃO 6"}},
         ("restaurantes", "alta", "fisico_provavel")),
        ({"opcao_mei": False, "endereco": {"logradouro": "Rua", "complemento": "CASA"}},
         ("restaurantes", "alta", "fisico_provavel")),
        ({"opcao_mei": True, "endereco": {"logradouro": "Rua", "complemento": "Sala"}},
         ("restaurantes", "alta", "fisico_provavel")),
        ({"cnae_principal": "4711301", "endereco": None},
         ("restaurantes", "baixa", "digital_provavel")),
        ({"cnae_principal": "4790301", "endereco": None},
         ("digital", "baixa", "digital_provavel")),
        ({"cnae_principal": "9999999", "cnaes_secundarios": ["5611201"], "nome_fantasia": "BARBER"},
         ("outros", "baixa", "nao_verificado")),
        ({"cnae_principal": None, "endereco": None},
         ("outros", "baixa", "nao_verificado")),
    ],
    ids=[
        "presencial", "inativa-antes-do-digital", "situacao-ausente", "natureza-prefixo",
        "natureza-exata", "natureza-prefixo-ancorado", "segmento-vedado-antes-do-endereco",
        "cnae-sem-ponto-antes-do-presencial", "sem-logradouro", "mei-residencial-alta",
        "mei-residencial-media-digital-primeiro", "termo-inteiro", "residencial-sem-mei",
        "mei-sem-residencial", "cnae-digital-antes-de-sem-ponto", "segmento-digital",
        "cnae-desconhecido", "cnae-ausente-antes-de-sem-ponto",
    ],
)
def test_classifica_relevancia_e_operacao_na_ordem_do_contrato(api, rules, changes, expected):
    _assert_classification(api.classify({**BASE, **changes}, rules), expected)


def test_aceita_todas_as_chaves_ausentes(api, rules):
    _assert_classification(api.classify({}, rules), ("outros", "nao_aplicavel", "nao_verificado"))


@pytest.mark.parametrize(
    ("principal", "name", "secondary", "segment"),
    [
        ("9602501", "Café Bárber", ["1091102", "5611201"], "barbearias"),
        ("9602501", None, ["5611201", "1091102"], "padarias"),
        ("9602501", None, ["4711301", "6462000"], "restaurantes"),
        ("9602501", None, ["6462000"], "saloes"),
        ("5611201", "BÁRBER", ["1091102"], "restaurantes"),
        (None, "BÁRBER", ["1091102"], "outros"),
    ],
)
def test_nome_precede_desempate_e_so_quando_o_cnae_declara(api, rules, principal, name, secondary, segment):
    result = api.classify(
        {**BASE, "cnae_principal": principal, "nome_fantasia": name, "cnaes_secundarios": secondary},
        rules,
    )
    assert result["segmento"] == segment


def test_identifica_regra_por_versao_e_hash_dos_bytes(api, rules_path):
    rules = api.load_rules(rules_path)
    digest = hashlib.sha256(rules_path.read_bytes()).hexdigest()
    assert rules["sha256"] == digest
    assert rules["regra"] == f"sintetica-{digest[:12]}"


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ('segmento = "vedado"', 'segmento = "inexistente"'),
        ('barbearias = ["BARBER"]', 'inexistente = ["BARBER"]'),
        ('desempate = ["restaurantes", "padarias"]', 'desempate = ["inexistente"]'),
        ('relevancia = "alta"', 'relevancia = "especial"'),
        ('operacao = "presencial"', 'operacao = "mista"'),
        ('"5611201"', '"56.11-2/01"'),
        ('"5611201"', '"ABCDE12"'),
        ("outros = {", "residual = {"),
    ],
    ids=["referencia", "por-nome", "desempate", "relevancia", "operacao", "cnae-formato",
         "cnae-nao-numerico", "sem-outros"],
)
def test_regras_invalidas_sao_recusadas(api, rules_path, old, new):
    assert old in RULES
    rules_path.write_text(RULES.replace(old, new, 1), encoding="utf-8")
    with pytest.raises(ValueError):
        api.load_rules(rules_path)


def test_config_real_cobre_os_nove_segmentos_do_brief(api):
    path = ROOT / "config" / "segmentos.toml"
    if not path.is_file():
        pytest.skip("config/segmentos.toml ainda não existe")
    rules = api.load_rules(path)
    mapped = {entry["segmento"] for entry in rules["cnae"].values()}
    for entry in rules["cnae"].values():
        mapped.update(entry.get("por_nome", {}))
    labels = " ".join(
        key + " " + rules["segmentos"][key]["nome"] for key in mapped
    )
    normalized = unicodedata.normalize("NFKD", labels.casefold()).encode("ascii", "ignore").decode()
    for term in ("restaurante", "supermercado", "padaria", "barbearia", "beleza",
                 "clinica", "consultorio", "farmacia", "academia"):
        assert term in normalized
    assert "outros" in rules["segmentos"]


@pytest.mark.parametrize(("relevance", "priority"), [
    ("alta", 1), ("media", 2), ("baixa", 3), ("nao_aplicavel", None),
])
def test_prioridade_fila_mantem_baixa_elegivel(api, relevance, priority):
    assert api.prioridade_fila(relevance) == priority


def test_prioridade_fila_rejeita_relevancia_desconhecida(api):
    with pytest.raises(ValueError):
        api.prioridade_fila("desconhecida")


def test_config_real_restringe_exclusao_da_fila_a_holdings_e_naturezas_especificas(api):
    rules = api.load_rules(ROOT / "config" / "segmentos.toml")
    assert rules["versao"] == "4"
    assert rules["natureza"]["nao_aplicavel"] == ["1*", "3085", "3999", "5*"]

    priorities = {key: api.prioridade_fila(segment["relevancia"])
                  for key, segment in rules["segmentos"].items()}
    assert {key for key, priority in priorities.items() if priority is None} == {"holdings_sem_operacao"}
    assert priorities["outros"] == 3
    assert all(priorities[key] == 3 for key, segment in rules["segmentos"].items()
               if segment["relevancia"] == "baixa")

    for nature in ("3034", "3220", "4090"):
        result = api.classify({**BASE, "natureza_juridica": nature}, rules)
        assert api.prioridade_fila(result["relevancia_comercial"]) == 1, nature
    for nature in ("3085", "3999", "1031", "5010"):
        result = api.classify({**BASE, "natureza_juridica": nature}, rules)
        assert api.prioridade_fila(result["relevancia_comercial"]) is None, nature
    for cnae, expected in [("9999999", ("outros", 3)), ("6462000", ("holdings_sem_operacao", None))]:
        result = api.classify({**BASE, "cnae_principal": cnae}, rules)
        assert (result["segmento"], api.prioridade_fila(result["relevancia_comercial"])) == expected


@pytest.fixture
def classify_db(api, cluster, request, tmp_path):
    from ics.temporal import load_config

    _, connect = cluster
    name = "classify_" + hashlib.sha256(request.node.nodeid.encode()).hexdigest()[:12]
    with connect("postgres", "test_admin") as admin:
        admin.execute(sql.SQL("CREATE DATABASE {} TEMPLATE temporal_template OWNER dev_owner").format(
            sql.Identifier(name),
        ))
    with connect(name, "dev_app") as app, connect(name, "dev_owner") as owner:
        _config(app, tmp_path, load_config)
        yield app, owner


def _address(municipality):
    return {
        "logradouro": "Rua Sintética", "numero": "12", "bairro": "Centro",
        "cep": "13560000", "municipio": municipality, "uf": "SP", "complemento": "APTO 12",
    }


def _facts_for_classification(app, entity, run, facts):
    for attr, value in facts.items():
        _record(app, entity, value, REF, attr=attr, run=run)


def _relate(app, entity, company, run):
    app.execute(
        """SELECT * FROM registrar_observacao(
               %s::bigint, 'rel_pessoa_juridica', NULL::jsonb, 'receita_cnpj', %s, %s::bigint,
               'p1', 'e1', p_valor_entity_id => %s::bigint)""",
        (entity, REF, run, company),
    )


def _classified(app):
    return app.execute(
        """SELECT o.id, e.chave_natural AS cnpj, o.atributo, o.valor, o.estado, o.referencia,
                  o.protocolo_versao, o.extrator_versao, o.evidence_sha256, o.evidence_ref,
                  o.ingestion_run_id, r.publicado_em, r.estado AS estado_lote
           FROM observation o JOIN entity e ON e.id = o.entity_id
           JOIN ingestion_run r ON r.id = o.ingestion_run_id
           WHERE o.fonte = 'classificador_v1' ORDER BY o.id"""
    ).fetchall()


def test_classifica_no_banco_com_fallback_sem_regravar_e_preserva_versao_anterior(
    api, rules, rules_path, classify_db,
):
    app, _ = classify_db
    company = _entity(app, "AB12CD34", kind="pessoa_juridica")
    keys = ["AB12CD3400A199", "AB12CD3400A288", "AB12CD3400A377", "AB12CD3400A466"]
    inherited, explicit, unknown, outside = [_entity(app, key) for key in keys]
    upstream = _run(app, "receita_cnpj")
    common = {"cnae_principal": "5611201", "situacao_cadastral": "02", "endereco": _address("7079")}
    _facts_for_classification(app, company, upstream, {**common, "natureza_juridica": "1031", "opcao_mei": True})
    _facts_for_classification(app, inherited, upstream, common)
    _facts_for_classification(app, explicit, upstream, {**common, "natureza_juridica": "2062", "opcao_mei": False})
    _facts_for_classification(app, unknown, upstream, {"situacao_cadastral": "02", "endereco": _address("7079")})
    _facts_for_classification(app, outside, upstream, {**common, "endereco": _address("1234")})
    for establishment in (inherited, explicit):
        _relate(app, establishment, company, upstream)
    _publish(app, upstream)

    report = api.run(app, rules, data=REF)
    expected = {
        keys[0]: ("restaurantes", "nao_aplicavel", "sem_operacao_verificavel"),
        keys[1]: ("restaurantes", "alta", "fisico_provavel"),
        keys[2]: ("outros", "baixa", "nao_verificado"),
    }
    assert report["estabelecimentos"] == 3
    assert report["regra"] == rules["regra"]
    assert report["contagem"] == {"|".join(values): 1 for values in expected.values()}
    assert report["segundos"] >= 0
    encoded = json.dumps(report)
    assert all(key not in encoded for key in (*keys, "AB12CD34"))
    masks = re.findall(r"\*\*\.\*\*\*\.[A-Z0-9]{3}/[A-Z0-9]{4}-\*\*", json.dumps(report["amostra"]))
    assert sorted(masks) == sorted(f"**.***.{key[5:8]}/{key[8:12]}-**" for key in keys[:3])

    saved = _classified(app)
    assert len(saved) == 3 * len(ATTRIBUTES)
    assert {(row["cnpj"], row["atributo"]): row["valor"] for row in saved} == {
        (key, attr): value for key, values in expected.items() for attr, value in zip(ATTRIBUTES, values)
    }
    for row in saved:
        assert row["referencia"] == REF
        assert row["protocolo_versao"] == rules["regra"]
        assert row["extrator_versao"] == "classify-v1"
        assert row["evidence_sha256"] == rules["sha256"]
        assert row["evidence_ref"]
        assert row["estado"] == ("nao_verificado" if row["valor"] == "nao_verificado" else "provavel")
        assert row["estado_lote"] == "concluida" and row["publicado_em"] is not None
        assert row["ingestion_run_id"] == report["run_id"]

    assert api.run(app, rules, data=REF)["amostra"] == report["amostra"]
    assert _classified(app) == saved

    rules_path.write_bytes(RULES.replace('relevancia = "alta"', 'relevancia = "media"', 1).encode("utf-8"))
    revised = api.load_rules(rules_path)
    assert revised["regra"] != rules["regra"]
    new_report = api.run(app, revised, data=REF)
    history = _classified(app)
    assert history[:len(saved)] == saved
    changed, = history[len(saved):]
    assert (changed["cnpj"], changed["atributo"], changed["valor"]) == (
        keys[1], "relevancia_comercial", "media",
    )
    assert changed["protocolo_versao"] == revised["regra"]
    assert changed["evidence_sha256"] == revised["sha256"]
    assert changed["ingestion_run_id"] == new_report["run_id"]


def test_falha_depois_do_primeiro_lote_preserva_250_sem_publicar(api, rules, classify_db):
    app, owner = classify_db
    upstream = _run(app, "receita_cnpj")
    app.execute(
        """INSERT INTO entity (tipo, chave_natural)
           SELECT 'estabelecimento_cadastral', 'AB12CD34' || lpad(n::text, 4, '0') || '11'
           FROM generate_series(1, 251) n"""
    )
    app.execute(
        """INSERT INTO observation
           (entity_id, atributo, valor, fonte, referencia, valido_desde_max, data_efetiva_conhecida,
            ingestion_run_id, estado, protocolo_versao, extrator_versao)
           SELECT e.id, f.attr, f.value, 'receita_cnpj', %s, %s, false, %s, 'confirmado', 'p1', 'e1'
           FROM entity e CROSS JOIN (VALUES
               ('endereco', %s::jsonb), ('situacao_cadastral', '"02"'::jsonb),
               ('cnae_principal', '"5611201"'::jsonb)
           ) AS f(attr, value)""",
        (REF, REF, upstream, json.dumps(_address("7079"))),
    )
    _publish(app, upstream)
    owner.execute(
        """CREATE FUNCTION impedir_lote_sintetico() RETURNS trigger LANGUAGE plpgsql AS $$
           BEGIN
               IF (SELECT count(*) FROM observation WHERE fonte = 'classificador_v1') >= 750 THEN
                   RAISE EXCEPTION 'interrupção sintética da classificação';
               END IF;
               RETURN NEW;
           END $$"""
    )
    owner.execute(
        """CREATE TRIGGER aaa_impedir_lote_sintetico BEFORE INSERT ON observation
           FOR EACH ROW WHEN (NEW.fonte = 'classificador_v1') EXECUTE FUNCTION impedir_lote_sintetico()"""
    )
    with pytest.raises((psycopg.Error, RuntimeError), match="interrupção sintética"):
        api.run(app, rules, data=REF)
    rows = _classified(app)
    assert len(rows) == 250 * 3
    assert len({row["cnpj"] for row in rows}) == 250
    assert {row["estado_lote"] for row in rows} == {"falhou"}
    assert all(row["publicado_em"] is None for row in rows)
    assert app.execute(
        "SELECT count(*) AS n FROM estado_em(%s) WHERE atributo = ANY(%s)",
        (REF, list(ATTRIBUTES)),
    ).fetchone()["n"] == 0


def test_app_connection_utf8_preserva_acentos_jsonb_em_banco_win1252(api, rules, cluster, tmp_path, monkeypatch):
    from ics.importers.cnpj import app_connection

    port, connect = cluster
    database = "classify_win1252"
    with connect("postgres", "test_admin") as admin:
        admin.execute(sql.SQL(
            "CREATE DATABASE {} OWNER dev_owner TEMPLATE template0 ENCODING 'WIN1252' LC_COLLATE 'C' LC_CTYPE 'C'"
        ).format(sql.Identifier(database)))

    for key in tuple(os.environ):
        if key.startswith("PG"):
            monkeypatch.delenv(key)
    monkeypatch.setenv("ICS_SECRETS_DIR", str(tmp_path))
    monkeypatch.setenv("PGCLIENTENCODING", "WIN1252")
    (tmp_path / ".env.dev.app").write_text(
        f"PGHOST=127.0.0.1\nPGPORT={port}\nPGDATABASE={database}\n"
        "PGUSER=dev_app\nPGPASSWORD=descartavel\n", encoding="utf-8",
    )
    record = {**BASE, "nome_fantasia": "Ação Bárber – São João €", "cnae_principal": "9602501"}
    payload = json.dumps(record, ensure_ascii=False)
    with app_connection("dev") as app:
        assert app.execute("SELECT current_database(), current_user").fetchone() == (database, "dev_app")
        assert app.execute("SHOW server_encoding").fetchone() == ("WIN1252",)
        app.execute("CREATE TEMP TABLE classificar_sintetico (registro jsonb)")
        # Usa caracteres literais no JSON para exercitar o round-trip de jsonb.
        app.execute(f"INSERT INTO classificar_sintetico VALUES ('{payload}'::jsonb)".encode("utf-8"))
        saved, = app.execute("SELECT registro FROM classificar_sintetico").fetchone()
        assert saved == record
        assert app.execute("SHOW client_encoding").fetchone() == ("UTF8",)
    assert api.classify(saved, rules)["segmento"] == "barbearias"


def test_divisao_cnae_so_vale_sem_mapeamento_proprio():
    from ics import classify

    rules = classify.load_rules()
    choose = lambda cnae: classify.choose_segment({}, rules, cnae)
    assert choose("2511000") == ("industria", "divisao_cnae")
    assert choose("3321000") == ("industria", "divisao_cnae")
    assert choose("1091102") == ("padarias", "cnae_principal")
    assert choose("0990499") == ("outros", "cnae_nao_mapeado")
    assert choose("3511501") == ("outros", "cnae_nao_mapeado")
    assert choose(None) == ("outros", "cnae_ausente")
    assert rules["segmentos"]["industria"]["relevancia"] == "media"
