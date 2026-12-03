"""Comparação diferencial da 0105 em banco descartável e com dados sintéticos."""

from collections import Counter
from datetime import timedelta
from random import Random

import pytest
from psycopg import sql
from psycopg.types.json import Jsonb

from test_r12_simples import pending_sql, pytestmark  # noqa: F401
from test_schema_temporal import (  # noqa: F401
    APR, FEB, JAN, MAR, RECEITA, ROOT, WEB, _config, _cutoff, _entity,
    _publish, _record, _run, _seen, _snapshot, cluster,
)


SEED = 105_009_013
SEEDS = [Random(SEED + index).getrandbits(32) for index in range(3)]
ATTRS = ["nome", "alias"]


def _verification(app, observation, day, result, state):
    run = _run(app, WEB)
    app.execute(
        """INSERT INTO verification
           (observation_id, verificado_em, fonte, protocolo_versao, resultado, ingestion_run_id)
           VALUES (%s, %s, %s, 'p1', %s, %s)""",
        (observation, day, WEB, result, run),
    )
    if state == "publicado":
        _publish(app, run)
    elif state == "falho":
        app.execute("UPDATE ingestion_run SET estado = 'falhou' WHERE id = %s", (run,))


def _history(app, rng):
    """As ordens de referência, publicação e vigência coincidem por fonte."""
    entities = [_entity(app, f"{index:08d}000199") for index in range(12)]
    companies = [_entity(app, f"{index:08d}", kind="pessoa_juridica") for index in range(4)]
    run = _run(app, RECEITA)
    first = {
        entity: _record(app, entity, f"Inicial {rng.randrange(1000)}", JAN, run=run,
                        effective=JAN)["observation_id"]
        for entity in entities + companies
    }
    _publish(app, run)
    initial = _cutoff(app)

    states = ["publicado", "aberto", "falho"]
    verification_cases = {}
    for index, (result, state) in enumerate(
        (result, state) for result in ("confirmado", "divergente") for state in states
    ):
        entity = entities[4 + index]
        _verification(app, first[entity], FEB, result, state)
        verification_cases[f"verificacao_{result}_{state}"] = (
            entity, "nome", FEB if (result, state) == ("confirmado", "publicado") else JAN,
        )

    lot = _run(app, RECEITA)
    feb = _snapshot(app, FEB, run=lot, seen=entities[0])
    for branch in rng.sample(entities[1:4], k=2):
        _seen(app, branch, feb)
    _publish(app, lot)
    _snapshot(app, MAR, "lacuna")
    before_block = _cutoff(app)
    # O snapshot de abril vê a declaração de março mesmo antes da sua vigência.
    blocked = entities[0]
    lot = _run(app, RECEITA)
    for entity in [blocked, *rng.sample(entities[10:], k=2)]:
        _record(app, entity, f"Futuro {rng.randrange(1000)}", MAR, run=lot,
                effective=APR + timedelta(days=10))
    _publish(app, lot)
    _snapshot(app, APR, seen=blocked)

    corrected = entities[10]
    _record(app, corrected, "Corrigido", APR, effective=APR + timedelta(days=20),
            corrects=first[corrected])
    for entity, absence in zip(entities[10:], ("inexistente", "desconhecido")):
        _record(app, entity, None, APR, attr="alias", effective=APR, absence=absence)
    for entity in [blocked, *rng.sample(entities[1:], k=6)]:
        _record(app, entity, f"Web {rng.randrange(1000)}", FEB, source=WEB, effective=FEB)
    current = _cutoff(app)

    paths = {
        **verification_cases,
        "presenca_com_lacuna": (blocked, "nome", FEB),
        "presenca_pj_por_filial": (companies[0], "nome", APR),
        "declaracao_posterior_bloqueia": (blocked, "nome", FEB),
        "correcao": (corrected, "nome", None),
        "ausencia": (entities[10], "alias", None),
        "desconhecido": (entities[11], "alias", None),
        "multiplas_fontes": (entities[0], "nome", None),
    }
    return entities + companies, (initial, before_block, current), paths


def _random_history(app, rng, seed_index, *, compatible):
    base = JAN + timedelta(days=400 + (seed_index * 2 + int(compatible)) * 160)
    entities = [
        _entity(app, f"{(1 if compatible else 2) * 10000000 + seed_index * 1000 + i:08d}000199")
        for i in range(48)
    ]
    subjects = [
        _entity(app, f"{(1 if compatible else 2) * 10000000 + seed_index * 1000 + i:08d}",
                kind="pessoa_juridica") if rng.randrange(3) == 0 else branch
        for i, branch in enumerate(entities)
    ]
    pairs = [(entity, attr) for entity in subjects for attr in ATTRS]
    observations = {}
    cuts = []
    days = sorted(rng.sample(range(90), 10))
    order = days if compatible else rng.sample(days, len(days))
    for publication_index, day in enumerate(order):
        ref = base + timedelta(days=day)
        by_source = {source: _run(app, source) for source in (RECEITA, WEB)}
        snapshot = _snapshot(app, ref, "lacuna" if rng.randrange(4) == 0 else "completa",
                             run=by_source[RECEITA])
        app.execute(
            """INSERT INTO establishment_seen (entity_id, snapshot_id)
               SELECT e.id, s.id FROM unnest(%s::bigint[]) AS e(id)
               CROSS JOIN snapshot s WHERE s.id = %s AND s.cobertura <> 'lacuna'""",
            (rng.sample(entities, k=rng.randint(5, 30)), snapshot),
        )
        pending = []
        for entity, attr in rng.sample(pairs, k=rng.randint(40, 75)):
            source = rng.choice((RECEITA, WEB))
            key = entity, attr, source
            old = observations.get(key)
            corrects = old if old and rng.randrange(7) == 0 else None
            absence = rng.choice([None] * 8 + ["inexistente", "desconhecido"])
            effective = ref if compatible else base + timedelta(days=rng.randrange(150))
            result = _record(app, entity, None if absence else f"{publication_index}/{entity}/{attr}",
                             ref, attr=attr, source=source, effective=effective,
                             run=by_source[source], corrects=corrects, absence=absence)
            pending.append((key, result["observation_id"]))
        for source in rng.sample(list(by_source), k=2):
            run = by_source[source]
            for observation in rng.sample(list(observations.values()), k=min(20, len(observations))):
                app.execute(
                    """INSERT INTO verification
                       (observation_id, verificado_em, fonte, protocolo_versao, resultado, ingestion_run_id)
                       VALUES (%s, %s, %s, 'sorteado', %s, %s)""",
                    (observation, ref, source, rng.choice(("confirmado", "divergente")), run),
                )
            status = rng.choice(("publicado", "publicado", "publicado", "aberto", "falho"))
            if status == "publicado":
                _publish(app, run)
                observations.update((key, obs) for key, obs in pending if key[2] == source and obs)
            elif status == "falho":
                app.execute("UPDATE ingestion_run SET estado = 'falhou' WHERE id = %s", (run,))
            cuts.append(_cutoff(app))
    return subjects, cuts, base


def _boundary_history(app, owner, rng, probes, seed_index):
    first, block, later, gap = [
        JAN + timedelta(days=1600 + seed_index * 80 + d)
        for d in sorted(rng.sample(range(70), 4))
    ]
    start = first + timedelta(days=1)
    future = gap + timedelta(days=40)
    for label, key in zip(("presenca_no_bloqueio", "presenca_so_em_lacuna", "presenca_na_referencia"),
                          rng.sample(range(90000000, 99999999), k=3)):
        branch = _entity(app, f"{key}000199")
        entity = _entity(app, str(key), kind="pessoa_juridica") if rng.randrange(2) else branch
        _record(app, entity, label, first, effective=first)
        if label == "presenca_no_bloqueio":
            for ref in (block, later):
                _record(app, entity, ref.isoformat(), ref, effective=future)
        ref = {"presenca_no_bloqueio": block, "presenca_so_em_lacuna": gap,
               "presenca_na_referencia": first}[label]
        coverage = "lacuna" if label == "presenca_so_em_lacuna" else "completa"
        snapshot = _snapshot(app, ref, coverage)
        # Apenas no descartável: desafia a consulta com uma marca de presença legada,
        # inclusive em lacuna, que o gatilho atual já rejeita em ingestões novas.
        with owner.transaction():
            owner.execute("ALTER TABLE establishment_seen DISABLE TRIGGER establishment_seen_check")
            _seen(owner, branch, snapshot)
            owner.execute("ALTER TABLE establishment_seen ENABLE TRIGGER establishment_seen_check")
        _probe(probes, start, _cutoff(app), [entity], ["nome"], label)
        if label == "presenca_no_bloqueio":
            _probe(probes, start, _cutoff(app), [entity], ["nome"], "multiplos_bloqueios")


def _random_probes(probes, subjects, cuts, base, rng):
    dates = [base + timedelta(days=offset) for offset in rng.sample(range(160), k=12)]
    cuts = rng.sample(cuts, k=4)
    for _ in range(400):
        _probe(probes, rng.choice(dates), rng.choice(cuts),
               rng.sample(subjects, k=rng.randint(1, 5)),
               rng.choice([None, [], [rng.choice(ATTRS)], ATTRS]))


def _assert_presence_at_observation_reference(app, owner):
    # greatest() já inclui a referência da observação. Observe a contribuição da
    # presença antes desse máximo para distinguir >= de > nesta borda.
    definition = owner.execute("""
        SELECT pg_get_functiondef(
            'estado_em(date,timestamptz,text,bigint[],text[])'::regprocedure
        ) AS ddl
        """).fetchone()["ddl"]
    original = "greatest(h.referencia, v.referencia, p.referencia) AS confirmed"
    assert definition.count(original) == 1
    definition = definition.replace("FUNCTION public.estado_em(", "FUNCTION public.estado_em_presenca(")
    owner.execute(definition.replace(original, "p.referencia AS confirmed"), prepare=False)
    rows = app.execute("""
        SELECT p.id, p.dia, r.ultima_confirmacao
        FROM probes p
        CROSS JOIN LATERAL estado_em_presenca(p.dia, p.corte, NULL, p.entidades, p.atributos) r
        WHERE p.caminho = 'presenca_na_referencia'
        """).fetchall()
    assert len(rows) == len(SEEDS)
    assert all(r["ultima_confirmacao"] == r["dia"] - timedelta(days=1) for r in rows), rows


def _store_probes(app, probes):
    app.execute(
        """CREATE TEMP TABLE probes AS
           SELECT * FROM jsonb_to_recordset(%s) AS p(
               id int, dia date, corte timestamptz, entidades bigint[],
               atributos text[], caminho text)""",
        (Jsonb(probes),),
    )


def _results(app, table, function, *, filtered):
    if not filtered:
        app.execute(sql.SQL("""
            CREATE TEMP TABLE {} AS
            WITH dates AS (SELECT DISTINCT dia, corte FROM probes),
            states AS MATERIALIZED (
                SELECT d.*, e.* FROM dates d CROSS JOIN LATERAL estado_em(d.dia, d.corte, NULL) e
            )
            SELECT p.id, to_jsonb(e) - 'dia' - 'corte' AS resultado
            FROM probes p JOIN states e USING (dia, corte)
            WHERE (p.entidades IS NULL OR e.entity_id = ANY(p.entidades))
              AND (p.atributos IS NULL OR e.atributo = ANY(p.atributos))
            """).format(sql.Identifier(table)))
        return
    app.execute(sql.SQL("""
        CREATE TEMP TABLE {} AS
        SELECT p.id, to_jsonb(e) AS resultado FROM probes p
        CROSS JOIN LATERAL {}(p.dia, p.corte, NULL, p.entidades, p.atributos) e
        """).format(sql.Identifier(table), sql.Identifier(function)))


def _assert_equal(app, left, right):
    diff = app.execute(sql.SQL("""
        WITH a AS (SELECT id, resultado FROM {}),
             b AS (SELECT id, resultado FROM {}),
             missing AS (SELECT * FROM a EXCEPT ALL SELECT * FROM b),
             extra AS (SELECT * FROM b EXCEPT ALL SELECT * FROM a)
        SELECT 'faltando' AS lado, p.*, d.resultado FROM missing d JOIN probes p USING (id)
        UNION ALL
        SELECT 'extra' AS lado, p.*, d.resultado FROM extra d JOIN probes p USING (id)
        ORDER BY id, lado LIMIT 5
        """).format(sql.Identifier(left), sql.Identifier(right))).fetchall()
    assert not diff, f"seed={SEED}, {left} vs {right}: {diff}"


def _probe(probes, day, cutoff, entities, attrs, path=None):
    probes.append(dict(id=len(probes), dia=day.isoformat(), corte=cutoff.isoformat(),
                       entidades=entities, atributos=attrs, caminho=path))


def test_estado_em_diferencial(cluster, pending_sql, tmp_path):
    from ics.temporal import load_config

    rng = Random(SEED)
    _, connect = cluster
    name = "r12_diferencial"
    with connect("postgres", "test_admin") as admin:
        admin.execute("CREATE DATABASE r12_diferencial TEMPLATE temporal_template OWNER dev_owner")
    with connect(name, "dev_app") as app, connect(name, "dev_owner") as owner:
        app.execute("SET jit = off")
        _config(app, tmp_path, load_config)
        entities, cuts, paths = _history(app, rng)
        probes = []
        for _ in range(2400):
            _probe(probes, JAN + timedelta(days=rng.randrange(125)), rng.choice(cuts),
                   rng.choice([None, [], rng.sample(entities, k=rng.randint(1, 4))]),
                   rng.choice([None, [], [rng.choice(ATTRS)], ATTRS]))
        for path, (entity, attr, _) in paths.items():
            day, cutoff = APR + timedelta(days=25), cuts[-1]
            if path == "presenca_com_lacuna":
                day, cutoff = MAR, cuts[1]
            elif path in {"declaracao_posterior_bloqueia", "presenca_pj_por_filial"}:
                day = APR
            for _ in range(12):
                _probe(probes, day + timedelta(days=rng.randrange(5)), cutoff,
                       [entity], [attr], path)

        for index, seed in enumerate(SEEDS):
            rng_history = Random(seed)
            _random_probes(probes, *_random_history(app, rng_history, index, compatible=True),
                           rng_history)
        _store_probes(app, probes)
        _results(app, "original_0103", "estado_em", filtered=False)

        # A segunda história inclui as duas divergências intencionais com a 0103.
        late = _entity(app, "80000001000199")
        _record(app, late, "Referência recente", MAR, effective=FEB)
        _record(app, late, "Carga atrasada", JAN, effective=JAN)
        may = APR + timedelta(days=30)
        _snapshot(app, may, seen=late)
        option = _entity(app, "80000002", kind="pessoa_juridica")
        _record(app, option, False, APR, attr="opcao_simples", effective=MAR,
                evidence_ref=f"receita:opcao-desde:{FEB}")
        latest = _cutoff(app)
        extra = []
        for _ in range(1200):
            _probe(extra, JAN + timedelta(days=rng.randrange(125)), latest,
                   rng.choice([None, [late], [option], [late, option]]),
                   rng.choice([None, ["nome"], ["opcao_simples"]]))
        for _ in range(12):
            _probe(extra, may + timedelta(days=rng.randrange(30)), latest,
                   [late], ["nome"], "referencia_antiga_publicada_depois")
            _probe(extra, FEB + timedelta(days=rng.randrange((MAR - FEB).days)), latest,
                   [option], ["opcao_simples"], "intervalo_simples")
        for index, seed in enumerate(SEEDS):
            rng_history = Random(seed)
            _random_probes(extra, *_random_history(app, rng_history, index, compatible=False),
                           rng_history)
            _boundary_history(app, owner, rng_history, extra, index)
        with owner.transaction():
            owner.execute(pending_sql, prepare=False)
            owner.execute((ROOT / "tests/sql_oraculo_estado_em_linha.sql").read_text(
                encoding="utf-8-sig"), prepare=False)
            owner.execute("GRANT EXECUTE ON FUNCTION estado_em_linha(date, timestamptz, text, bigint[], text[]) TO dev_app")

        _results(app, "nova_compat", "estado_em", filtered=True)
        _assert_equal(app, "original_0103", "nova_compat")
        app.execute(
            """INSERT INTO probes
               SELECT id + %s, dia, corte, entidades, atributos, caminho
               FROM jsonb_to_recordset(%s) AS p(
                   id int, dia date, corte timestamptz, entidades bigint[],
                   atributos text[], caminho text)""", (len(probes), Jsonb(extra)),
        )
        _results(app, "oraculo", "estado_em_linha", filtered=True)
        _results(app, "nova_0105", "estado_em", filtered=True)
        _assert_equal(app, "oraculo", "nova_0105")
        _assert_presence_at_observation_reference(app, owner)

        expected = {
            "correcao": ("valor", "Corrigido"),
            "ausencia": ("ausencia", "inexistente"),
            "desconhecido": ("ausencia", "desconhecido"),
            "multiplas_fontes": ("conflito", True),
            "referencia_antiga_publicada_depois": ("valor", "Referência recente"),
            "intervalo_simples": ("valor", True),
        }
        counts = Counter()
        for row in app.execute("""
            SELECT p.caminho, e.resultado FROM probes p JOIN nova_0105 e USING (id)
            WHERE p.caminho IS NOT NULL
            """):
            path, result = row["caminho"], row["resultado"]
            confirmation = paths[path][2] if path in paths else None
            if path == "referencia_antiga_publicada_depois":
                confirmation = may
            if confirmation is not None:
                assert result["ultima_confirmacao"] == confirmation.isoformat(), (SEED, path, result)
            if path in expected:
                key, value = expected[path]
                assert result[key] == value, (SEED, path, result)
            counts[path] += 1
        counts.update({
            "datas_distintas": len({p["dia"] for p in probes + extra}),
            "cortes_distintos": len({p["corte"] for p in probes + extra}),
            "filtro_entidade": sum(bool(p["entidades"]) for p in probes + extra),
            "filtro_atributo": sum(bool(p["atributos"]) for p in probes + extra),
            "ambos_filtros": sum(bool(p["entidades"] and p["atributos"]) for p in probes + extra),
        })
        boundaries = {"presenca_no_bloqueio", "multiplos_bloqueios", "presenca_so_em_lacuna",
                      "presenca_na_referencia"}
        print(f"seed={SEED}; derivadas={SEEDS}; 576 pares sorteados; "
              f"0103={len(probes)}; 0105 linha a linha={len(probes) + len(extra)}; {dict(counts)}")
        assert all(counts[path] == 12 for path in paths.keys() | expected.keys()), (SEED, counts)
        assert all(counts[path] == len(SEEDS) for path in boundaries), (SEED, counts)
        assert all(counts.values()), (SEED, counts)
