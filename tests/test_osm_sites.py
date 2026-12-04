from datetime import date, datetime, timezone
from hashlib import md5, sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import uuid

import osmium
import pytest
from psycopg import sql
from psycopg.rows import tuple_row
from psycopg.types.json import Jsonb

import ics.osm_sites as module
from ics.fetch import FetchError, Fetcher
from ics.osm_sites import extract_pois, match_candidate, normalize_site_url

pytest_plugins = ["test_schema_temporal"]


def test_extracts_small_pbf_without_phone_or_email(tmp_path: Path):
    pbf = tmp_path / "fixture.osm.pbf"
    with osmium.SimpleWriter(str(pbf)) as writer:
        writer.add_node(osmium.osm.mutable.Node(
            id=1, version=1, location=(-47.88, -22.01),
            tags={"name": "Mercado São Carlos", "shop": "supermarket",
                  "website": "example.org", "addr:street": "Rua Um",
                  "addr:housenumber": "10", "addr:phone": "+55 16 0000-0000",
                  "addr:email": "private@example.org"},
        ))
        writer.add_node(osmium.osm.mutable.Node(
            id=2, version=1, location=(-47.0, -22.0),
            tags={"name": "Fora do recorte", "shop": "supermarket"},
        ))
    polygon_index = module._polygon_index(module._parse_wkt_polygons([
        "POLYGON ((-48 -23, -47.5 -23, -47.5 -21, -48 -21, -48 -23))"
    ]))
    rows = extract_pois(pbf, (-48.0, -23.0, -47.5, -21.0), index_path=tmp_path / "locations.data",
                        polygon_index=polygon_index)
    assert len(rows) == 1
    assert "addr:phone" not in rows[0]["tags"] and "addr:email" not in rows[0]["tags"]
    assert rows[0]["osm_id"] == 1


def test_extracts_by_sector_polygon_not_its_bounding_box(tmp_path: Path):
    from ics.osm_sites import _inside_polygons, _parse_wkt_polygons, _polygon_index

    polygon = _parse_wkt_polygons([
        "POLYGON ((0 0, 4 0, 4 4, 0 4, 0 0), (1 1, 3 1, 3 3, 1 3, 1 1))",
        "MULTIPOLYGON (((5 0, 6 0, 6 1, 5 1, 5 0)))",
    ])
    index = _polygon_index(polygon)
    assert _inside_polygons((0, 2), index)  # boundary is included
    assert _inside_polygons((0.5, 0.5), index)
    assert not _inside_polygons((2, 2), index)  # hole
    assert not _inside_polygons((4.5, 2), index)  # within global bounds, outside all sectors
    assert _inside_polygons((5.5, 0.5), index)  # second multipolygon component

    pbf = tmp_path / "polygon.osm.pbf"
    with osmium.SimpleWriter(str(pbf)) as writer:
        writer.add_node(osmium.osm.mutable.Node(id=1, version=1, location=(0.5, 0.5),
                                              tags={"name": "Dentro", "shop": "bakery"}))
        writer.add_node(osmium.osm.mutable.Node(id=2, version=1, location=(2, 2),
                                              tags={"name": "Buraco", "shop": "bakery"}))
        writer.add_node(osmium.osm.mutable.Node(id=3, version=1, location=(4.5, 2),
                                              tags={"name": "Fora no bbox", "shop": "bakery"}))
    rows = extract_pois(pbf, (0, 0, 6, 4), index_path=tmp_path / "polygon-locations.data",
                        polygon_index=index)
    assert [row["osm_id"] for row in rows] == [1]


def test_exact_address_match_and_site_normalization():
    poi = {"osm_type": "n", "osm_id": 123, "geom": (-47.88, -22.01),
           "tags": {"name": "Mercado São Carlos", "shop": "supermarket", "addr:housenumber": "10"}}
    result = match_candidate({"point": (-47.88, -22.01), "numero": "10", "nome_fantasia": "Mercado Sao Carlos",
                              "segmento": "supermercados"}, [poi])
    assert result["status"] == "provavel" and result["level"] == "exato" and result["segment_match"]
    assert normalize_site_url("EXAMPLE.org/?utm_source=osm") == "https://example.org/"


@pytest.mark.parametrize("env", ("dev", "lab"))
def test_stage_only_stores_clip_without_opening_postgres(monkeypatch, env):
    import hashlib

    record = {"osm_type": "n", "osm_id": 1, "osm_version": 1,
              "extract_date": date(2026, 12, 1), "geom": (-47.88, -22.01),
              "tags": {"name": "Loja Teste", "shop": "supermarket", "website": "example.org"}}

    def download(_fetcher, _url, path):
        path.write_bytes(b"synthetic pbf")
        return hashlib.sha256(b"synthetic pbf").hexdigest(), len(b"synthetic pbf")

    class Storage:
        def __init__(self):
            self.objects = []

        def put(self, data, *, group, reproducible):
            digest = hashlib.sha256(data).hexdigest()
            self.objects.append((data, group, reproducible))
            return digest

    storage = Storage()
    monkeypatch.setattr(module, "download_pbf", download)
    monkeypatch.setattr(module, "_read_osm_records", lambda *_args: [record])
    monkeypatch.setattr(module, "app_connection", lambda *_args: pytest.fail("PostgreSQL não deve ser aberto"))
    report = module.main(["--env", env, "--stage-only"], fetcher=object(), storage=storage,
                         polygon_wkts=["POLYGON ((-48 -23, -47.5 -23, -47.5 -21, -48 -21, -48 -23))"])
    assert report["staged_only"] and report["features"] == 1
    assert len(storage.objects) == 2 and all(obj[2] for obj in storage.objects)


def test_stage_only_never_stores_before_full_pyosmium_read(monkeypatch):
    def corrupt_download(_fetcher, _url, path):
        path.write_bytes(b"truncated PBF")
        return sha256(b"truncated PBF").hexdigest(), len(b"truncated PBF")

    def failed_read(*_args):
        raise RuntimeError("PBF truncado")

    class Storage:
        def put(self, *_args, **_kwargs):
            pytest.fail("StorageManager não deve receber PBF antes da leitura completa")

    monkeypatch.setattr(module, "download_pbf", corrupt_download)
    monkeypatch.setattr(module, "_read_osm_records", failed_read)
    with pytest.raises(RuntimeError):
        module.main(["--stage-only"], fetcher=object(), storage=Storage(), polygon_wkts=[
            "POLYGON ((-48 -23, -47.5 -23, -47.5 -21, -48 -21, -48 -23))",
        ])


@pytest.fixture
def geofabrik_server(tmp_path):
    payload = b"synthetic-pbf-body"
    requests = []
    behavior = {"truncate": False, "bad_md5": False}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            requests.append(self.path)
            if self.path.endswith(".md5"):
                digest = "0" * 32 if behavior["bad_md5"] else md5(payload).hexdigest()
                body = f"{digest}  sudeste.osm.pbf\n".encode("ascii")
            else:
                body = payload
            self.send_response(200)
            self.send_header("Content-Length", str(len(body) + (10 if behavior["truncate"] and not self.path.endswith(".md5") else 0)))
            self.end_headers()
            self.wfile.write(body)
            self.wfile.flush()
            if behavior["truncate"] and not self.path.endswith(".md5"):
                self.close_connection = True

        def log_message(self, *_args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, args=(0.01,))
    thread.start()
    config = tmp_path / "sources.toml"
    config.write_text(
        '[sources.osm_geofabrik]\nenabled = true\nallowed_hosts = ["127.0.0.1"]\n'
        'rpm = 2\nrph = 2\nrpd = 2\nmin_interval_s = 0\ntimeout_s = 2\n'
        'max_retries = 0\nuser_agent = "ics-test"\n',
        encoding="utf-8",
    )
    try:
        yield Fetcher(config, tmp_path / "fetch.sqlite3"), f"http://127.0.0.1:{server.server_port}/sudeste.osm.pbf", behavior, requests
    finally:
        server.shutdown()
        thread.join()


def test_download_pbf_discards_partial_file_when_local_server_cuts_stream(tmp_path, geofabrik_server):
    fetcher, url, behavior, requests = geofabrik_server
    behavior["truncate"] = True
    target = tmp_path / "sudeste.osm.pbf"

    with pytest.raises(FetchError):
        module.download_pbf(fetcher, url, target)

    assert requests == ["/sudeste.osm.pbf"]
    assert not target.exists()
    assert not target.with_name(target.name + ".part").exists()


def test_download_pbf_checks_md5_before_atomic_promotion(tmp_path, geofabrik_server):
    fetcher, url, behavior, requests = geofabrik_server
    target = tmp_path / "sudeste.osm.pbf"

    digest, size = module.download_pbf(fetcher, url, target)

    assert requests == ["/sudeste.osm.pbf", "/sudeste.osm.pbf.md5"]
    assert target.read_bytes() == b"synthetic-pbf-body"
    assert not target.with_name(target.name + ".part").exists()
    assert digest == sha256(target.read_bytes()).hexdigest()
    assert size == target.stat().st_size


def test_download_pbf_rejects_published_md5_mismatch(tmp_path, geofabrik_server):
    fetcher, url, behavior, _ = geofabrik_server
    behavior["bad_md5"] = True
    target = tmp_path / "sudeste.osm.pbf"

    with pytest.raises(RuntimeError, match="MD5"):
        module.download_pbf(fetcher, url, target)

    assert not target.exists()
    assert not target.with_name(target.name + ".part").exists()


def test_postgres_integration_as_app_publishes_probable_candidate(cluster, tmp_path):
    from test_schema_temporal import DIGEST, JAN, RECEITA, _address, _config, _entity, _record, _run
    from ics.osm_sites import store_and_import
    from ics.temporal import load_config

    port, connect = cluster
    database = "osm_test_" + uuid.uuid4().hex[:10]
    with connect("postgres", "test_admin") as admin:
        admin.execute(sql.SQL("CREATE DATABASE {} TEMPLATE temporal_template OWNER dev_owner").format(
            sql.Identifier(database),
        ))
    try:
        with connect(database, "dev_owner") as owner:
            root = Path(__file__).resolve().parents[1]
            for migration in [root / "db" / "pendentes" / "0105_r12_referencia.sql",
                              *(root / "db" / "migrations").glob("020[0-2]_*.sql"),
                              root / "db" / "pendentes" / "0203_osm_poi.sql"]:
                owner.execute(migration.read_text(encoding="utf-8"), prepare=False)
        with connect(database, "dev_app") as app:
            _config(app, tmp_path, load_config, authority=(RECEITA, "geocode_cnefe", "osm_geofabrik"))
            (tmp_path / "freshness.toml").write_text(
                "[prazo_dias]\ndefault = 1000\nendereco = 1000\n", encoding="utf-8")
            load_config(app, resolution_path=tmp_path / "resolution.toml",
                        freshness_path=tmp_path / "freshness.toml")
            entity = _entity(app)
            from ics.importers.cnpj import establishment_facts, register_facts
            cnpj_row = [""] * 28
            cnpj_row[0], cnpj_row[3], cnpj_row[4] = "AB12CD34000199", "1", "Mercado São Carlos"
            cnpj_row[5], cnpj_row[6], cnpj_row[10] = "02", "20260101", "20260101"
            cnpj_row[11], cnpj_row[12] = "4711302", ""
            cnpj_row[13:21] = ["Rua", "Teste", "10", "", "Centro", "13560000", "SP", "7079"]
            cnpj_run = _run(app, RECEITA)
            with app.cursor(row_factory=tuple_row) as cur:
                register_facts(cur, list(establishment_facts(cnpj_row, entity, None, DIGEST)), JAN, cnpj_run)
            app.execute("SELECT publicar_lote(%s)", (cnpj_run,))
            address = app.execute(
                "SELECT id FROM observation WHERE entity_id=%s AND atributo='endereco' ORDER BY id DESC LIMIT 1",
                (entity,),
            ).fetchone()["id"]
            geo_run = _run(app, "geocode_cnefe")
            app.execute(
                """SELECT * FROM registrar_observacao(
                       %s::bigint, 'geo', NULL, 'geocode_cnefe', %s::date, %s::bigint, 'p1', 'e1',
                           p_estado => 'provavel', p_precisao => 1::smallint,
                       p_evidence_sha256 => %s::text, p_evidence_ref => 'storage://fixture',
                       p_valor_geom => ST_SetSRID(ST_MakePoint(-47.88, -22.01), 4326),
                       p_origem_observation_id => %s::bigint)""",
                (entity, JAN, geo_run, DIGEST, address),
            )
            app.execute("SELECT publicar_lote(%s)", (geo_run,))
            from ics.osm_sites import _current_establishments
            establishments = _current_establishments(app, datetime.now(timezone.utc))
            assert next(row for row in establishments if row["entity_id"] == entity)["nome_fantasia"] == "Mercado São Carlos"

            class Storage:
                def put(self, data, *, group, reproducible):
                    import hashlib
                    return hashlib.sha256(data).hexdigest()

            record = {"osm_type": "n", "osm_id": 100, "osm_version": 1,
                      "extract_date": date(2026, 12, 1),
                      "geom": (-47.88, -22.01),
                      "tags": {"name": "Mercado São Carlos", "shop": "supermarket",
                               "website": "example.org", "addr:street": "Rua Teste",
                               "addr:housenumber": "10"}}
            report = store_and_import([record], digest=DIGEST, source_bytes=100,
                                      run_date=record["extract_date"],
                                      source_url="https://download.geofabrik.de/south-america/brazil/sudeste/sudeste-261201.osm.pbf",
                                      bbox=(-48.11, -22.18, -47.70, -21.59), conn=app, storage=Storage())
            assert app.execute("SELECT current_user").fetchone()["current_user"] == "dev_app"
            assert report["matches_by_status"]["provavel"] == 1
            state = app.execute(
                """SELECT atributo, valor, estado FROM estado_em(%s, now())
                   WHERE entity_id=%s AND atributo IN ('osm_ref', 'site_candidato') ORDER BY atributo""",
                (record["extract_date"], entity),
            ).fetchall()
            assert {row["atributo"] for row in state} == {"osm_ref", "site_candidato"}
            assert all(row["estado"] == "provavel" for row in state)
            assert app.execute("SELECT ingestion_run_id FROM osm_poi").fetchone()["ingestion_run_id"] == report["run_id"]
            assert app.execute("SELECT estado FROM ingestion_run WHERE id=%s", (report["run_id"],)).fetchone()["estado"] == "concluida"
            with pytest.raises(Exception):
                store_and_import([{**record, "osm_id": -1}], digest=DIGEST, source_bytes=100,
                                 run_date=record["extract_date"], source_url="https://download.geofabrik.de/south-america/brazil/sudeste/sudeste-261201.osm.pbf",
                                 bbox=(-48.11, -22.18, -47.70, -21.59), conn=app, storage=Storage())
            failed = app.execute(
                "SELECT estado, erro FROM ingestion_run ORDER BY id DESC LIMIT 1"
            ).fetchone()
            assert failed["estado"] == "falhou" and "CheckViolation" in failed["erro"]
    finally:
        with connect("postgres", "test_admin") as admin:
            admin.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(database)))
