"""Contrato F1-07 com WebDAV sintético e PostgreSQL descartável."""

import csv
import gzip
import hashlib
import importlib
import io
import json
import os
import socket
import struct
import subprocess
import sys
import time
import zipfile
from collections import Counter
from contextlib import contextmanager
from datetime import date, datetime, timezone
from email.message import Message
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

import pytest
from psycopg import sql

from ics.fetch import FetchDeferred, FetchRestartRequired, Response, SourceSuspended, StreamResponse
from ics.storage import StorageConfig, StorageManager
from test_schema_temporal import ROOT, cluster  # noqa: F401
from test_storage_rclone import RCLONE


BASE = "https://arquivos.receitafederal.gov.br/public.php/dav/files/YggdBLfdninEJX9/"
SOURCE = "receita_cnpj"
EXPECTED_EXTRACTOR = "cnpj-v5"
NOV, DEC = "2026-11", "2026-12"
NOV_REF, DEC_REF = date(2026, 11, 14), date(2026, 12, 14)
BASIC = "AB12CD34"
CNPJ = BASIC + "00A199"
OUTSIDE = "XY12CD34"
PHONE, EMAIL, QUALIFICATION, CPF = (
    "700987654", "canario.contato@example.invalid", "QUALIFICACAO_CANARIO", "87654321987",
)
LAST_MODIFIED = "Sat, 14 Nov 2026 12:00:00 GMT"
REQUIRED = [f"{kind}{index}.zip" for kind in ("Estabelecimentos", "Empresas")
            for index in range(10)] + ["Simples.zip"]


def _establishment(basic=BASIC, *, order="00A1", municipality="7079", street="Praça; do Café",
                   status="02", status_date="20261007", start="20240117"):
    return [
        basic, order, "99", "1", 'Loja "Café"\x00', status, status_date, "00", "", "",
        start, "5620104", "4729601,4711301,4729601", "PRAÇA", street, "12",
        "Sala 2", "Centro", "13560000", "SP", municipality,
        "16", PHONE, "17", "700987655", "18", "700987656", EMAIL, "", "",
    ]


def _company(basic=BASIC):
    return [basic, f"Café Econômico {CPF}", "2135", QUALIFICATION, "9300,00", "01", ""]


def _simple(basic=BASIC):
    return [basic, "S", "20240820", "00000000", "N", "20240117", "20260509"]


class _Unseekable(io.BytesIO):
    def seekable(self):
        return False

    def seek(self, *_args):
        raise io.UnsupportedOperation("stream")


def _zip(name, rows, *, stored=False, descriptor=False):
    csv_text = io.StringIO(newline="")
    csv.writer(csv_text, delimiter=";", quoting=csv.QUOTE_ALL).writerows(rows)
    output = _Unseekable() if descriptor else io.BytesIO()
    info = zipfile.ZipInfo(name)
    info.compress_type = zipfile.ZIP_STORED if stored else zipfile.ZIP_DEFLATED
    with zipfile.ZipFile(output, "w") as archive:
        archive.writestr(info, csv_text.getvalue().encode("latin-1"))
    return output.getvalue()


def _month(reference=NOV_REF, *, establishments=None, companies=None, simples=None):
    tag = "D" + reference.strftime("%y%m%d")[1:]
    prior_tag = "D" + reference.replace(day=reference.day - 1).strftime("%y%m%d")[1:]
    rows = {
        "Estabelecimentos0.zip": [_establishment()] if establishments is None else establishments,
        "Empresas0.zip": [_company()] if companies is None else companies,
        "Simples.zip": [_simple()] if simples is None else simples,
    }
    payloads = {}
    for name in REQUIRED:
        if name.startswith("Estabelecimentos"):
            member = f"K3241.K03200Y{name[-5]}.{prior_tag}.ESTABELE"
        elif name.startswith("Empresas"):
            member = f"K3241.K03200Y{name[-5]}.{tag}.EMPRECSV"
        else:
            member = f"F.K03200$W.SIMPLES.CSV.{tag}"
        payloads[name] = _zip(
            member, rows.get(name, []), stored=name.startswith("Empresas"),
            descriptor=name == "Simples.zip",
        )
    payloads["Socios0.zip"] = _zip(f"K3241.K03200Y0.{tag}.SOCIOCSV", [["NAO_BAIXAR_SOCIOS"]])
    return payloads


def _dav_listing(base, files):
    root = ET.Element("{DAV:}multistatus")
    for name, payload in [("", None), *files.items()]:
        response = ET.SubElement(root, "{DAV:}response")
        ET.SubElement(response, "{DAV:}href").text = urlsplit(base + name).path
        propstat = ET.SubElement(response, "{DAV:}propstat")
        prop = ET.SubElement(propstat, "{DAV:}prop")
        resource = ET.SubElement(prop, "{DAV:}resourcetype")
        if payload is None:
            ET.SubElement(resource, "{DAV:}collection")
        else:
            ET.SubElement(prop, "{DAV:}getcontentlength").text = str(len(payload))
            ET.SubElement(prop, "{DAV:}getlastmodified").text = LAST_MODIFIED
        ET.SubElement(propstat, "{DAV:}status").text = "HTTP/1.1 200 OK"
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


class _Fetcher:
    def __init__(self):
        self.months = {}
        self.listings = Counter()
        self.attempts = Counter()
        self.completed = Counter()
        self.defer = set()
        self.restart = set()
        self.restart_after_blocks = 1
        self.fail_at_distinct = None

    def fetch(self, source_id, url, *, method):
        assert source_id == SOURCE and method == "PROPFIND"
        month = url.rstrip("/").rsplit("/", 1)[-1]
        assert url == BASE + month + "/"
        self.listings[month] += 1
        body = _dav_listing(url, self.months[month])
        return Response(207, Message(), body, hashlib.sha256(body).hexdigest(), datetime.now(timezone.utc))

    @contextmanager
    def fetch_stream(self, source_id, url):
        assert source_id == SOURCE and url.startswith(BASE)
        month, name = url.removeprefix(BASE).split("/")
        assert name in REQUIRED, f"Download fora do recorte permitido: {name}"
        key = month, name
        self.attempts[key] += 1
        if key in self.defer:
            self.defer.remove(key)
            raise FetchDeferred(source_id, time.time() + 1200)
        if len(self.attempts) == self.fail_at_distinct:
            raise SourceSuspended("interrupção sintética após 14 arquivos")
        payload = self.months[month][name]
        response = StreamResponse()
        response.status = 200
        response.headers = Message()
        response.headers["Content-Length"] = str(len(payload))
        response.headers["Last-Modified"] = LAST_MODIFIED

        def blocks():
            block_size = 1024 if len(payload) > 4096 else 19
            for index, offset in enumerate(range(0, len(payload), block_size), 1):
                yield payload[offset:offset + block_size]
                if key in self.restart and index >= self.restart_after_blocks:
                    self.restart.remove(key)
                    response.mode = "restart_required"
                    raise FetchRestartRequired("descarte parcial sintético")
            response.sha256 = hashlib.sha256(payload).hexdigest()
            response.size = len(payload)
            self.completed[key] += 1

        response._blocks = blocks()
        try:
            yield response
        finally:
            response._blocks.close()


class _Storage:
    def __init__(self):
        self.writes = []
        self.pause = lambda: False

    def put(self, data, *, group, reproducible):
        assert isinstance(data, bytes)
        self.writes.append((group, reproducible, data))
        return hashlib.sha256(data).hexdigest()

    def status(self):
        return {"hot_bytes": sum(len(data) for _, _, data in self.writes), "should_pause": False}

    def should_pause(self):
        return self.pause()

    def objects(self, group):
        return list(dict.fromkeys(
            hashlib.sha256(data).hexdigest() for name, _, data in self.writes if name == group
        ))

    def get(self, sha256):
        for _, _, data in self.writes:
            if hashlib.sha256(data).hexdigest() == sha256:
                return data
        raise KeyError(sha256)


@pytest.fixture
def importer():
    from ics.importers.cnpj import main

    return main


@pytest.fixture
def app(cluster, request):
    _, connect = cluster
    name = "importer_" + hashlib.sha256(request.node.nodeid.encode()).hexdigest()[:12]
    with connect("postgres", "test_admin") as admin:
        admin.execute(sql.SQL("CREATE DATABASE {} TEMPLATE temporal_template OWNER dev_owner").format(
            sql.Identifier(name),
        ))
    with connect(name, "dev_app") as conn:
        yield conn


@pytest.fixture
def scenario(importer, app, tmp_path, monkeypatch):
    def disallow_network(*_args, **_kwargs):
        pytest.fail("O importador deve usar somente o fetcher sintético")

    monkeypatch.setattr(socket.socket, "connect", disallow_network)
    monkeypatch.setattr(socket.socket, "connect_ex", disallow_network)
    fetcher, storage = _Fetcher(), _Storage()
    workdir = tmp_path / "import"
    sleeps = []

    def run(month=NOV, *, until=None, archive=False, pending=False, on_sleep=None):
        period = ["--mes", month] if until is None else ["--desde", month, "--ate", until]
        options = []
        if archive:
            options.append("--arquivar-originais")
        if pending:
            options.append("--arquivar-pendentes")
        return importer(
            ["--env", "dev", *period, *options],
            fetcher=fetcher, storage=storage,
            conn=app, workdir=workdir, sleep=sleeps.append if on_sleep is None else on_sleep,
        )

    return app, fetcher, storage, workdir, sleeps, run


def _count(app, table):
    return app.execute(sql.SQL("SELECT count(*) AS n FROM {}").format(sql.Identifier(table))).fetchone()["n"]


def _facts(app, world):
    return {
        (row["chave_natural"], row["atributo"]): row
        for row in app.execute(
            """SELECT e.chave_natural, s.* FROM estado_em(%s) s JOIN entity e ON e.id = s.entity_id""",
            (world,),
        )
    }


def _presence(app, cnpj=CNPJ):
    return app.execute(
        """SELECT p.referencia, p.status FROM entity e
           CROSS JOIN LATERAL presenca(e.id, %s) p
           WHERE e.tipo = 'estabelecimento_cadastral' AND e.chave_natural = %s ORDER BY p.referencia""",
        (SOURCE, cnpj),
    ).fetchall()


def _published(app):
    return app.execute(
        """SELECT s.referencia, s.layout_versao, s.manifesto_sha256
           FROM snapshot s JOIN ingestion_run r ON r.id = s.ingestion_run_id
           WHERE r.publicado_em IS NOT NULL ORDER BY s.referencia"""
    ).fetchall()


def _must_fail(run, month=NOV):
    try:
        report = run(month)
    except (ValueError, RuntimeError, OSError, zipfile.BadZipFile):
        return
    assert report["status"] in {"falhou", "erro"}, report


def _filtered(storage, month=NOV):
    group = f"receita/sao-carlos/{month}"
    return [
        list(csv.reader(io.StringIO(gzip.decompress(data).decode("latin-1")), delimiter=";"))
        for actual_group, reproducible, data in storage.writes if actual_group == group and reproducible
    ]


def _manifest(storage):
    stored, = [
        data for group, reproducible, data in storage.writes
        if group == f"receita/manifesto/{NOV}" and not reproducible
    ]
    return stored, json.loads(stored)


def _assert_no_sensitive_content(app, storage, workdir, report, captured, canaries):
    blobs = [
        json.dumps(report, default=str).encode(), captured.out.encode(), captured.err.encode(),
    ] + [data for _, _, data in storage.writes]
    for path in workdir.rglob("*"):
        if path.is_file():
            blobs.append(str(path.relative_to(workdir)).encode())
            blobs.append(path.read_bytes())
    for table in ("entity", "observation", "verification", "ingestion_run", "snapshot", "establishment_seen"):
        blobs.extend(row["json"].encode() for row in app.execute(
            sql.SQL("SELECT to_jsonb(t)::text AS json FROM {} t").format(sql.Identifier(table))
        ))
    for blob in blobs:
        contents = [blob]
        if blob.startswith(b"\x1f\x8b"):
            contents.append(gzip.decompress(blob))
        if blob.startswith(b"PK\x03\x04"):
            with zipfile.ZipFile(io.BytesIO(blob)) as archive:
                contents.extend(archive.read(name) for name in archive.namelist())
        for canary in canaries:
            assert all(canary.encode() not in content for content in contents), canary


def test_01_filtra_municipio_e_cnpj_basico_nos_tres_tipos(scenario):
    app, fetcher, storage, _, _, run = scenario
    fetcher.months[NOV] = _month(
        establishments=[_establishment(), _establishment(OUTSIDE, municipality="1234")],
        companies=[_company(), _company(OUTSIDE)], simples=[_simple(), _simple(OUTSIDE)],
    )
    report = run()
    files = {item["nome"]: item for item in report["arquivos"]}
    for name in ("Estabelecimentos0.zip", "Empresas0.zip", "Simples.zip"):
        assert (files[name]["linhas_lidas"], files[name]["linhas_mantidas"]) == (2, 1), name
    entities = app.execute("SELECT tipo, chave_natural FROM entity ORDER BY tipo").fetchall()
    assert entities == [
        {"tipo": "estabelecimento_cadastral", "chave_natural": CNPJ},
        {"tipo": "pessoa_juridica", "chave_natural": BASIC},
    ]
    filtered = _filtered(storage)
    assert len(filtered) == len(REQUIRED)
    rows = [row for file in filtered for row in file]
    assert len(rows) == 3 and {row[0] for row in rows} == {BASIC}
    assert report["estabelecimentos_sao_carlos"] == report["ativos"] == 1
    assert report["baixados"] == report["outras_situacoes"] == report["empresas_ausentes"] == 0


def test_02_minimizacao_em_banco_storage_workdir_e_relatorio(scenario, capsys):
    app, fetcher, storage, workdir, _, run = scenario
    fetcher.months[NOV] = _month(
        establishments=[_establishment(), _establishment("AA00BB11", order="0002")],
        companies=[_company(), ["AA00BB11", f"Outra Empresa {CPF}", "4014", QUALIFICATION, "0,00", "03", ""]],
    )
    report = run()
    filtered = [row for file in _filtered(storage) for row in file]
    establishments = [row for row in filtered if len(row) == 30]
    companies = [row for row in filtered if len(row) == 7 and row[2] in {"2135", "4014"}]
    assert len(establishments) == len(companies) == 2
    assert all(row[21:27] == [""] * 6 and row[27] == "@-" for row in establishments)
    assert all(row[3] == "" for row in companies)
    assert (workdir / NOV / "relatorio.json").is_file()
    _assert_no_sensitive_content(
        app, storage, workdir, report, capsys.readouterr(),
        (PHONE, EMAIL, EMAIL.split("@")[0], QUALIFICATION, CPF, "700987655", "700987656"),
    )


def test_03_atributos_e_valores_em_estado_em(scenario):
    app, fetcher, _, _, _, run = scenario
    fetcher.months[NOV] = _month()
    run()
    facts = {key: row["valor"] for key, row in _facts(app, NOV_REF).items()}
    facts[BASIC, "razao_social"] = facts[BASIC, "razao_social"].strip()
    company_id = app.execute("SELECT id FROM entity WHERE chave_natural = %s", (BASIC,)).fetchone()["id"]
    expected = {
        CNPJ: {
            "matriz_filial": "1", "nome_fantasia": 'Loja "Café"', "situacao_cadastral": "02",
            "motivo_situacao": "00", "data_inicio_atividade": "2024-01-17",
            "cnae_principal": "5620104", "cnaes_secundarios": ["4711301", "4729601"],
            "dominio_email": None,
            "endereco": {"tipo_logradouro": "PRAÇA", "logradouro": "Praça; do Café", "numero": "12",
                         "complemento": "Sala 2", "bairro": "Centro", "cep": "13560000",
                         "municipio": "7079", "uf": "SP"},
            "rel_pessoa_juridica": {"entity_id": company_id},
        },
        BASIC: {
            "razao_social": "Café Econômico [REMOVIDO]", "natureza_juridica": "2135", "porte": "01",
            "pessoa_natural_relacionada": True, "opcao_simples": True, "opcao_mei": False,
        },
    }
    assert facts == {(key, attr): value for key, attrs in expected.items() for attr, value in attrs.items()}
    assert _email_facts(app) == {CNPJ: (None, "removido", "provavel", EXPECTED_EXTRACTOR)}


def test_04_reimportacao_do_mes_publicado_e_noop(scenario):
    app, fetcher, storage, _, _, run = scenario
    fetcher.months[NOV] = _month()
    run()
    tables = ("ingestion_run", "snapshot", "entity", "observation", "verification", "establishment_seen")
    counts = {table: _count(app, table) for table in tables}
    assert counts["snapshot"] == 1 and counts["observation"] > 0
    attempts = fetcher.attempts.copy()
    writes = list(storage.writes)
    assert run()["status"] == "ja_publicado"
    assert {table: _count(app, table) for table in tables} == counts
    assert fetcher.attempts == attempts and storage.writes == writes


def test_05_segundo_mes_sem_mudanca_so_confirma_presenca(scenario):
    app, fetcher, _, _, _, run = scenario
    fetcher.months.update({NOV: _month(), DEC: _month(DEC_REF)})
    run()
    count = _count(app, "observation")
    assert count > 0
    assert run(DEC)["observacoes_novas"] == 0
    assert _count(app, "observation") == count
    assert _count(app, "verification") == 0
    assert _presence(app) == [{"referencia": ref, "status": "presente"} for ref in (NOV_REF, DEC_REF)]
    assert _facts(app, DEC_REF)[(CNPJ, "endereco")]["ultima_confirmacao"] == DEC_REF


def test_06_mudanca_de_municipio_mantem_cnpj_conhecido(scenario):
    app, fetcher, _, _, _, run = scenario
    fetcher.months.update({
        NOV: _month(),
        DEC: _month(DEC_REF, establishments=[_establishment(municipality="1234", street="Rua Nova")]),
    })
    run()
    previous = _count(app, "observation")
    assert run(DEC)["observacoes_novas"] == 1
    assert _count(app, "observation") == previous + 1
    assert [row["status"] for row in _presence(app)] == ["presente", "presente"]
    assert _facts(app, NOV_REF)[(CNPJ, "endereco")]["valor"]["municipio"] == "7079"
    address = _facts(app, DEC_REF)[(CNPJ, "endereco")]["valor"]
    assert (address["logradouro"], address["municipio"]) == ("Rua Nova", "1234")


def test_07_cnpj_ausente_nao_gera_observacao(scenario):
    app, fetcher, _, _, _, run = scenario
    fetcher.months.update({
        NOV: _month(),
        DEC: _month(DEC_REF, establishments=[], companies=[], simples=[]),
    })
    run()
    previous = _count(app, "observation")
    report = run(DEC)
    assert report["observacoes_novas"] == 0
    assert report["cobertura"] == "parcial"
    assert report["cobertura_motivos"]["chaves_ausentes_acima_1_porcento"]["disparado"] is True
    assert _count(app, "observation") == previous
    assert _presence(app) == [{"referencia": NOV_REF, "status": "presente"},
                              {"referencia": DEC_REF, "status": "desconhecido"}]
    assert _facts(app, DEC_REF)[(CNPJ, "situacao_cadastral")]["valor"] == "02"


def test_08_layout_errado_falha_lote_e_permite_reimportar(scenario):
    app, fetcher, _, _, _, run = scenario
    fetcher.months[NOV] = _month(establishments=[_establishment(), _establishment()[:-1]])
    _must_fail(run)
    assert _published(app) == []
    assert app.execute("SELECT estado FROM ingestion_run").fetchall() == [{"estado": "falhou"}]
    fetcher.months[NOV] = _month()
    run()
    assert [row["referencia"] for row in _published(app)] == [NOV_REF]
    assert _presence(app) == [{"referencia": NOV_REF, "status": "presente"}]


@pytest.mark.parametrize("damage", ["truncado", "crc"])
def test_09_zip_invalido_nao_publica(scenario, damage):
    app, fetcher, storage, _, _, run = scenario
    files = _month()
    reader = bytearray(files["Estabelecimentos0.zip"])
    if damage == "truncado":
        compressed_size = struct.unpack_from("<I", reader, 18)[0]
        name_size, extra_size = struct.unpack_from("<HH", reader, 26)
        del reader[30 + name_size + extra_size + compressed_size // 2:]
    else:
        reader[14] ^= 1  # Altera o CRC local sem tocar no deflate.
    files["Estabelecimentos0.zip"] = bytes(reader)
    fetcher.months[NOV] = files
    _must_fail(run)
    assert _published(app) == []
    assert _presence(app) == []
    assert not any(row[0] == BASIC for rows in _filtered(storage) for row in rows)


def test_10_retries_e_checkpoint_apos_interrupcao_no_15o_arquivo(scenario):
    app, fetcher, _, _, sleeps, run = scenario
    fetcher.months[NOV] = _month()
    deferred = (NOV, "Estabelecimentos0.zip")
    restarted = (NOV, "Estabelecimentos1.zip")
    fetcher.defer.add(deferred)
    fetcher.restart.add(restarted)
    fetcher.fail_at_distinct = 15
    with pytest.raises(SourceSuspended, match="14 arquivos"):
        run()
    assert _published(app) == []
    assert len(sleeps) == 1 and 1100 < sleeps[0] <= 1201
    assert fetcher.attempts[deferred] == fetcher.attempts[restarted] == 2
    assert len(fetcher.completed) == 14
    completed_attempts = {key: fetcher.attempts[key] for key in fetcher.completed}
    fetcher.fail_at_distinct = None
    run()
    assert {key: fetcher.attempts[key] for key in completed_attempts} == completed_attempts
    assert fetcher.completed == Counter({(NOV, name): 1 for name in REQUIRED})
    assert [row["referencia"] for row in _published(app)] == [NOV_REF]


def test_11_recusa_mes_anterior_ao_publicado(scenario):
    app, fetcher, _, _, _, run = scenario
    fetcher.months.update({NOV: _month(), DEC: _month(DEC_REF)})
    run(DEC)
    _must_fail(run, NOV)
    assert [row["referencia"] for row in _published(app)] == [DEC_REF]


def test_12_referencia_usa_maior_data_de_membro_e_rejeita_outro_mes(scenario):
    app, fetcher, _, _, _, run = scenario
    fetcher.months[NOV] = _month()
    fetcher.months[DEC] = _month(NOV_REF)
    report = run()
    assert str(report["referencia"]) == NOV_REF.isoformat()
    (snapshot,) = _published(app)
    assert (snapshot["referencia"], snapshot["layout_versao"]) == (NOV_REF, "receita-30-7-7")
    _must_fail(run, DEC)
    assert _published(app) == [snapshot]


def test_13_data_efetiva_e_simples_ausente(scenario):
    app, fetcher, _, _, _, run = scenario
    missing = "AA00BB11"
    fetcher.months[NOV] = _month(
        establishments=[_establishment(status="08", start="17991231"), _establishment(missing, order="0002")],
        companies=[_company()],
    )
    report = run()
    assert (report["ativos"], report["baixados"], report["empresas_ausentes"]) == (1, 1, 1)
    effective = date(2026, 10, 7)
    before = _facts(app, date(2026, 10, 6))
    assert (CNPJ, "situacao_cadastral") not in before
    row = _facts(app, effective)[(CNPJ, "situacao_cadastral")]
    assert (row["valor"], row["valido_desde_min"], row["valido_desde_max"]) == ("08", effective, effective)
    facts = _facts(app, NOV_REF)
    assert facts[(CNPJ, "data_inicio_atividade")]["ausencia"] == "nao_informado"
    for attr, expected_value, expected_date in [
        ("opcao_simples", True, date(2024, 8, 20)), ("opcao_mei", False, date(2026, 5, 9)),
    ]:
        option = facts[(BASIC, attr)]
        assert (option["valor"], option["valido_desde_min"], option["valido_desde_max"]) == (
            expected_value, expected_date, expected_date,
        )
        absent = facts[(missing, attr)]
        assert (absent["valor"], absent["ausencia"]) == (None, "nao_informado")
    assert (missing, "razao_social") not in facts


def test_14_manifesto_nacional_tamanhos_e_sha256_do_stream(scenario):
    app, fetcher, storage, _, _, run = scenario
    files = _month()
    fetcher.months[NOV] = files
    report = run()
    stored, manifest = _manifest(storage)
    entries = manifest["arquivos"] if isinstance(manifest, dict) else manifest
    if isinstance(entries, dict):
        entries = entries.values()
    by_url = {entry["url"]: entry for entry in entries}
    assert set(by_url) == {f"{BASE}{NOV}/{name}" for name in files}
    reports = {file["nome"]: file for file in report["arquivos"]}
    for name, payload in files.items():
        entry = by_url[f"{BASE}{NOV}/{name}"]
        assert "arquivo_cold" not in entry
        assert entry["last_modified"] == LAST_MODIFIED
        assert entry.get("tamanho", entry.get("bytes")) == len(payload)
        if name in REQUIRED:
            digest = hashlib.sha256(payload).hexdigest()
            assert entry["sha256"] == reports[name]["sha256"] == digest
            assert reports[name]["bytes"] == len(payload)
            assert fetcher.completed[NOV, name] == 1
        else:
            assert not entry.get("sha256")
            assert (NOV, name) not in fetcher.attempts
    assert _published(app)[0]["manifesto_sha256"] == hashlib.sha256(stored).hexdigest()


def test_15_volume_importado_em_transacoes_limitadas(scenario):
    app, fetcher, _, _, _, run = scenario
    total = 2001
    fetcher.months[NOV] = _month(
        establishments=[_establishment(order=f"{index:04d}") for index in range(1, total + 1)],
    )
    report = run()
    assert report["estabelecimentos_sao_carlos"] == total
    assert _count(app, "establishment_seen") == total
    assert _count(app, "entity") == total + 1
    assert _count(app, "observation") == 10 * total + 6
    assert [row["referencia"] for row in _published(app)] == [NOV_REF]


def test_16_carga_interrompida_reusa_todos_os_arquivos(scenario, cluster, monkeypatch, tmp_path):
    from ics.importers import cnpj

    app, fetcher, _, _, _, run = scenario
    total = 401
    files = _month(establishments=[_establishment(order=f"{index:04d}") for index in range(1, total + 1)])
    fetcher.months[NOV] = files
    register_facts = cnpj.register_facts
    calls = 0
    fail_on = None

    def register(cursor, facts, reference, run_id):
        nonlocal calls
        calls += 1
        result = register_facts(cursor, facts, reference, run_id)
        if calls == fail_on:
            raise RuntimeError("Falha sintética no último lote de fatos")
        return result

    monkeypatch.setattr(cnpj, "register_facts", register)
    # Mede o último lote em um banco independente, sem assumir detalhes do tamanho dos batches.
    _, connect = cluster
    with connect("postgres", "test_admin") as admin:
        admin.execute("CREATE DATABASE importer_batch_probe TEMPLATE temporal_template OWNER dev_owner")
    probe_fetcher = _Fetcher()
    probe_fetcher.months[NOV] = files
    with connect("importer_batch_probe", "dev_app") as probe:
        cnpj.main(
            ["--env", "dev", "--mes", NOV], fetcher=probe_fetcher, storage=_Storage(),
            conn=probe, workdir=tmp_path / "batch-probe", sleep=lambda _: pytest.fail("Espera inesperada"),
        )
        assert [row["referencia"] for row in _published(probe)] == [NOV_REF]
    assert calls >= 3
    fail_on, calls = calls, 0

    _must_fail(run)
    assert calls == fail_on
    assert _published(app) == []
    assert app.execute("SELECT estado FROM ingestion_run").fetchall() == [{"estado": "falhou"}]
    assert 0 < _count(app, "observation") < 10 * total + 6
    assert fetcher.completed == Counter({(NOV, name): 1 for name in REQUIRED})
    attempts = fetcher.attempts.copy()

    fail_on = None
    report = run()
    assert fetcher.attempts == attempts
    assert (report["estabelecimentos_sao_carlos"], report["ativos"], report["observacoes_novas"]) == (
        total, total, 10 * total + 6,
    )
    assert [row["referencia"] for row in _published(app)] == [NOV_REF]
    row = app.execute(
        """SELECT count(*) AS total FROM establishment_seen e
           JOIN snapshot s ON s.id = e.snapshot_id
           JOIN ingestion_run r ON r.id = s.ingestion_run_id
           WHERE r.publicado_em IS NOT NULL"""
    ).fetchone()
    assert row["total"] == total


def test_17_mes_divergente_no_primeiro_arquivo_interrompe_download(scenario):
    app, fetcher, _, _, _, run = scenario
    files = _month()
    files["Estabelecimentos0.zip"] = _zip(
        "K3241.K03200Y0.D61214.ESTABELE", [_establishment()],
    )
    fetcher.months[NOV] = files
    _must_fail(run)
    assert fetcher.attempts == Counter({(NOV, "Estabelecimentos0.zip"): 1})
    assert _published(app) == []


def test_18_saneia_razao_social_e_nome_fantasia_antes_de_persistir(scenario, capsys):
    app, fetcher, storage, workdir, _, run = scenario
    formatted_cpf = "123.456.789-01"
    phone = "(16) 99999-9999"
    email = "canario.nome@example.invalid"
    formatted_cnpj = "12.345.678/0001-95"
    short = "1234567890"
    rows = [
        ("AA00BB01", f"Comércio {formatted_cpf}", f"Contato {email}",
         "Comércio [REMOVIDO]", "Contato [REMOVIDO]"),
        ("AA00BB02", CPF, f"Loja {phone}", None, "Loja [REMOVIDO]"),
        ("AA00BB03", f"Grupo {formatted_cnpj}", formatted_cpf, "Grupo [REMOVIDO]", None),
        ("AA00BB04", f"Lote {short}", f"Loja {short}", f"Lote {short}", f"Loja {short}"),
    ]
    establishments, companies = [], []
    for basic, legal, trade, _, _ in rows:
        establishment = _establishment(basic)
        establishment[4] = trade
        establishments.append(establishment)
        companies.append([basic, legal, "2062", "", "0,00", "01", ""])
    fetcher.months[NOV] = _month(establishments=establishments, companies=companies, simples=[])
    report = run()
    facts = _facts(app, NOV_REF)
    for basic, _, _, expected_legal, expected_trade in rows:
        for key, attr, expected in [
            (basic, "razao_social", expected_legal),
            (basic + "00A199", "nome_fantasia", expected_trade),
        ]:
            row = facts[key, attr]
            assert (row["valor"], row["ausencia"]) == (
                expected, "removido" if expected is None else None,
            ), (key, attr)
    assert report["remocoes"] == {"razao_social": 3, "nome_fantasia": 3, "complemento": 0}
    assert app.execute("SELECT DISTINCT extrator_versao FROM observation").fetchall() == [
        {"extrator_versao": EXPECTED_EXTRACTOR},
    ]
    stored_report = json.loads((workdir / NOV / "relatorio.json").read_text(encoding="utf-8"))
    assert stored_report["remocoes"] == report["remocoes"]
    _assert_no_sensitive_content(
        app, storage, workdir, report, capsys.readouterr(),
        (formatted_cpf, "12345678901", CPF, phone, "16999999999", email,
         formatted_cnpj, "12345678000195"),
    )


@pytest.mark.parametrize("stop_after", [0, 8, len(REQUIRED)], ids=["primeiro", "meio", "antes-do-banco"])
def test_19_pausa_por_disco_e_retoma_recortes_sem_rebaixar(scenario, stop_after):
    app, fetcher, storage, workdir, _, run = scenario
    fetcher.months.update({NOV: _month(), DEC: _month(DEC_REF)})
    storage.pause = lambda: len(fetcher.completed) >= stop_after
    report = run(NOV, until=DEC)
    assert report["status"] == "pausado"
    assert len(fetcher.attempts) == len(fetcher.completed) == stop_after
    assert not fetcher.listings[DEC]
    assert _published(app) == []
    assert _count(app, "observation") == 0
    paused, = app.execute("SELECT estado, erro FROM ingestion_run").fetchall()
    assert paused["estado"] == "falhou" and "DiscoCheio" in paused["erro"]
    stored_report = json.loads((workdir / NOV / "relatorio.json").read_text(encoding="utf-8"))
    assert stored_report["status"] == "pausado"

    storage.pause = lambda: False
    resumed = run()
    assert resumed["estabelecimentos_sao_carlos"] == 1
    assert fetcher.attempts == Counter({(NOV, name): 1 for name in REQUIRED})
    assert [snapshot["referencia"] for snapshot in _published(app)] == [NOV_REF]
    assert _presence(app) == [{"referencia": NOV_REF, "status": "presente"}]


def test_20_r12_e_importador_nao_regrava_situacao_retroativa(scenario):
    app, fetcher, _, _, _, run = scenario
    january = "2027-01"
    january_ref = date(2027, 1, 14)
    retroactive = _establishment(status="08", status_date="20260907")
    fetcher.months.update({
        NOV: _month(),
        DEC: _month(DEC_REF, establishments=[retroactive]),
        january: _month(january_ref, establishments=[retroactive]),
    })
    run()
    assert run(DEC)["observacoes_novas"] == 1
    assert run(january)["observacoes_novas"] == 0
    assert app.execute(
        "SELECT count(*) AS n FROM observation WHERE atributo = 'situacao_cadastral'"
    ).fetchone()["n"] == 2
    assert _facts(app, january_ref)[CNPJ, "situacao_cadastral"]["valor"] == "08"


def test_21_saneia_complemento_no_recorte_e_no_banco(scenario, capsys):
    app, fetcher, storage, workdir, _, run = scenario
    phone = "(16) 98888-7777"
    email = "complemento.canario@example.invalid"
    affected = _establishment()
    affected[16] = f"Sala 12 {phone} {email}"
    fetcher.months[NOV] = _month(establishments=[affected])

    report = run()
    assert report["remocoes"]["complemento"] == 1
    address = _facts(app, NOV_REF)[CNPJ, "endereco"]
    assert address["valor"]["complemento"] == "Sala 12 [REMOVIDO] [REMOVIDO]"
    establishments = [row for rows in _filtered(storage) for row in rows if len(row) == 30]
    assert len(establishments) == 1
    assert establishments[0][16] == address["valor"]["complemento"]
    saved = json.loads((workdir / NOV / "relatorio.json").read_text(encoding="utf-8"))
    assert saved["remocoes"]["complemento"] == 1
    _assert_no_sensitive_content(
        app, storage, workdir, report, capsys.readouterr(), (phone, "16988887777", email),
    )


def _seed_legacy_recorte(storage, workdir, *, legacy=False, broken=None, establishments=None, companies=None):
    if establishments is None:
        establishment = _establishment()
        establishment[4] = "Loja recorte@example.invalid"
        establishment[16] = "Sala 2 (16) 98888-7777"
        establishments = [establishment]
    records = {
        "Estabelecimentos0.zip": establishments,
        "Empresas0.zip": [_company()] if companies is None else companies,
        "Simples.zip": [_simple()],
    }
    group = f"receita/sao-carlos/{NOV}"
    manifest_group = f"receita/manifesto/{NOV}"
    storage.put(b"manifesto antigo invalido", group=manifest_group, reproducible=False)
    target = workdir / NOV
    target.mkdir(parents=True)
    entries, hashes = [], {}
    for index, (name, payload) in enumerate(_month().items()):
        entry = {"nome": name, "url": f"{BASE}{NOV}/{name}", "bytes": len(payload),
                 "tamanho": len(payload), "last_modified": LAST_MODIFIED}
        if name in REQUIRED:
            rows = records.get(name, [])
            buffer = io.StringIO(newline="")
            csv.writer(buffer, delimiter=";", quoting=csv.QUOTE_ALL).writerows(rows)
            filtered = gzip.compress(buffer.getvalue().encode("latin-1"), mtime=0)
            hash_value = storage.put(filtered, group=group, reproducible=True)
            hashes[name] = hash_value
            entry.update(sha256=hashlib.sha256(payload).hexdigest(), linhas_lidas=len(rows),
                         linhas_mantidas=len(rows), data_membro=NOV_REF.isoformat())
            if index != 0 or broken != "hash":
                if legacy:
                    (target / f"{name.removesuffix('.zip')}.json").write_text(
                        json.dumps({**entry, "recorte_sha256": hash_value}), encoding="utf-8",
                    )
                else:
                    entry["recorte_sha256"] = hash_value
            if index == 0 and broken == "integridade":
                storage.object_path(hash_value).write_bytes(b"recorte adulterado")
        if index != 0 or broken != "arquivo":
            entries.append(entry)
    manifest = {"mes": NOV, "referencia": NOV_REF.isoformat(), "arquivos": entries}
    manifest_hash = storage.put(json.dumps(manifest).encode(), group=manifest_group, reproducible=False)
    return hashes, manifest_hash


@pytest.fixture
def offline(scenario, importer, monkeypatch, tmp_path):
    from ics import fetch
    from ics.importers import cnpj

    _, _, _, workdir, _, _ = scenario
    root = tmp_path / "evidence-other-env"
    monkeypatch.setenv("ICS_STORAGE_ROOT", str(root))
    storage = StorageManager(StorageConfig(root=root))

    def forbid_fetcher(*_args, **_kwargs):
        pytest.fail("--from-recorte não pode construir Fetcher")

    monkeypatch.setattr(fetch, "Fetcher", forbid_fetcher)
    monkeypatch.setattr(cnpj, "Fetcher", forbid_fetcher, raising=False)

    def replay(month=NOV):
        return importer(
            ["--env", "dev", "--from-recorte", "--mes", month], conn=scenario[0],
            workdir=workdir, sleep=lambda _: pytest.fail("Espera inesperada no replay"),
        )

    return storage, replay


@pytest.mark.parametrize("legacy", [False, True], ids=["hash-no-manifesto", "hash-no-marcador"])
def test_22_from_recorte_reproduz_sem_regravar_evidencia(scenario, offline, legacy):
    app, fetcher, _, workdir, _, _ = scenario
    storage, replay = offline
    hashes, manifest_hash = _seed_legacy_recorte(storage, workdir, legacy=legacy)
    group = f"receita/sao-carlos/{NOV}"
    before = list(storage.objects(group))
    report = replay()
    assert report["bytes_trafegados"] == 0
    assert report["estabelecimentos_sao_carlos"] == 1
    assert fetcher.attempts == fetcher.listings == {}
    assert _published(app) == [{
        "referencia": NOV_REF, "layout_versao": "receita-30-7-7", "manifesto_sha256": manifest_hash,
    }]
    assert _presence(app) == [{"referencia": NOV_REF, "status": "presente"}]
    facts = _facts(app, NOV_REF)
    assert facts[CNPJ, "endereco"]["valor"]["complemento"] == "Sala 2 [REMOVIDO]"
    assert facts[CNPJ, "nome_fantasia"]["valor"] == "Loja [REMOVIDO]"
    assert facts[BASIC, "razao_social"]["valor"] == "Café Econômico [REMOVIDO]"
    for key, attr, file in [
        (CNPJ, "endereco", "Estabelecimentos0.zip"),
        (BASIC, "razao_social", "Empresas0.zip"),
        (BASIC, "opcao_simples", "Simples.zip"),
    ]:
        row = app.execute(
            """SELECT o.evidence_sha256 FROM observation o JOIN entity e ON e.id = o.entity_id
               WHERE e.chave_natural = %s AND o.atributo = %s""", (key, attr),
        ).fetchone()
        assert row["evidence_sha256"] == hashes[file]
    assert list(storage.objects(group)) == before
    assert b"(16) 98888-7777" in gzip.decompress(storage.get(hashes["Estabelecimentos0.zip"]))
    assert replay()["status"] == "ja_publicado"
    assert len(_published(app)) == 1


@pytest.mark.parametrize("broken", ["manifesto", "arquivo", "hash", "integridade"])
def test_23_from_recorte_incompleto_ou_corrompido_nao_publica(scenario, offline, broken):
    app, fetcher, _, workdir, _, _ = scenario
    storage, replay = offline
    if broken != "manifesto":
        _seed_legacy_recorte(storage, workdir, broken=broken)
    try:
        report = replay()
    except (ValueError, RuntimeError, OSError, KeyError) as error:
        message = str(error)
    else:
        assert report["status"] in {"falhou", "erro"}, report
        message = report.get("erro", "")
    expected = {
        "manifesto": ("manifest",),
        "arquivo": ("estabelecimentos0",),
        "hash": ("hash", "sha256"),
        "integridade": ("integridade", "sha256", "corromp", "recorte de estabelecimentos0.zip indisponível ou inválido"),
    }
    assert any(term in message.casefold() for term in expected[broken]), message
    assert fetcher.attempts == fetcher.listings == {}
    assert _published(app) == []


@pytest.fixture
def local_archive(tmp_path, monkeypatch):
    if not RCLONE.is_file():
        pytest.skip(f"rclone ausente: {RCLONE}")
    for key in tuple(os.environ):
        if key.startswith("RCLONE_"):
            monkeypatch.delenv(key)
    config = tmp_path / "rclone-test.conf"
    config.touch()
    destination = tmp_path / "originais-local"
    destination.mkdir()
    monkeypatch.setenv("RCLONE_BIN", str(RCLONE))
    monkeypatch.setenv("RCLONE_CONFIG", str(config))
    monkeypatch.setenv("ICS_ORIGINAIS_REMOTE", str(destination))
    return destination


def _assert_archive(report, destination, files):
    assert report["originais_arquivados"] == len(REQUIRED)
    assert report["originais_bytes"] == sum(len(files[name]) for name in REQUIRED)
    assert {path.name: path.read_bytes() for path in (destination / NOV).iterdir()} == {
        name: files[name] for name in REQUIRED
    }


def test_24_arquiva_originais_locais_e_repete_apos_fluxo_interrompido(scenario, local_archive, monkeypatch):
    app, fetcher, _, workdir, _, run = scenario
    files = fetcher.months[NOV] = _month()
    first = "Estabelecimentos0.zip"
    fetcher.restart.add((NOV, first))
    fetcher.restart_after_blocks = 7
    fetch_stream = fetcher.fetch_stream

    @contextmanager
    def watch(source_id, url):
        if url.endswith("/" + first) and fetcher.attempts[NOV, first]:
            assert not (local_archive / NOV / first).exists(), "ZIP parcial no destino"
        assert not list(workdir.rglob("*.zip"))
        with fetch_stream(source_id, url) as stream:
            yield stream

    monkeypatch.setattr(fetcher, "fetch_stream", watch)
    report = run(archive=True)
    assert fetcher.attempts[NOV, first] == 2
    assert fetcher.completed[NOV, first] == 1
    _assert_archive(report, local_archive, files)
    assert not list(workdir.rglob("*.zip"))
    assert [row["referencia"] for row in _published(app)] == [NOV_REF]


def test_25_pede_arquivamento_e_refaz_cache_sem_original(scenario, local_archive):
    app, fetcher, storage, _, _, run = scenario
    files = fetcher.months[NOV] = _month()
    storage.pause = lambda: len(fetcher.completed) >= 5
    assert run()["status"] == "pausado"
    previous = fetcher.attempts.copy()
    assert len(previous) == 5
    assert not list(local_archive.iterdir())

    storage.pause = lambda: False
    _assert_archive(run(archive=True), local_archive, files)
    assert fetcher.attempts == Counter({(NOV, name): 1 for name in REQUIRED}) + previous
    assert [row["referencia"] for row in _published(app)] == [NOV_REF]


@pytest.fixture
def rclone_probe(tmp_path, monkeypatch):
    destination = tmp_path / "rclone-local"
    destination.mkdir()
    config = tmp_path / "rclone-empty.conf"
    config.touch()
    executable = tmp_path / "rclone-probe.exe"
    executable.touch()
    script = tmp_path / "rclone_probe.py"
    script.write_text(
        """
import json
import os
import sys
from pathlib import Path

root = Path(os.environ["ICS_ORIGINAIS_REMOTE"]).resolve()
args = sys.argv[1:]
command = next(arg for arg in args if arg in {"rcat", "lsjson", "moveto", "deletefile", "delete"})
paths = [Path(arg).resolve() for arg in args if arg.startswith(str(root))]
assert paths and all(path.is_relative_to(root) for path in paths)
target = paths[0]
fail = os.environ.get("ICS_FAKE_RCLONE_FAIL") == "1"
if command == "rcat":
    data = sys.stdin.buffer.read()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    if fail:
        print("erro simulado de envio " + "x" * 420 + " FIM-DO-ERRO", file=sys.stderr)
        sys.exit(1)
elif command == "lsjson":
    entry = {"Name": target.name, "Size": target.stat().st_size + int(fail), "IsDir": False}
    print(json.dumps(entry if "--stat" in args else [entry]))
elif command == "moveto":
    if fail:
        print("falha sintetica de promocao", file=sys.stderr)
        sys.exit(1)
    target.replace(paths[1])
else:
    target.unlink(missing_ok=True)
""",
        encoding="utf-8",
    )
    for key in tuple(os.environ):
        if key.startswith("RCLONE_"):
            monkeypatch.delenv(key)
    monkeypatch.setenv("RCLONE_BIN", str(executable))
    monkeypatch.setenv("RCLONE_CONFIG", str(config))
    monkeypatch.setenv("ICS_ORIGINAIS_REMOTE", str(destination))
    calls, failures = [], {}
    spawn = subprocess.Popen

    def launch(args, *positional, **kwargs):
        if not isinstance(args, (list, tuple)) or Path(args[0]) != executable:
            return spawn(args, *positional, **kwargs)
        command = next(arg for arg in args if arg in {"rcat", "lsjson", "moveto", "deletefile", "delete"})
        calls.append((command, tuple(args[1:])))
        ordinal = sum(previous == command for previous, _ in calls)
        selected = ordinal in failures.get(command, set())
        if command == "rcat" and ordinal in failures.get("spawn", set()):
            raise OSError("rclone sintético indisponível")
        env = dict(os.environ if kwargs.get("env") is None else kwargs["env"])
        env["ICS_FAKE_RCLONE_FAIL"] = str(int(selected))
        return spawn([sys.executable, "-B", str(script), *args[1:]], *positional, **{**kwargs, "env": env})

    monkeypatch.setattr(subprocess, "Popen", launch)
    return destination, calls, failures


def _manifest_group(month):
    return f"receita/manifesto/{month}"


def _manifest_files(manifest):
    return {entry["nome"]: entry for entry in manifest["arquivos"]}


def _latest_archive_manifest(storage, month=NOV):
    return json.loads(storage.get(storage.objects(_manifest_group(month))[-1]))


def _seed_pending(storage, month, files, pending):
    manifest = {
        "mes": month, "referencia": f"{month}-14",
        "arquivos": [
            {"nome": name, "url": f"{BASE}{month}/{name}", "bytes": len(payload),
             "tamanho": len(payload), "last_modified": LAST_MODIFIED,
             "sha256": hashlib.sha256(payload).hexdigest(),
             "arquivo_cold": "pendente" if name in pending else "ok"}
            for name, payload in files.items() if name in REQUIRED
        ],
    }
    storage.put(json.dumps(manifest).encode(), group=_manifest_group(month), reproducible=False)
    return manifest


def _assert_no_temporary_archive(destination):
    assert all(path.name.endswith(".zip") for path in destination.rglob("*") if path.is_file())


@pytest.mark.parametrize("failure", ["spawn", "rcat", "lsjson", "moveto"])
def test_26_f107d_envio_falha_sem_rebaixar_e_mes_publica(scenario, rclone_probe, capsys, failure):
    app, fetcher, storage, _, _, run = scenario
    destination, _, failures = rclone_probe
    failures[failure] = {1}
    files = fetcher.months[NOV] = _month()
    first = "Estabelecimentos0.zip"
    report = run(archive=True)

    assert fetcher.attempts == Counter({(NOV, name): 1 for name in REQUIRED})
    assert fetcher.completed == fetcher.attempts
    assert [item["referencia"] for item in _published(app)] == [NOV_REF]
    assert _presence(app) == [{"referencia": NOV_REF, "status": "presente"}]
    assert report["arquivos_pendentes"] == [first]
    error = report["erros_envio"][first]
    assert error and len(error) <= 300
    if failure == "rcat":
        assert error.endswith("FIM-DO-ERRO")
    assert any(
        first in line and any(word in line.casefold() for word in ("pendente", "envio", "falha", "rclone"))
        for line in capsys.readouterr().err.splitlines()
    )
    statuses = {name: entry["arquivo_cold"] for name, entry in
                _manifest_files(_latest_archive_manifest(storage)).items() if name in REQUIRED}
    assert statuses == {name: "pendente" if name == first else "ok" for name in REQUIRED}
    assert {path.name: path.read_bytes() for path in (destination / NOV).iterdir()} == {
        name: files[name] for name in REQUIRED if name != first
    }
    _assert_no_temporary_archive(destination)

    sent = sum(len(files[name]) for name in REQUIRED if name != first)
    assert report["bytes_enviados"] == sent
    assert report["bytes_trafegados"] >= sum(len(files[name]) for name in REQUIRED)
    assert report["segundos_envio"] > 0
    assert 0 <= report["segundos_bloqueado_envio"] <= report["segundos_envio"] + 0.001
    assert report["upload_bytes_por_segundo"] == pytest.approx(sent / report["segundos_envio"], rel=0.03)
    assert report["banco_bytes"] == app.execute(
        "SELECT pg_database_size(current_database()) AS size"
    ).fetchone()["size"] > 0
    assert report["segundos"] > 0 and report["hot_bytes"] > 0


def test_27_f107d_checkpoint_pendente_e_reusado_sem_download_ou_envio(scenario, rclone_probe):
    app, fetcher, storage, workdir, _, run = scenario
    destination, calls, failures = rclone_probe
    failures["rcat"] = {1}
    fetcher.months[NOV] = _month()
    storage.pause = lambda: len(fetcher.completed) == len(REQUIRED)
    assert run(archive=True)["status"] == "pausado"
    assert _published(app) == []
    assert fetcher.completed == Counter({(NOV, name): 1 for name in REQUIRED})
    marker = json.loads((workdir / NOV / "Estabelecimentos0.json").read_text(encoding="utf-8"))
    assert marker["arquivado"] == "pendente"
    attempts, before = fetcher.attempts.copy(), list(calls)
    _assert_no_temporary_archive(destination)

    storage.pause = lambda: False
    report = run(archive=True)
    assert [item["referencia"] for item in _published(app)] == [NOV_REF]
    assert fetcher.attempts == attempts and calls == before
    assert report["arquivos_pendentes"] == ["Estabelecimentos0.zip"]
    assert report["bytes_enviados"] == report["segundos_envio"] == report["segundos_bloqueado_envio"] == 0
    assert report["upload_bytes_por_segundo"] is None


def test_28_f107d_arquiva_pendentes_e_segunda_execucao_e_noop(scenario, rclone_probe):
    app, fetcher, storage, workdir, _, run = scenario
    destination, calls, _ = rclone_probe
    files = fetcher.months[NOV] = _month()
    names = REQUIRED[:2]
    original = _seed_pending(storage, NOV, files, names)
    fetcher.defer.add((NOV, names[0]))
    waited = []

    def sleep(seconds):
        assert calls == []
        waited.append(seconds)

    report = run(NOV, until=DEC, pending=True, on_sleep=sleep)
    assert len(waited) == 1 and 1100 < waited[0] <= 1201

    assert report["enviados"] == 2
    assert report["bytes_enviados"] == sum(len(files[name]) for name in names)
    assert report["sem_manifesto"] == [DEC]
    expected_attempts = Counter({(NOV, names[0]): 2, (NOV, names[1]): 1})
    assert fetcher.attempts == expected_attempts
    assert fetcher.listings == {}
    assert {path.name: path.read_bytes() for path in (destination / NOV).iterdir()} == {
        name: files[name] for name in names
    }
    for name in names:
        _manifest_files(original)[name]["arquivo_cold"] = "ok"
    assert _latest_archive_manifest(storage) == original
    assert len(storage.objects(_manifest_group(NOV))) == 2
    assert not list(workdir.rglob("*.zip"))
    _assert_no_temporary_archive(destination)

    before = list(calls)
    assert run(pending=True)["enviados"] == 0
    assert len(storage.objects(_manifest_group(NOV))) == 2
    assert calls == before and fetcher.attempts == expected_attempts
    for table in ("ingestion_run", "snapshot", "entity", "observation"):
        assert _count(app, table) == 0


def test_29_f107d_sha_divergente_nao_e_promovido(scenario, rclone_probe):
    app, fetcher, storage, _, _, run = scenario
    destination, calls, _ = rclone_probe
    files = _month()
    name = REQUIRED[0]
    original = _seed_pending(storage, NOV, files, [name])
    payload = files[name]
    fetcher.months[NOV] = {**files, name: payload[:-1] + bytes([payload[-1] ^ 1])}
    report = run(pending=True)

    assert report["enviados"] == report["bytes_enviados"] == 0
    assert fetcher.attempts == Counter({(NOV, name): 1})
    assert not any(command == "moveto" for command, _ in calls)
    assert not any(path.is_file() for path in destination.rglob("*"))
    _manifest_files(original)[name]["arquivo_cold"] = "divergente"
    assert _latest_archive_manifest(storage) == original
    assert len(storage.objects(_manifest_group(NOV))) == 2
    assert _count(app, "ingestion_run") == 0


def test_30_f107d_duas_falhas_consecutivas_pausam_e_salvam_progresso(scenario, rclone_probe):
    app, fetcher, storage, _, _, run = scenario
    destination, _, failures = rclone_probe
    failures["rcat"] = {1, 3, 4}
    files = fetcher.months[NOV] = _month()
    fetcher.months[DEC] = _month(DEC_REF)
    names = REQUIRED[:5]
    original = _seed_pending(storage, NOV, files, names)
    _seed_pending(storage, DEC, fetcher.months[DEC], [names[0]])
    report = run(NOV, until=DEC, pending=True)

    assert report["status"] == "pausado"
    assert report["enviados"] == 1
    assert fetcher.attempts == Counter({(NOV, name): 1 for name in names[:4]})
    assert {path.name: path.read_bytes() for path in (destination / NOV).iterdir()} == {
        names[1]: files[names[1]],
    }
    _manifest_files(original)[names[1]]["arquivo_cold"] = "ok"
    assert _latest_archive_manifest(storage) == original
    assert len(storage.objects(_manifest_group(NOV))) == 2
    assert len(storage.objects(_manifest_group(DEC))) == 1
    assert set(report["erros_envio"]) == {names[0], names[2], names[3]}
    _assert_no_temporary_archive(destination)
    assert _count(app, "ingestion_run") == 0


def test_31_f107d_fetch_deferred_nao_abre_rclone_antes_do_primeiro_bloco(
    scenario, rclone_probe, monkeypatch,
):
    app, fetcher, _, _, _, run = scenario
    _, calls, _ = rclone_probe
    fetcher.months[NOV] = _month()
    original_fetch = fetcher.fetch_stream
    first = (NOV, REQUIRED[0])
    slept = []

    @contextmanager
    def defer_on_iteration(source_id, url):
        with original_fetch(source_id, url) as stream:
            if fetcher.attempts[first] == 1 and url.endswith("/" + first[1]):
                def deferred():
                    yield from ()
                    raise FetchDeferred(source_id, time.time() + 1200)

                stream._blocks = deferred()
            yield stream

    def sleep(seconds):
        assert calls == [], "rclone acionado antes do primeiro bloco"
        slept.append(seconds)

    monkeypatch.setattr(fetcher, "fetch_stream", defer_on_iteration)
    report = run(archive=True, on_sleep=sleep)
    assert len(slept) == 1 and 1100 < slept[0] <= 1201
    assert fetcher.attempts[first] == 2
    assert report["originais_arquivados"] == len(REQUIRED)
    assert [item["referencia"] for item in _published(app)] == [NOV_REF]


def test_32_f107d_terceira_tentativa_da_receita_nao_envia(scenario, rclone_probe, monkeypatch):
    app, fetcher, storage, _, _, run = scenario
    destination, calls, _ = rclone_probe
    files = fetcher.months[NOV] = _month()
    name = REQUIRED[0]
    original_fetch = fetcher.fetch_stream
    uploads_before_file = []

    @contextmanager
    def interrupt_twice(source_id, url):
        first = url.endswith("/" + name)
        if first:
            uploads_before_file.append(sum(command == "rcat" for command, _ in calls))
            if fetcher.attempts[NOV, name] < 2:
                fetcher.restart.add((NOV, name))
                fetcher.restart_after_blocks = 7
        with original_fetch(source_id, url) as stream:
            yield stream

    monkeypatch.setattr(fetcher, "fetch_stream", interrupt_twice)
    report = run(archive=True)
    assert uploads_before_file == [0, 1, 2]
    assert fetcher.attempts[NOV, name] == 3
    assert fetcher.completed[NOV, name] == 1
    assert sum(command == "rcat" for command, _ in calls) == len(REQUIRED) + 1
    assert report["arquivos_pendentes"] == [name]
    assert report["bytes_enviados"] == sum(len(files[file]) for file in REQUIRED if file != name)
    assert _manifest_files(_latest_archive_manifest(storage))[name]["arquivo_cold"] == "pendente"
    assert not (destination / NOV / name).exists()
    _assert_no_temporary_archive(destination)
    assert [item["referencia"] for item in _published(app)] == [NOV_REF]


def _email_facts(app, run_id=None):
    return {
        row["cnpj"]: (row["valor"], row["ausencia"], row["estado"], row["extrator_versao"])
        for row in app.execute(
            """SELECT e.chave_natural AS cnpj, o.valor, o.ausencia, o.estado, o.extrator_versao
               FROM observation o JOIN entity e ON e.id = o.entity_id
               WHERE o.atributo = 'dominio_email' AND o.fonte = 'receita_cnpj'
                 AND (%s::bigint IS NULL OR o.ingestion_run_id = %s::bigint)""",
            (run_id, run_id),
        )
    }


def _establishments_with_email(addresses):
    rows = []
    for index, email in enumerate(addresses, 1):
        row = _establishment(order=f"{index:04d}")
        row[27] = email
        rows.append(row)
    return rows


def _company_with_nature(basic=BASIC, nature="2062"):
    row = _company(basic)
    row[2] = nature
    return row


def test_33_f107e_sanitiza_email_e_grava_so_dominio_ou_ausencia(scenario, capsys):
    app, fetcher, storage, workdir, _, run = scenario
    too_long = ".".join(["a" * 63] * 4 + ["br"])
    inputs = [
        ("PRIV_LOCAL_01@alias@SUB.EMPRESA.EXAMPLE.", "@empresa.example"),
        ("PRIV_LOCAL_02@gmail.com", "@-"),
        ("PRIV_LOCAL_03@portal.uol.com.br", "@-"),
        ("PRIV_LOCAL_04@-empresa.example", "@-"),
        ("PRIV_LOCAL_05@empresa-.example", "@-"),
        ("PRIV_LOCAL_06@empresa.c0m", "@-"),
        ("PRIV_LOCAL_07@empresa", "@-"),
        ("PRIV_LOCAL_08@empresa..example", "@-"),
        ("PRIV_LOCAL_09@id12345678901.example", "@-"),
        ("PRIV_LOCAL_10@" + too_long, "@-"),
        ("PRIV_LOCAL_11_SEM_ARROBA", "@-"),
        ("PRIV_LOCAL_12@id1234567890.example", "@id1234567890.example"),
        ("", "@"),
    ]
    rows = _establishments_with_email(raw for raw, _ in inputs)
    fetcher.months[NOV] = _month(establishments=rows, companies=[_company_with_nature()])
    report = run()
    kept = ["empresa.example", "id1234567890.example"]
    counters = {"mantidos": len(kept), "descartados": 10, "sem_email": 1, "pessoa_natural": 0,
                "compartilhados": 0}
    assert report["dominios_email"] == counters
    persisted_report = (workdir / NOV / "relatorio.json").read_text(encoding="utf-8")
    assert json.loads(persisted_report)["dominios_email"] == counters
    captured = capsys.readouterr()
    for domain in kept:
        assert domain not in json.dumps(report)
        assert domain not in persisted_report
        assert domain not in captured.out

    filtered = [
        row for file in _filtered(storage) for row in file if len(row) == 30
    ]
    assert {row[1]: row[27] for row in filtered} == {
        row[1]: marker for row, (_, marker) in zip(rows, inputs)
    }
    assert all(row[21:27] == [""] * 6 for row in filtered)
    facts = {}
    for row, (_, marker) in zip(rows, inputs):
        key = "".join(row[:3])
        value = marker[1:] if marker not in ("@", "@-") else None
        absence = {"@": "nao_informado", "@-": "removido"}.get(marker)
        facts[key] = (value, absence, "provavel", EXPECTED_EXTRACTOR)
    assert _email_facts(app) == facts
    assert app.execute(
        "SELECT DISTINCT estado FROM observation WHERE atributo <> 'dominio_email'"
    ).fetchall() == [{"estado": "confirmado"}]
    _assert_no_sensitive_content(
        app, storage, workdir, report, captured,
        ("PRIV_LOCAL_", PHONE, "700987655", "700987656"),
    )


def test_34_f107e_releitura_preserva_marcadores_e_recorte_antigo_sem_fato(scenario, offline):
    app, fetcher, _, workdir, _, _ = scenario
    storage, replay = offline
    markers = ["", "@", "@-", "@empresa.example", "@portal.uol.com.br", "@*"]
    rows = _establishments_with_email(markers)
    for row in rows:
        row[4] = row[4].replace("\x00", "")
    hashes, _ = _seed_legacy_recorte(storage, workdir, legacy=True, establishments=rows,
                                      companies=[_company_with_nature()])
    original = storage.get(hashes["Estabelecimentos0.zip"])
    report = replay()
    assert report["bytes_trafegados"] == 0
    assert fetcher.attempts == fetcher.listings == {}
    keys = ["".join(row[:3]) for row in rows]
    assert _email_facts(app) == {
        keys[1]: (None, "nao_informado", "provavel", EXPECTED_EXTRACTOR),
        keys[2]: (None, "removido", "provavel", EXPECTED_EXTRACTOR),
        keys[3]: ("empresa.example", None, "provavel", EXPECTED_EXTRACTOR),
        keys[4]: (None, "removido", "provavel", EXPECTED_EXTRACTOR),
        keys[5]: ("compartilhado", None, "nao_aplicavel", EXPECTED_EXTRACTOR),
    }
    assert sum(report["dominios_email"].values()) == report["estabelecimentos_sao_carlos"] == len(rows)
    assert len(_presence(app, keys[0])) == 1
    assert storage.get(hashes["Estabelecimentos0.zip"]) == original
    tables = ("ingestion_run", "snapshot", "observation")
    before_counts = {table: _count(app, table) for table in tables}
    before_objects = list(storage.objects(_manifest_group(NOV)))
    assert replay()["status"] == "ja_publicado"
    assert {table: _count(app, table) for table in tables} == before_counts
    assert list(storage.objects(_manifest_group(NOV))) == before_objects


@pytest.mark.parametrize("missing", [True, False], ids=["ausente", "sem-dominios"])
def test_35_f107e_lista_indisponivel_falha_sem_publicar(scenario, monkeypatch, missing):
    from ics.importers import cnpj

    app, fetcher, storage, workdir, _, run = scenario
    raw = "PRIV_LISTA_AUSENTE@empresa.example"
    fetcher.months[NOV] = _month(establishments=_establishments_with_email([raw]))
    path_open = Path.open
    consulted = []

    def read_rules(path, mode="r", *args, **kwargs):
        if path.name != "email_dominios_livres.txt":
            return path_open(path, mode, *args, **kwargs)
        consulted.append(path)
        if missing:
            raise FileNotFoundError(path)
        return io.BytesIO(b"# sem dominios\n") if "b" in mode else io.StringIO("# sem dominios\n")

    try:
        with monkeypatch.context() as isolated:
            isolated.setattr(Path, "open", read_rules)
            try:
                importlib.reload(cnpj)
                _must_fail(run)
            except (ValueError, RuntimeError, OSError) as error:
                assert re.search(r"email|lista|dom.nio", str(error), re.IGNORECASE)
    finally:
        importlib.reload(cnpj)
    assert consulted
    assert _published(app) == []
    assert _email_facts(app) == {}
    assert not any(group.startswith("receita/sao-carlos/") for group, _, _ in storage.writes)
    assert not list(workdir.rglob("*.csv.gz"))


def _read_recorte(data):
    return list(csv.reader(io.StringIO(gzip.decompress(data).decode("latin-1")), delimiter=";"))


def _verified_recortes(storage, workdir, month):
    entries = _manifest_files(_latest_archive_manifest(storage, month))
    result = {}
    for name in REQUIRED:
        stem = Path(name).stem
        cache = (workdir / month / f"{stem}.csv.gz").read_bytes()
        marker = json.loads((workdir / month / f"{stem}.json").read_text(encoding="utf-8"))
        expected_hash = hashlib.sha256(cache).hexdigest()
        assert marker["recorte_sha256"] == entries[name]["recorte_sha256"] == expected_hash, name
        assert storage.get(expected_hash) == cache, name
        result[name] = cache
    return result


def test_36_emenda1_naturais_e_compartilhados_nao_vazam_apos_o_mes(scenario, capsys):
    app, fetcher, storage, workdir, _, run = scenario
    retained = "exato-tres.example"
    shared = "quatro-compartilhado.example"
    natural_2135 = "privado-2135.example"
    natural_4xxx = "privado-4xxx.example"
    missing_company = "empresa-ausente.example"
    # O quarto básico do domínio compartilhado entrou no recorte em novembro e depois mudou de município.
    known = _establishment("SH000004", order="0001")
    known[27] = ""
    fetcher.months[NOV] = _month(establishments=[known], companies=[_company_with_nature("SH000004")])
    run()

    cases = [
        ("EX000001", "0001", "7079", "loja." + retained, "2062", "@" + retained),
        ("EX000001", "0002", "7079", retained, "2062", "@" + retained),
        ("EX000002", "0001", "7079", retained, "2062", "@" + retained),
        ("EX000003", "0001", "7079", retained, "2062", "@" + retained),
        ("SH000001", "0001", "7079", "loja." + shared, "2062", "@*"),
        ("SH000002", "0001", "7079", shared, "2062", "@*"),
        ("SH000003", "0001", "7079", shared, "2135", "@-"),
        ("SH000004", "0001", "1234", shared, "2062", "@*"),
        ("NA000001", "0001", "7079", natural_2135, "2135", "@-"),
        ("NA000002", "0001", "7079", natural_4xxx, "4014", "@-"),
        ("NA000003", "0001", "7079", missing_company, None, "@-"),
    ]
    establishments, companies, expected = [], {}, {}
    for basic, order, municipality, domain, nature, marker in cases:
        row = _establishment(basic, order=order, municipality=municipality)
        row[27] = f"PRIV_EMENDA_{basic}@{domain}"
        establishments.append(row)
        expected["".join(row[:3])] = marker
        if nature:
            companies[basic] = _company_with_nature(basic, nature)
    fetcher.months[DEC] = _month(
        DEC_REF, establishments=establishments, companies=list(companies.values()), simples=[],
    )
    report = run(DEC)
    counts = report["dominios_email"]
    assert counts == {"mantidos": 4, "descartados": 0, "sem_email": 0,
                      "pessoa_natural": 4, "compartilhados": 3}
    assert report["fora_do_territorio"] == 1
    assert sum(counts.values()) == report["estabelecimentos_sao_carlos"] + report["fora_do_territorio"] == len(cases)
    recortes = _verified_recortes(storage, workdir, DEC)
    assert {
        "".join(row[:3]): row[27] for name, data in recortes.items()
        if name.startswith("Estabelecimentos") for row in _read_recorte(data)
    } == expected
    facts = {
        "@-": (None, "removido", "provavel", EXPECTED_EXTRACTOR),
        "@*": ("compartilhado", None, "nao_aplicavel", EXPECTED_EXTRACTOR),
        "@" + retained: (retained, None, "provavel", EXPECTED_EXTRACTOR),
    }
    assert _email_facts(app, report["run_id"]) == {key: facts[marker] for key, marker in expected.items()}
    _assert_no_sensitive_content(
        app, storage, workdir, report, capsys.readouterr(),
        (shared, natural_2135, natural_4xxx, missing_company, "PRIV_EMENDA_"),
    )


def test_37_emenda1_psl_normaliza_idn_e_aplica_curinga_e_excecao(scenario, capsys):
    from ics.importers import cnpj

    app, fetcher, storage, workdir, _, run = scenario
    cases = [
        ("SUB.CAFÉ.COM.BR.", "@xn--caf-dma.com.br"),
        ("sub.XN--CAF-DMA.COM.BR", "@xn--caf-dma.com.br"),
        ("x.empresateste.xn--55qx5d.cn", "@empresateste.xn--55qx5d.cn"),
        ("a.b.z.ck", "@b.z.ck"),
        ("a.b.www.ck", "@www.ck"),
        ("z.ck", "@-"),
        ("com.br", "@-"),
        ("PORTAL.EMPRESA.COM.BR", "@empresa.com.br"),
        ("mais.gmail.com", "@-"),
    ]
    rows = _establishments_with_email(f"PRIV_PSL_{i}@{domain}" for i, (domain, _) in enumerate(cases))
    fetcher.months[NOV] = _month(establishments=rows, companies=[_company_with_nature()])
    report = run()
    policy = cnpj.load_free_email_domains(), cnpj.load_public_suffixes()
    assert cnpj.sanitize_email("local@SUB.CAFE\u0301.COM.BR", policy, raw=True) == "@xn--caf-dma.com.br"
    expected = {"".join(row[:3]): marker for row, (_, marker) in zip(rows, cases)}
    recortes = _verified_recortes(storage, workdir, NOV)
    assert {"".join(row[:3]): row[27] for row in _read_recorte(recortes["Estabelecimentos0.zip"])} == expected
    assert _email_facts(app) == {
        key: (marker[1:], None, "provavel", EXPECTED_EXTRACTOR) if marker != "@-"
        else (None, "removido", "provavel", EXPECTED_EXTRACTOR)
        for key, marker in expected.items()
    }
    counts = report["dominios_email"]
    assert (counts["mantidos"], counts["descartados"], sum(counts.values())) == (6, 3, len(cases))
    assert sum(counts.values()) == report["estabelecimentos_sao_carlos"]
    _assert_no_sensitive_content(app, storage, workdir, report, capsys.readouterr(), ("PRIV_PSL_",))


@pytest.mark.parametrize("content", [None, "// sem regras\n", "!com\n"],
                         ids=["ausente", "vazia", "excecao-invalida"])
def test_38_emenda1_psl_indisponivel_falha_sem_publicacao(scenario, monkeypatch, tmp_path, content):
    from ics.importers import cnpj

    app, fetcher, storage, workdir, _, run = scenario
    path = tmp_path / "public_suffix_list.dat"
    if content is not None:
        path.write_text(content, encoding="utf-8")
    monkeypatch.setattr(cnpj, "PUBLIC_SUFFIX_LIST_PATH", path)
    fetcher.months[NOV] = _month(companies=[_company_with_nature()])

    with pytest.raises(RuntimeError, match="public_suffix_list.dat"):
        run()
    assert _published(app) == []
    assert _email_facts(app) == {}
    assert app.execute("SELECT estado FROM ingestion_run").fetchall() == [{"estado": "falhou"}]
    assert not storage.writes
    assert not list(workdir.rglob("*.csv.gz"))


def test_39_emenda1_reinicio_entre_recortes_preserva_redacao_e_manifesto(
    scenario, cluster, monkeypatch, tmp_path, capsys,
):
    from ics.importers import cnpj

    app, fetcher, storage, workdir, _, run = scenario
    domain = "reinicio-compartilhado.example"
    basics = [f"RI{index:06d}" for index in range(1, 5)]
    rows = [_establishment(basic) for basic in basics]
    for row in rows:
        row[27] = f"PRIV_REINICIO@{domain}"
    files = _month(establishments=rows[:2], companies=[_company_with_nature(basic) for basic in basics])
    files["Estabelecimentos1.zip"] = _zip("K3241.K03200Y1.D61113.ESTABELE", rows[2:])
    fetcher.months[NOV] = files

    save = cnpj.save_json

    def stop_between_files(path, value):
        save(path, value)
        if path.name == "Estabelecimentos0.json" and (path.parent / ".redacao-email.json").is_file():
            raise RuntimeError("interrupção sintética entre recortes")

    with monkeypatch.context() as isolated:
        isolated.setattr(cnpj, "save_json", stop_between_files)
        with pytest.raises(RuntimeError, match="interrupção sintética entre recortes"):
            run()
    assert _published(app) == []
    assert not storage.writes
    assert fetcher.completed == Counter({(NOV, name): 1 for name in REQUIRED})
    folder = workdir / NOV
    assert {row[27] for row in _read_recorte((folder / "Estabelecimentos0.csv.gz").read_bytes())} == {"@*"}
    assert {row[27] for row in _read_recorte((folder / "Estabelecimentos1.csv.gz").read_bytes())} == {"@" + domain}
    attempts = fetcher.attempts.copy()
    resumed = run()
    assert fetcher.attempts == attempts
    assert [row["referencia"] for row in _published(app)] == [NOV_REF]
    resumed_recortes = _verified_recortes(storage, workdir, NOV)
    resumed_facts = _email_facts(app)
    assert resumed_facts == {
        "".join(row[:3]): ("compartilhado", None, "nao_aplicavel", EXPECTED_EXTRACTOR) for row in rows
    }
    assert sum(resumed["dominios_email"].values()) == len(rows)
    _assert_no_sensitive_content(
        app, storage, workdir, resumed, capsys.readouterr(), (domain, "PRIV_REINICIO"),
    )

    _, connect = cluster
    with connect("postgres", "test_admin") as admin:
        admin.execute("CREATE DATABASE importer_redacao_probe TEMPLATE temporal_template OWNER dev_owner")
    baseline_fetcher, baseline_storage = _Fetcher(), _Storage()
    baseline_fetcher.months[NOV] = files
    baseline_workdir = tmp_path / "redacao-sem-interrupcao"
    with connect("importer_redacao_probe", "dev_app") as baseline_app:
        baseline = cnpj.main(
            ["--env", "dev", "--mes", NOV], fetcher=baseline_fetcher, storage=baseline_storage,
            conn=baseline_app, workdir=baseline_workdir, sleep=lambda _: pytest.fail("espera inesperada"),
        )
        assert _email_facts(baseline_app) == resumed_facts
    assert baseline["dominios_email"] == resumed["dominios_email"]
    assert _verified_recortes(baseline_storage, baseline_workdir, NOV) == resumed_recortes
    assert _latest_archive_manifest(baseline_storage) == _latest_archive_manifest(storage)


def test_40_emenda1_territorio_e_classificador_nao_consumem_dominio_email():
    for path in (ROOT / "ics" / "classify.py", ROOT / "ics" / "geo" / "territorio.py"):
        assert "dominio_email" not in path.read_text(encoding="utf-8"), path


@pytest.mark.parametrize("aprovado", [True, False], ids=["sha-aprovado", "sha-diferente"])
def test_90_adr010_substituicao_explicita(scenario, monkeypatch, aprovado):
    from ics.importers import cnpj

    app, fetcher, storage, _, _, run = scenario
    name, alt = "Estabelecimentos6.zip", "Estabelecimentos6-RF0819000032530.zip"
    files = dict(_month())
    good = files[name]
    files[name], files[alt] = good[: len(good) // 2], good
    fetcher.months[NOV] = files
    monkeypatch.setitem(globals(), "REQUIRED", (*REQUIRED, alt))
    digest = hashlib.sha256(good).hexdigest() if aprovado else "0" * 64
    monkeypatch.setattr(cnpj, "SUBSTITUICOES", {NOV: {name: (alt, digest)}})
    if not aprovado:
        _must_fail(run)
        assert _published(app) == []
        return
    report = run()
    assert report["status"] == "publicado" and report["substituicoes"] == {name: alt}
    assert fetcher.attempts[(NOV, name)] == 0 and fetcher.attempts[(NOV, alt)] == 1
    manifest = [json.loads(data) for group, _, data in storage.writes if group == f"receita/manifesto/{NOV}"][-1]
    item = {entry["nome"]: entry for entry in manifest["arquivos"]}[name]
    assert item["arquivo_origem"] == alt and item["sha256"] == digest and item["url"].endswith(alt)


def test_linha_identica_em_dois_arquivos_conta_uma_vez(scenario):
    app, fetcher, _, _, _, run = scenario
    files = _month()
    prior = "D" + NOV_REF.replace(day=NOV_REF.day - 1).strftime("%y%m%d")[1:]
    files["Estabelecimentos1.zip"] = _zip(f"K3241.K03200Y1.{prior}.ESTABELE", [_establishment()])
    fetcher.months.update({NOV: files})
    report = run()
    assert report["linhas_repetidas_identicas"] == 1
    assert report["estabelecimentos_sao_carlos"] == 1
    assert _presence(app) == [{"referencia": NOV_REF, "status": "presente"}]


def _coverage_fixture_month(reference, total=100, *, missing=(), closed=()):
    basics = [f"A{index:07d}" for index in range(total)]
    establishments = [_establishment(basic=basic, order="0001", status="08" if index in closed else "02")
                      for index, basic in enumerate(basics) if index not in missing]
    companies = [_company(basic) for basic in basics]
    simples = [_simple(basic) for basic in basics]
    return _month(reference, establishments=establishments, companies=companies, simples=simples)


def _coverage_snapshot(app, reference):
    row = app.execute("SELECT cobertura FROM snapshot WHERE referencia=%s", (reference,)).fetchone()
    return row["cobertura"]


def test_snapshot_is_complete_when_no_coverage_trigger_applies(scenario):
    app, fetcher, _, _, _, run = scenario
    fetcher.months[NOV] = _month()
    report = run()
    assert report["cobertura"] == _coverage_snapshot(app, NOV_REF) == "completa"
    assert report["cobertura_motivos"]["linhas_repetidas_identicas"] == {
        "disparado": False, "quantidade": 0,
    }
    assert report["cobertura_motivos"]["snapshot_anterior"] is None


def test_identical_repeated_establishment_makes_snapshot_partial(scenario):
    app, fetcher, _, _, _, run = scenario
    files = _month()
    prior = "D" + NOV_REF.replace(day=NOV_REF.day - 1).strftime("%y%m%d")[1:]
    files["Estabelecimentos1.zip"] = _zip(
        f"K3241.K03200Y1.{prior}.ESTABELE", [_establishment()])
    fetcher.months[NOV] = files
    report = run()
    assert report["cobertura"] == _coverage_snapshot(app, NOV_REF) == "parcial"
    assert report["cobertura_motivos"]["linhas_repetidas_identicas"] == {
        "disparado": True, "quantidade": 1,
    }


def test_missing_previous_month_closed_establishment_is_partial_and_not_absent(scenario):
    app, fetcher, _, _, _, run = scenario
    fetcher.months[NOV] = _coverage_fixture_month(NOV_REF, closed={0})
    run(NOV)
    fetcher.months[DEC] = _coverage_fixture_month(DEC_REF, missing={0})
    report = run(DEC)
    reasons = report["cobertura_motivos"]
    missing_cnpj = "A0000000" + "0001" + "99"
    assert reasons["baixados_anteriores_ausentes"] == {"disparado": True, "quantidade": 1}
    assert reasons["chaves_ausentes_acima_1_porcento"]["disparado"] is False
    assert report["cobertura"] == _coverage_snapshot(app, DEC_REF) == "parcial"
    assert _presence(app, missing_cnpj) == [
        {"referencia": NOV_REF, "status": "presente"},
        {"referencia": DEC_REF, "status": "desconhecido"},
    ]


def test_more_than_one_percent_missing_keys_makes_snapshot_partial(scenario):
    app, fetcher, _, _, _, run = scenario
    fetcher.months[NOV] = _coverage_fixture_month(NOV_REF)
    run(NOV)
    fetcher.months[DEC] = _coverage_fixture_month(DEC_REF, missing={0, 1})
    report = run(DEC)
    reason = report["cobertura_motivos"]["chaves_ausentes_acima_1_porcento"]
    assert reason == {"disparado": True, "quantidade": 2, "total_anterior": 100, "percentual": 2.0}
    assert report["cobertura"] == _coverage_snapshot(app, DEC_REF) == "parcial"
