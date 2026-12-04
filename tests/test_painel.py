import csv
import hashlib
import json
import re
import sqlite3
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "painel"))
import gerar  # noqa: E402
from test_schema_temporal import DIGEST, JAN, RECEITA, WEB, _count, _entity, _record, _run, cluster, db  # noqa: E402,F401


def test_painel_estatico_com_estado_0105_e_saida_real_piloto(db, tmp_path):
    app, owner, _, _, _ = db
    migration = (ROOT / "db" / "pendentes" / "0105_r12_referencia.sql").read_text(encoding="utf-8-sig")
    owner.execute(migration, prepare=False)
    keys = [f"AB12CD340001{i:02d}" for i in range(1, 6)]
    entities = [_entity(app, key) for key in keys]
    strange_name = 'Loja </script> "Especial"'
    for index, entity in enumerate(entities):
        _record(app, entity, strange_name if index == 0 else f"Loja {index}", JAN,
                attr="nome_fantasia", source=RECEITA)
        _record(app, entity, {"logradouro": "Rua Teste", "numero": str(index + 1), "bairro": "Centro",
                              "cep": "13560000", "municipio": "7079", "uf": "SP"},
                JAN, attr="endereco", source=RECEITA)
        _record(app, entity, "01" if index == 4 else "02", JAN, attr="situacao_cadastral", source=RECEITA)
        _record(app, entity, "restaurantes", JAN, attr="segmento", source=RECEITA)
        _record(app, entity, "nao_aplicavel" if index == 4 else "alta", JAN,
                attr="relevancia_comercial", source=RECEITA)
        _record(app, entity, {"nivel": "ponto_setor", "cd_setor": "354890600000001",
                              "cd_bairro": "35012", "bairro": "Centro"},
                JAN, attr="territorio", source=RECEITA)
    states = ["confirmado", "nao_localizado", "nao_verificado", "conflitante", "confirmado"]
    evidence_bytes = json.dumps({"fragmentos": [{"texto": "Texto de evidência sanitizado"}]},
                               ensure_ascii=False).encode()
    evidence_hash = hashlib.sha256(evidence_bytes).hexdigest()
    for index, (entity, state) in enumerate(zip(entities, states)):
        if index == 0:
            run = _run(app, WEB)
            app.execute("""SELECT * FROM registrar_observacao(
                %s::bigint,'site_disponibilidade',%s::jsonb,%s,%s,%s::bigint,'p1','e1',NULL::date,
                %s,1::smallint,%s::text,'storage://fixture'::text)""",
                (entity, json.dumps({"http_status": 200}), WEB, JAN, run, state, evidence_hash))
            app.execute("SELECT publicar_lote(%s)", (run,))
        else:
            _record(app, entity, {"http_status": 200}, JAN, attr="site_disponibilidade", state=state, source=WEB)
    _record(app, entities[0], "https://loja.example/", JAN, attr="site_candidato", source=WEB)
    _record(app, entities[0], {"cnpj_encontrados": [keys[0]]}, JAN, attr="site_titularidade", source=WEB)
    _record(app, entities[0], {"canal_estrutural": []}, JAN, attr="site_associacao", state="provavel", source=WEB)
    _record(app, entities[0], {"url_candidata": "https://loja.example/", "funcionalidades": [],
                               "confirmadas": [], "funcionalidades_procuradas": ["pedido"],
                               "paginas_prioritarias_lidas": {"completa": True, "urls_lidas": ["https://loja.example/"]}},
            JAN, attr="site_funcionalidades", source=WEB)
    _record(app, entities[1], {"url_candidata": "https://loja.example/", "tecnologias": []},
            JAN, attr="site_tecnologias", state="nao_aplicavel", source=WEB)
    old = date(2020, 1, 1)
    _record(app, entities[4], {"http_status": 200}, old, attr="site_titularidade", source=WEB)

    owner.execute("""INSERT INTO public.territorio_setor (fonte_sha256,cd_setor,cd_bairro,geom)
                     VALUES (%s,'354890600000001','35012',ST_Multi(ST_GeomFromText(
                       'POLYGON((-47.90 -22.02,-47.89 -22.02,-47.89 -22.01,-47.90 -22.01,-47.90 -22.02))',4326)))""",
                  (DIGEST,))
    owner.execute("""INSERT INTO public.territorio_bairro
                     (fonte_sha256,cd_bairro,nome,nome_normalizado,geom)
                     VALUES (%s,'35012','Centro','CENTRO',ST_Multi(ST_GeomFromText(
                       'POLYGON((-47.90 -22.02,-47.89 -22.02,-47.89 -22.01,-47.90 -22.01,-47.90 -22.02))',4326)))""",
                  (DIGEST,))

    evidence_path = tmp_path / "storage" / "objects" / evidence_hash[:2] / evidence_hash[2:4] / evidence_hash
    evidence_path.parent.mkdir(parents=True)
    evidence_path.write_bytes(evidence_bytes)

    pilot = tmp_path / "piloto"
    pilot.mkdir()
    with (pilot / "resultado.csv").open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=["id", "segmento", "estado", "site_disponibilidade",
            "site_titularidade", "site_associacao", "site_funcionalidades", "observacao_ids", "oportunidades", "falhas"])
        writer.writeheader()
        writer.writerow({"id": keys[0], "segmento": "restaurantes", "estado": "avaliado",
                         "site_disponibilidade": '["confirmado"]', "site_titularidade": '["confirmado"]',
                         "site_associacao": '["provavel"]', "site_funcionalidades": '["confirmado"]',
                         "observacao_ids": "[1,2,3,4]", "oportunidades": "[]", "falhas": "[]"})
    (pilot / "resumo.json").write_text(json.dumps({"contagens_estado": {"avaliado": 1},
        "contagens_segmento": {"restaurantes": 1}, "telemetria": {"segundos_por_etapa": {"verificacao": 2.5},
        "requisicoes": 4, "tipos_falha": {}}}), encoding="utf-8")
    (pilot / "metricas.json").write_text(json.dumps({"total": {"precisao": {"valor": 0.8}}}), encoding="utf-8")
    fetch_db = tmp_path / "fetch.sqlite3"
    with sqlite3.connect(fetch_db) as fetch:
        fetch.executescript("CREATE TABLE sources(id TEXT,requests INTEGER,bytes INTEGER,blocked INTEGER,suspended TEXT);"
                            "INSERT INTO sources VALUES('wikidata',2,100,0,NULL);"
                            "CREATE TABLE site_domain_state(domain TEXT,requests INTEGER,pages INTEGER);"
                            "INSERT INTO site_domain_state VALUES('loja.example',2,1);")
    hot = tmp_path / "storage"
    (hot / "objects" / "ab" / "cd").mkdir(parents=True)
    (hot / "objects" / "ab" / "cd" / "artifact").write_bytes(b"hot")

    before = _count(app, "observation")
    output = tmp_path / "index.html"
    assert gerar.main(["--env", "lab", "--piloto", str(pilot)], connection=app,
                      output_path=output, fetch_db=fetch_db, storage_root=hot) == 0
    html = output.read_text(encoding="utf-8")
    payload = json.loads(html.split('<script id="dashboard-data" type="application/json">', 1)[1]
                         .split("</script>", 1)[0])
    assert _count(app, "observation") == before
    assert payload["overview"]["identificados"] == 5
    assert payload["coverage"]["segments"][0]["total"] == 4
    assert payload["detail_scope"]["included"] == 5
    assert payload["establishments"][0]["segmento"] == "restaurantes"
    assert "segment" not in payload["establishments"][0]
    assert ".segmento" in gerar.HTML and not re.search(r"\.segment\b", gerar.HTML)
    assert "Visão geral" in html and "Cobertura territorial" in html and "Oportunidades" in html
    assert "Ficha do estabelecimento" in html and "Comparação" in html and "Qualidade" in html
    assert "Operação" in html and "Protocolos de investigação" in html
    assert "restaurante_sem_canal_pedido" in html
    assert "Texto de evidência sanitizado" in html and evidence_hash in html
    assert "354890600000001" in html and "wikidata" in html and "precisao" in html
    assert strange_name not in html and "\\u003c/script\\u003e" in html
    assert "innerHTML" not in html
    for state in ("confirmado", "provavel", "nao_localizado", "nao_verificado", "conflitante",
                  "desatualizado", "nao_aplicavel"):
        assert state in html


def test_detail_cap_and_eligible_coverage():
    candidates = [{"entity_id": i, "id": f"{i:05}", "has_site_observation": True,
                   "has_candidate": False} for i in range(502)]
    selected, eligible = gerar._select_detail_ids(candidates, {"00501"})
    assert eligible == 502 and len(selected) == 500 and 501 in selected
    coverage = gerar._group_coverage([
        {"segmento": "restaurantes", "ativo": True, "elegivel": True,
         "site_titularidade": "confirmado", "investigado": True},
        {"segmento": "restaurantes", "ativo": False, "elegivel": True,
         "site_titularidade": "confirmado", "investigado": True},
        {"segmento": "restaurantes", "ativo": True, "elegivel": False,
         "site_titularidade": "confirmado", "investigado": True},
    ], "segmento")
    assert coverage == [{"nome": "restaurantes", "total": 1, "confirmados": 1, "investigados": 1,
                         "percentual_confirmado": 1.0, "percentual_investigado": 1.0}]
