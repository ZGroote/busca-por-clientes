"""F2-04 com populacao inventada: amostra estratificada e metricas."""
import random
import sys
from collections import Counter
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "piloto"))
import amostra  # noqa: E402
import metricas  # noqa: E402
from ics.importers.cnpj import load_public_suffixes  # noqa: E402
from test_schema_temporal import JAN, WEB, _config, _entity, _publish, _record, _run, cluster  # noqa: E402,F401


def population(size=6000, seed=1):
    rng = random.Random(seed)
    rows = []
    for i in range(size):
        rows.append({
            "id": f"{i:014d}",
            "segmento": rng.choices([f"s{n}" for n in range(8)], weights=[30, 20, 15, 12, 10, 8, 4, 1])[0],
            "relevancia": rng.choices(["alta", "media", "baixa"], weights=[2, 3, 5])[0],
            "natureza": rng.choice(["2062", "2135"]),
            "tem_candidato": "sim" if rng.random() < 0.2 else "nao",
        })
    rows += [{"id": "99999999999999", "segmento": "raro", "relevancia": "alta", "natureza": "2062",
              "tem_candidato": "nao"}]
    return rows


def test_sorteio_proporcional_reproduzivel_e_100_dentro_de_300():
    rows = population()
    sample, gold = amostra.draw(rows)
    again, gold_again = amostra.draw(list(reversed(rows)))
    assert [r["id"] for r in sample] == [r["id"] for r in again]
    assert [r["id"] for r in gold] == [r["id"] for r in gold_again]
    assert len(sample) == 300 and len(gold) == 100 and len({r["id"] for r in sample}) == 300
    assert {r["id"] for r in gold} <= {r["id"] for r in sample}
    assert amostra.draw(rows, seed=2)[0] != sample
    # estrato de uma unidade nao some
    assert "99999999999999" in {r["id"] for r in sample}
    # proporcoes: candidato, segmento grande e natureza (implicita) perto da populacao
    for field, value in (("tem_candidato", "nao"), ("segmento", "s0"), ("natureza", "2062")):
        expected = sum(r[field] == value for r in rows) / len(rows)
        assert abs(sum(r[field] == value for r in sample) / 300 - expected) < 0.05, (field, value)
    # os pesos reconstroem a populacao e cada estrato
    assert sum(r["peso"] for r in sample) == pytest.approx(len(rows))
    assert sum(r["peso_gabarito"] for r in gold) == pytest.approx(len(rows))
    totals = Counter((r["segmento"], r["relevancia"], r["tem_candidato"]) for r in rows)
    for key, size in totals.items():
        assert sum(r["peso"] for r in sample
                   if (r["segmento"], r["relevancia"], r["tem_candidato"]) == key) == pytest.approx(size)


def test_alocacao_recusa_o_impossivel_e_menos_de_seis_segmentos():
    assert amostra.allocate({"a": 1, "b": 1000}, 10) == {"a": 1, "b": 9}
    with pytest.raises(ValueError):
        amostra.allocate({"a": 1, "b": 1, "c": 1}, 2)
    with pytest.raises(ValueError):
        amostra.allocate({"a": 3}, 4)
    with pytest.raises(ValueError, match="6 segmentos"):
        amostra.draw([r for r in population() if r["segmento"] in ("s0", "s1")])


def test_exclude_used_ids_removes_only_matching_population_rows():
    rows = [{"id": "a"}, {"id": "b"}, {"id": "c"}]
    kept, count = amostra.exclude_used_ids(rows, {"b", "missing"})
    assert [row["id"] for row in kept] == ["a", "c"]
    assert count == 1


def test_main_reads_exclusion_csv_and_reports_removed_count(tmp_path, monkeypatch, capsys):
    population_rows = [
        {"id": key, "tem_candidato": "sim", "segmento": "fixture"}
        for key in ("used-1", "keep-1", "used-2", "keep-2")
    ]
    exclusion_file = tmp_path / "used.csv"
    exclusion_file.write_text("id\nused-1\nused-2\nmissing\n", encoding="utf-8")
    monkeypatch.setattr(amostra, "population_from_db", lambda env: population_rows)
    captured = {}

    def fake_draw(rows, seed):
        captured["ids"] = [row["id"] for row in rows]
        return [], []

    monkeypatch.setattr(amostra, "draw", fake_draw)
    output = tmp_path / "sample.csv"
    gold = tmp_path / "gold.csv"
    assert amostra.main(["--excluir", str(exclusion_file), "--saida", str(output),
                         "--gabarito", str(gold)]) == 0
    summary = __import__("json").loads(output.with_suffix(".json").read_text(encoding="utf-8"))
    assert captured["ids"] == ["keep-1", "keep-2"]
    assert summary["excluidos"] == 2


def test_metricas_conferem_a_mao():
    rules = load_public_suffixes()
    sample = [{"id": str(i), "segmento": "x" if i < 4 else "y", "tem_candidato": "nao" if i == 5 else "sim",
               "peso": "1", "peso_gabarito": "3" if i < 4 else "1"} for i in range(7)]
    gold = [
        {"id": "0", "site": "https://www.loja.com.br/contato"},   # acerto
        {"id": "1", "site": "outra.com.br"},                      # errou o site
        {"id": "2", "site": metricas.NOT_FOUND},                  # afirmou site inexistente
        {"id": "3", "site": "tem.com.br"},                        # abstencao
        {"id": "4", "site": metricas.NOT_FOUND},                  # abstencao correta
        {"id": "5", "site": "instagram.com/loja_a"},              # plataforma: outra pagina
        {"id": "6", "site": ""},                                  # sem rotulo
    ]
    predictions = {"0": ["http://blog.loja.com.br/"], "1": ["https://errada.com.br"], "2": ["https://x.com.br"],
                   "5": ["https://instagram.com/loja_b"]}
    result = metricas.report(sample, gold, predictions, rules)
    total = result["total"]
    assert total["rotulados"] == 6 and result["sem_rotulo_ou_ilegivel"] == 1
    assert total["precisao"]["acertos"] == 1 and total["precisao"]["n"] == 4
    assert total["precisao"]["valor"] == pytest.approx(3 / 10)          # pesos 3,3,3,1
    assert total["recall"]["valor"] == pytest.approx(3 / 10)            # ouro com site: 0,1,3,5
    assert total["cobertura"]["valor"] == pytest.approx(10 / 14)
    assert total["abstencao"]["valor"] == pytest.approx(4 / 14)
    assert total["falso_positivo"]["acertos"] == 3
    assert total["afirmou_site_que_o_gabarito_nao_achou"] == 1
    assert result["segmentos"]["y"]["precisao"]["valor"] == 0
    assert result["fracao_sem_candidato"]["valor"] == pytest.approx(1 / 7)
    with pytest.raises(ValueError, match="subamostra"):
        metricas.report(sample, [{"id": "zz", "site": ""}], {}, rules)


def test_wilson_conhecido():
    got = metricas.wilson([(1.0, i < 8) for i in range(10)])
    assert got["valor"] == pytest.approx(0.8)
    assert got["ic95"] == pytest.approx([0.4902, 0.9433], abs=1e-4)
    assert metricas.wilson([])["valor"] is None


class _Rows:
    def __init__(self, rows):
        self.rows = rows
    def __enter__(self):
        return self
    def __exit__(self, *_):
        return False
    def execute(self, *_):
        return self
    def fetchall(self):
        return self.rows


def test_consultas_no_banco_descartavel(cluster, tmp_path, monkeypatch):  # noqa: F811
    import ics.importers.cnpj as importers
    from psycopg.rows import tuple_row

    fake = monkeypatch

    from ics.temporal import load_config

    _, connect = cluster
    with connect("postgres", "test_admin") as admin:
        admin.execute("CREATE DATABASE piloto TEMPLATE temporal_template OWNER dev_owner")
    with connect("piloto", "dev_app") as app:
        _config(app, tmp_path, load_config)
        company = _entity(app, "12345678", kind="pessoa_juridica")
        _record(app, company, "Empresa Inventada", JAN, attr="razao_social", effective=JAN)
        _record(app, company, "2062", JAN, attr="natureza_juridica", effective=JAN)
        ids = {}
        for key, situation, relevance in (("12345678000101", "02", "alta"), ("12345678000202", "08", "alta"),
                                          ("12345678000303", "02", "nao_aplicavel")):
            ids[key] = branch = _entity(app, key)
            for attr, value in (("situacao_cadastral", situation), ("relevancia_comercial", relevance),
                                ("segmento", "alimentacao"),
                                ("endereco", {"municipio": "7079", "tipo_logradouro": "RUA", "logradouro": "UM",
                                              "numero": "1", "bairro": "CENTRO", "cep": "13560000", "uf": "SP"})):
                _record(app, branch, value, JAN, attr=attr, effective=JAN)
            run = _run(app, "receita_cnpj")
            app.execute("""SELECT * FROM registrar_observacao(%s::bigint, 'rel_pessoa_juridica', NULL, 'receita_cnpj',
                           %s::date, %s::bigint, 'p1', 'e1', p_data_efetiva => %s::date,
                           p_valor_entity_id => %s::bigint)""", (branch, JAN, run, JAN, company))
            _publish(app, run)
        _record(app, ids["12345678000101"], "inventada.com.br", JAN, attr="dominio_email", effective=JAN)
        rows = app.cursor(row_factory=tuple_row).execute(amostra.POPULATION_SQL).fetchall()
        assert [row[0] for row in rows] == ["12345678000101"]
        _, branch, owner = rows[0]
        assert branch["dominio_email"] == "inventada.com.br" and owner["razao_social"] == "Empresa Inventada"
        marked = {**branch, "dominio_email": "compartilhado"}
        for facts, expected in ((branch, "sim"), (marked, "nao")):
            fake.setattr(importers, "app_connection", lambda env, f=facts: _Rows([("1", f, owner)]))
            row, = amostra.population_from_db("dev")
            assert row["tem_candidato"] == expected and row["logradouro"] == "RUA UM"

        branch_id = ids["12345678000101"]
        for url, states in (("https://a.example/", ["confirmado"]), ("https://b.example/", ["provavel", "nao_verificado"]),
                            ("https://c.example/", ["nao_verificado"])):
            for state in states:
                run = app.execute("""INSERT INTO ingestion_run
                    (fonte, url, metodo, sha256_origem, versao_codigo, versao_schema, estado)
                    VALUES (%s, %s, 'GET', %s, 't', '1', 'em_andamento') RETURNING id""",
                    (WEB, url, "a" * 64)).fetchone()["id"]
                _record(app, branch_id, {"estado": state, "url": url}, JAN, attr="site_titularidade", source=WEB,
                        effective=JAN, state=state, run=run)
                _publish(app, run)
        found = app.cursor(row_factory=tuple_row).execute(
            metricas.PREDICTIONS_SQL, (["12345678000101"],)).fetchall()
        assert found == [("12345678000101", "https://a.example/")]
