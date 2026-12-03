"""Contrato F1-10 com polígonos sintéticos e PostgreSQL descartável."""

import csv
import hashlib
import json
import re
import sqlite3
import struct
from contextlib import closing
from datetime import date

import psycopg
import pytest
from psycopg import sql

from test_schema_temporal import _config, _entity, _publish, _record, _run, cluster  # noqa: F401


REF = date(2026, 10, 14)
DIGEST = "a" * 64
MUNICIPALITY = "3548906"
GEOCODE = "geocode_cnefe"
SOURCE = "territorio_v1"


def _square(left, right, bottom=0, top=1):
    return (
        f"MULTIPOLYGON ((({left} {bottom}, {right} {bottom}, {right} {top}, "
        f"{left} {top}, {left} {bottom})))"
    )


SECTORS = [
    {"cd_setor": "002", "cd_bairro": None, "wkt": _square(1, 2)},
    {"cd_setor": "001", "cd_bairro": "B1", "wkt": _square(0, 1)},
    {"cd_setor": "003", "cd_bairro": None, "wkt": _square(3, 4)},
]
NEIGHBORHOODS = [
    {"cd_bairro": "B1", "nome": "Jardim São João", "wkt": _square(0, 1)},
    {"cd_bairro": "B2", "nome": "Vila Azul", "wkt": _square(1, 2)},
    {"cd_bairro": "B3", "nome": "Jardim São Pedro", "wkt": _square(5, 6)},
    {"cd_bairro": "B4", "nome": "JD São Pedro", "wkt": _square(6, 7)},
]


@pytest.fixture
def api():
    from ics.geo import territorio

    return territorio


@pytest.fixture
def territory_db(api, cluster, request, tmp_path):
    from ics.temporal import load_config

    _, connect = cluster
    name = "territory_" + hashlib.sha256(request.node.nodeid.encode()).hexdigest()[:12]
    with connect("postgres", "test_admin") as admin:
        admin.execute(sql.SQL("CREATE DATABASE {} TEMPLATE temporal_template OWNER dev_owner").format(
            sql.Identifier(name),
        ))
    with connect(name, "dev_app") as app, connect(name, "dev_owner") as owner:
        _config(app, tmp_path, load_config)
        yield app, owner


@pytest.fixture
def loaded(api, territory_db):
    app, _ = territory_db
    api.carregar(app, DIGEST, SECTORS, NEIGHBORHOODS)
    return app


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        (None, ""), ("   ", ""), ("  jd   São   João ", "JARDIM SAO JOAO"),
        ("jard São João", "JARDIM SAO JOAO"), ("vl Azul", "VILA AZUL"),
        ("pq das Árvores", "PARQUE DAS ARVORES"),
        ("prq das Árvores", "PARQUE DAS ARVORES"),
        ("res das Flores", "RESIDENCIAL DAS FLORES"),
        ("cj das Flores", "CONJUNTO DAS FLORES"), ("conj União", "CONJUNTO UNIAO"),
        ("PRQZ Azul", "PRQZ AZUL"), ("Centro  Velho", "CENTRO VELHO"),
    ],
)
def test_normaliza_bairro(api, name, expected):
    assert api.normalize_bairro(name) == expected


def test_carrega_poligonos_4326_sem_duplicar(api, loaded):
    api.carregar(loaded, DIGEST, SECTORS, NEIGHBORHOODS)
    sectors = loaded.execute(
        """SELECT cd_setor, cd_bairro, ST_SRID(geom) AS srid, GeometryType(geom) AS tipo
           FROM territorio_setor WHERE fonte_sha256 = %s ORDER BY cd_setor""", (DIGEST,),
    ).fetchall()
    assert sectors == [
        {"cd_setor": sector, "cd_bairro": neighborhood, "srid": 4326, "tipo": "MULTIPOLYGON"}
        for sector, neighborhood in [("001", "B1"), ("002", None), ("003", None)]
    ]
    neighborhoods = loaded.execute(
        """SELECT cd_bairro, nome_normalizado, ST_SRID(geom) AS srid
           FROM territorio_bairro WHERE fonte_sha256 = %s ORDER BY cd_bairro""", (DIGEST,),
    ).fetchall()
    assert neighborhoods == [
        {"cd_bairro": key, "nome_normalizado": normalized, "srid": 4326}
        for key, normalized in [
            ("B1", "JARDIM SAO JOAO"), ("B2", "VILA AZUL"),
            ("B3", "JARDIM SAO PEDRO"), ("B4", "JARDIM SAO PEDRO"),
        ]
    ]


@pytest.mark.parametrize(
    ("lon", "lat", "raw_name", "expected"),
    [
        (0.5, 0.5, "VL Azul", ("ponto_setor", "001", "B1", "Jardim São João")),
        (1.5, 0.5, "JD São João", ("ponto_setor", "002", "B2", "Vila Azul")),
        (3.5, 0.5, "VL Azul", ("ponto_setor", "003", None, None)),
        (10, 10, "  vl   azúl  ", ("nome_bairro", None, "B2", "Vila Azul")),
        (None, None, "JD São João", ("nome_bairro", None, "B1", "Jardim São João")),
        (None, None, "JD São Pedro", ("nao_localizado", None, None, None)),
        (None, None, None, ("nao_localizado", None, None, None)),
        (10, 10, "Bairro Inexistente", ("nao_localizado", None, None, None)),
    ],
    ids=[
        "setor-e-bairro", "bairro-por-poligono", "setor-sem-bairro",
        "fora-com-nome", "sem-ponto-com-nome", "nome-ambiguo", "sem-ponto-sem-nome",
        "fora-sem-casamento",
    ],
)
def test_atribui_ponto_ou_nome_sem_usar_proximidade(api, loaded, lon, lat, raw_name, expected):
    assignment, = api.atribuir(
        loaded, DIGEST, [{"entity_id": 42, "lon": lon, "lat": lat, "bairro_cnpj": raw_name}],
    )
    assert assignment["entity_id"] == 42
    assert tuple(assignment[field] for field in ("nivel", "cd_setor", "cd_bairro", "bairro")) == expected
    assert not assignment["borda"]


def test_ponto_na_borda_compartilhada_usa_menor_setor(api, loaded):
    result = api.atribuir(loaded, DIGEST, [
        {"entity_id": 1, "lon": 1, "lat": 0.5, "bairro_cnpj": "VL Azul"},
        {"entity_id": 2, "lon": 0, "lat": 0.5, "bairro_cnpj": None},
    ])
    by_id = {item["entity_id"]: item for item in result}
    assert set(by_id) == {1, 2}
    assert by_id[1]["borda"] is True
    assert (by_id[1]["nivel"], by_id[1]["cd_setor"], by_id[1]["cd_bairro"]) == (
        "ponto_setor", "001", "B1",
    )
    assert (by_id[2]["nivel"], by_id[2]["cd_setor"]) == ("ponto_setor", "001")


def _seed_establishment(
    app, key, *, bairro="Centro", municipality="7079", status="02", point=None, geo_source=GEOCODE,
    geo_state="provavel",
):
    entity = _entity(app, key)
    raw = _run(app, "receita_cnpj")
    address = _record(app, entity, {
        "logradouro": "Rua Sintética", "numero": "12", "bairro": bairro,
        "cep": "13560000", "municipio": municipality, "uf": "SP",
    }, REF, attr="endereco", run=raw)["observation_id"]
    _record(app, entity, status, REF, attr="situacao_cadastral", run=raw)
    _publish(app, raw)
    if point is not None:
        run = _run(app, geo_source)
        lon, lat = point
        app.execute(
            """SELECT * FROM registrar_observacao(
                   %s::bigint, 'geo', NULL::jsonb, %s, %s, %s::bigint, 'p1', 'e1',
                   p_estado => %s, p_valor_geom => ST_SetSRID(ST_MakePoint(%s, %s), 4326),
                   p_origem_observation_id => %s::bigint)""",
            (entity, geo_source, REF, run, geo_state, lon, lat, address),
        )
        _record(app, entity, {"nivel": "numero_exato"}, REF, attr="geo_casamento",
                source=geo_source, run=run, state=geo_state)
        _publish(app, run)
    return entity


def _territory_observations(app):
    return app.execute(
        """SELECT o.id, o.entity_id, o.valor, o.estado, o.ausencia, o.referencia, r.estado AS lote,
                  r.publicado_em, o.protocolo_versao, o.extrator_versao
           FROM observation o JOIN ingestion_run r ON r.id = o.ingestion_run_id
           WHERE o.fonte = %s AND o.atributo = 'territorio' ORDER BY o.id""", (SOURCE,),
    ).fetchall()


def _call_as_app(app, operation, *args):
    with psycopg.connect(app.info.dsn, autocommit=True) as conn:
        return operation(conn, DIGEST, *args, data=REF)


def test_run_classifica_ativos_em_sao_carlos_e_nao_duplica(api, loaded):
    by_point = _seed_establishment(loaded, "AB12CD34000199", bairro="VL Azul", point=(0.5, 0.5),
                                   geo_state="confirmado")
    by_name = _seed_establishment(loaded, "AB12CD34000288", bairro="VL Azul",
                                  point=(0.5, 0.5), geo_source="site_sintetico")
    not_found = _seed_establishment(loaded, "AB12CD34000377", bairro="Jardim São Pedro")
    _seed_establishment(loaded, "AB12CD34000466", bairro="VL Azul", municipality="1234")
    _seed_establishment(loaded, "AB12CD34000555", bairro="VL Azul", status="08")

    _call_as_app(loaded, api.run)
    saved = _territory_observations(loaded)
    by_entity = {row["entity_id"]: row for row in saved}
    assert len(saved) == len(by_entity) == 3
    assert set(by_entity) == {by_point, by_name, not_found}
    assert by_entity[by_point]["valor"] == {
        "nivel": "ponto_setor", "cd_setor": "001", "cd_bairro": "B1", "bairro": "Jardim São João",
    }
    assert by_entity[by_point]["estado"] == "confirmado"
    assert by_entity[by_name]["valor"] == {
        "nivel": "nome_bairro", "cd_setor": None, "cd_bairro": "B2", "bairro": "Vila Azul",
    }
    assert by_entity[by_name]["estado"] == "provavel"
    absent = by_entity[not_found]
    assert (absent["valor"], absent["estado"], absent["ausencia"]) == (None, "nao_localizado", "nao_informado")
    assert all(row["referencia"] == REF and row["lote"] == "concluida" and row["publicado_em"] for row in saved)
    assert all(row["protocolo_versao"] and row["extrator_versao"] for row in saved)
    _call_as_app(loaded, api.run)
    assert _territory_observations(loaded) == saved


def test_erro_no_run_deixa_ingestion_run_falho_e_nao_publicado(api, loaded, territory_db):
    _, owner = territory_db
    _seed_establishment(loaded, "AB12CD34000199", bairro="VL Azul")
    owner.execute(
        """CREATE FUNCTION falha_territorial_sintetica() RETURNS trigger LANGUAGE plpgsql AS $$
           BEGIN
               RAISE EXCEPTION 'falha sintética territorial';
           END $$"""
    )
    owner.execute(
        """CREATE TRIGGER aaa_falha_territorial BEFORE INSERT ON observation
           FOR EACH ROW WHEN (NEW.fonte = 'territorio_v1')
           EXECUTE FUNCTION falha_territorial_sintetica()"""
    )
    with pytest.raises((psycopg.Error, RuntimeError), match="falha sintética territorial"):
        _call_as_app(loaded, api.run)
    runs = loaded.execute(
        "SELECT estado, publicado_em, erro FROM ingestion_run WHERE fonte = %s", (SOURCE,),
    ).fetchall()
    run, = runs
    assert (run["estado"], run["publicado_em"]) == ("falhou", None)
    assert "falha sintética territorial" in run["erro"]
    assert _territory_observations(loaded) == []


def _geometry_types(data):
    if isinstance(data, dict):
        if isinstance(data.get("type"), str):
            yield data["type"]
        for value in data.values():
            yield from _geometry_types(value)
    elif isinstance(data, list):
        for value in data:
            yield from _geometry_types(value)


def test_exportacao_nao_expoe_pontos_nem_cnpj(api, territory_db, tmp_path):
    app, _ = territory_db
    api.carregar(app, DIGEST, [{**sector, "cd_bairro": None} for sector in SECTORS], [])
    cases = [
        ("VL Azul", "001", "restaurantes", "02"),
        ("  víla   azul  ", "001", "restaurantes", "02"),
        ("Centro", "001", "padarias", "02"),
        ("Zona Sul", "002", "restaurantes", "02"),
        ("JD São João", "002", None, "02"),
        ("VL Azul", None, "restaurantes", "02"),
        ("", None, None, "02"),
        ("Centro", "001", "padarias", "08"),
    ]
    keys = []
    for index, (bairro, sector, segment, status) in enumerate(cases, 1):
        key = f"AB12CD34{index:04d}99"
        keys.append(key)
        point = {"001": (0.5, 0.5), "002": (1.5, 0.5)}.get(sector)
        entity = _seed_establishment(app, key, bairro=bairro, point=point, status=status)
        if sector:
            _record(app, entity, {
                "nivel": "ponto_setor", "cd_setor": sector, "cd_bairro": None, "bairro": None,
            }, REF, attr="territorio", source=SOURCE, state="provavel")
        else:
            _record(app, entity, None, REF, attr="territorio", source=SOURCE,
                    state="nao_localizado", absence="nao_informado")
        if segment:
            _record(app, entity, segment, REF, attr="segmento", source="classificador_v1",
                    state="provavel")

    output = tmp_path / "mapa"
    output.mkdir()
    _call_as_app(app, api.exportar, output)
    geojson = json.loads((output / "setores.geojson").read_text(encoding="utf-8"))
    assert geojson["type"] == "FeatureCollection"
    assert not {"Point", "MultiPoint"}.intersection(_geometry_types(geojson))
    assert all(feature["geometry"]["type"] in {"Polygon", "MultiPolygon"} for feature in geojson["features"])
    expected = {
        "001": (3, {"restaurantes": 2, "padarias": 1}, "VILA AZUL"),
        "002": (2, {"restaurantes": 1, "nao_classificado": 1}, "JARDIM SAO JOAO"),
        "003": (0, {}, None),
    }
    assert len(geojson["features"]) == len(expected)
    actual = {}
    for feature in geojson["features"]:
        props = feature["properties"]
        assert props["bairro_rotulo"] == "declarado no CNPJ"
        assert props["bairro_estado"] == "provavel"
        actual[props["cd_setor"]] = (props["total"], props["por_segmento"], props["bairro_declarado"])
    assert actual == expected

    script = (output / "dados.js").read_text(encoding="utf-8")
    lhs, separator, value = script.partition("=")
    assert separator and lhs.strip() == "window.DADOS"
    assert json.loads(value.strip().removesuffix(";")) == geojson

    with (output / "bairro_segmento.csv").open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == ["bairro", "origem", "segmento", "quantidade"]
        rows = list(reader)
    assert all(row["origem"] == "declarado no CNPJ" for row in rows)
    assert len(rows) == 5
    assert {(row["bairro"], row["segmento"]): int(row["quantidade"]) for row in rows} == {
        ("VILA AZUL", "restaurantes"): 3,
        ("CENTRO", "padarias"): 1,
        ("ZONA SUL", "restaurantes"): 1,
        ("JARDIM SAO JOAO", "nao_classificado"): 1,
        ("nao_informado", "nao_classificado"): 1,
    }

    for path in output.rglob("*"):
        if not path.is_file():
            continue
        data = path.read_text(encoding="utf-8")
        assert not re.search(r'"type"\s*:\s*"(?:Multi)?Point"', data)
        assert not re.search(r'"cnpj"\s*:', data, re.IGNORECASE)
        for key in keys:
            assert key not in data
            assert f"{key[:2]}.{key[2:5]}.{key[5:8]}/{key[8:12]}-{key[12:]}" not in data
            assert f"**.***.{key[5:8]}/{key[8:12]}-**" not in data


def _polygon_wkb(left):
    coords = [(left, 0), (left + 1, 0), (left + 1, 1), (left, 1), (left, 0)]
    return struct.pack("<BIII", 1, 3, 1, len(coords)) + b"".join(
        struct.pack("<dd", x, y) for x, y in coords
    )


def _gpkg_geometry(wkb, *, envelope=None):
    flags = 1 if envelope is None else 3  # little endian, com envelope XY opcional.
    return (b"GP" + struct.pack("<BBi", 0, flags, 4674)
            + (struct.pack("<dddd", *envelope) if envelope is not None else b"") + wkb)


def test_extrai_gpkg_por_cd_mun_e_remove_cabecalho_com_ou_sem_envelope(api, tmp_path):
    path = tmp_path / "setores.gpkg"
    expected = {"001": _polygon_wkb(0), "002": _polygon_wkb(2)}
    with closing(sqlite3.connect(path)) as conn, conn:
        conn.executescript(
            """PRAGMA application_id = 1196444487;
               CREATE TABLE gpkg_spatial_ref_sys (
                   srs_name TEXT, srs_id INTEGER PRIMARY KEY, organization TEXT,
                   organization_coordsys_id INTEGER, definition TEXT, description TEXT);
               INSERT INTO gpkg_spatial_ref_sys VALUES ('SIRGAS 2000', 4674, 'EPSG', 4674, 'undefined', '');
               CREATE TABLE gpkg_contents (
                   table_name TEXT PRIMARY KEY, data_type TEXT, identifier TEXT,
                   description TEXT, last_change TEXT, min_x REAL, min_y REAL, max_x REAL, max_y REAL,
                   srs_id INTEGER);
               CREATE TABLE gpkg_geometry_columns (
                   table_name TEXT, column_name TEXT, geometry_type_name TEXT, srs_id INTEGER, z INTEGER, m INTEGER);
               CREATE TABLE setores (
                   fid INTEGER PRIMARY KEY, CD_MUN TEXT, CD_SETOR TEXT, CD_BAIRRO TEXT, NM_BAIRRO TEXT, geom BLOB);
               INSERT INTO gpkg_contents (table_name, data_type, identifier, srs_id)
                   VALUES ('setores', 'features', 'setores', 4674);
               INSERT INTO gpkg_geometry_columns VALUES ('setores', 'geom', 'POLYGON', 4674, 0, 0);"""
        )
        conn.executemany(
            "INSERT INTO setores (CD_MUN, CD_SETOR, CD_BAIRRO, NM_BAIRRO, geom) VALUES (?, ?, ?, ?, ?)",
            [
                (MUNICIPALITY, "001", "B1", "Jardim São João", _gpkg_geometry(expected["001"])),
                (MUNICIPALITY, "002", None, None, _gpkg_geometry(expected["002"], envelope=(2, 3, 0, 1))),
                ("3550308", "003", "B3", "Fora do recorte", _gpkg_geometry(_polygon_wkb(5))),
            ],
        )

    rows = api._extract_gpkg_municipality(path, MUNICIPALITY)
    assert len(rows) == 2
    assert all(item["CD_MUN"] == MUNICIPALITY and item["SRID"] == 4674 for item in rows)
    assert {item["CD_SETOR"]: bytes.fromhex(item["WKB_HEX"]) for item in rows} == expected
    assert {item["CD_SETOR"]: item["CD_BAIRRO"] for item in rows} == {"001": "B1", "002": None}


def test_main_repassa_senha_para_postgres_catalog(api, monkeypatch, tmp_path):
    from psycopg.conninfo import conninfo_to_dict

    captured = {}

    class _FakeInfo:
        dsn = "host=127.0.0.1 port=5432 dbname=ics_dev user=dev_app"
        password = "segredo-teste"

    class _FakeCursor:
        def fetchone(self):
            return ("public.territorio_setor",)

    class _FakeConn:
        info = _FakeInfo()

        def execute(self, sql, params=None):
            return _FakeCursor()

    class _FakeCatalog:
        def __init__(self, dsn):
            captured["dsn"] = dsn

    class _FakeStorage:
        def __init__(self, catalog):
            captured["catalog"] = catalog

        def put(self, payload, *, group, reproducible):
            import hashlib
            return hashlib.sha256(payload).hexdigest()

    monkeypatch.setenv("ICS_STORAGE_ROOT", str(tmp_path / "evidence"))
    monkeypatch.setattr(api, "PostgresCatalog", _FakeCatalog)
    monkeypatch.setattr(api, "StorageManager", _FakeStorage)
    monkeypatch.setattr(api, "_download_and_clip", lambda fetcher, url, tmp_dir, filename: ([], DIGEST))
    monkeypatch.setattr(api, "carregar", lambda conn, sha, setores, bairros: {"setores": 0, "bairros": 0})
    monkeypatch.setattr(api, "run", lambda conn, sha: {"run_id": 1, "sha256": sha, "total": 0, "por_nivel": {}, "por_bairro": {}})

    result = api.main(["--env", "dev"], fetcher=object(), conn=_FakeConn())
    assert result["run_id"] == 1
    assert "dsn" in captured
    assert conninfo_to_dict(captured["dsn"]).get("password") == "segredo-teste"
