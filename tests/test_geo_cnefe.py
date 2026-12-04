"""Testes sintéticos F1-08 (TDD): parser/normalização CNEFE 2022 e matching determinístico.

Sem rede e sem banco de dados. Define o contrato esperado de ``ics.geo.cnefe``.
"""

from __future__ import annotations

import pytest


def _cnefe_module():
    return pytest.importorskip(
        "ics.geo.cnefe",
        reason="ics.geo.cnefe ainda não implementado (testes criados antes do código — F1-08)",
    )


def test_report_path_is_separate_by_environment(tmp_path):
    cnefe = _cnefe_module()
    report = {
        "run_id": 1, "source_url": "https://example.test", "attribution": "fixture",
        "sha256": "a" * 64, "bytes": 1, "cnefe_rows": 0, "active_establishments": 0,
        "matches": {}, "seconds": 0, "peak_rss_bytes": 0, "disk_free_bytes": 0,
        "validation_sample": [], "by_neighborhood": {},
    }
    dev_path = cnefe._write_report({**report, "env": "dev"}, reviews_dir=tmp_path)
    lab_path = cnefe._write_report({**report, "env": "lab"}, reviews_dir=tmp_path)
    assert dev_path.name == "F1-08-geolocalizacao.md"
    assert lab_path.name == "F1-08-geolocalizacao-lab.md"
    assert "Execução DEV" in dev_path.read_text(encoding="utf-8")
    assert "Execução LAB" in lab_path.read_text(encoding="utf-8")


def _cnefe_row(
    *,
    cod_unico: str,
    cep: str,
    tipo: str = "RUA",
    titulo: str = "",
    nome: str = "SAO CARLOS",
    numero: str = "100",
    modificador: str = "",
    lat: str = "-22,017500",
    lon: str = "-47,890800",
    nv_geo: str = "1",
    especie: str = "1",
) -> dict[str, str]:
    return {
        "COD_UNICO_ENDERECO": cod_unico,
        "CEP": cep,
        "NOM_TIPO_SEGLOGR": tipo,
        "NOM_TITULO_SEGLOGR": titulo,
        "NOM_SEGLOGR": nome,
        "NUM_ENDERECO": numero,
        "MODIFICADOR": modificador,
        "LATITUDE": lat,
        "LONGITUDE": lon,
        "NV_GEO_COORD": nv_geo,
        "COD_ESPECIE": especie,
    }


def test_normalize_logradouro_accents_and_abbreviations() -> None:
    cnefe = _cnefe_module()

    assert cnefe.normalize_logradouro("R. São Carlos") == cnefe.normalize_logradouro("RUA SAO CARLOS")
    assert cnefe.normalize_logradouro("Av. Trabalhador São-Carlense") == cnefe.normalize_logradouro(
        "AVENIDA TRABALHADOR SAO-CARLENSE"
    )
    assert cnefe.normalize_logradouro("Pça. Voluntários da Pátria") == cnefe.normalize_logradouro(
        "PRACA VOLUNTARIOS DA PATRIA"
    )
    assert cnefe.normalize_logradouro("Al. dos Crisântemos") == cnefe.normalize_logradouro(
        "ALAMEDA DOS CRISANTEMOS"
    )
    assert cnefe.normalize_logradouro("  rua   episcopal  ") == cnefe.normalize_logradouro(
        "RUA EPISCOPAL"
    )


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("123", (123, "")),
        ("00123", (123, "")),
        ("123A", (123, "A")),
        ("123-b", (123, "B")),
        ("123 B", (123, "B")),
        ("S/N", (None, "")),
        ("s/n", (None, "")),
        ("SN", (None, "")),
        ("S.N.", (None, "")),
        ("0", (None, "")),
        ("", (None, "")),
        (None, (None, "")),
    ],
)
def test_normalize_numero_sn_and_letter_suffix(raw: str | None, expected: tuple[int | None, str]) -> None:
    cnefe = _cnefe_module()
    assert cnefe.normalize_numero(raw) == expected


def test_parse_cnefe_row_handles_comma_coords_and_missing_number() -> None:
    cnefe = _cnefe_module()

    row_num = _cnefe_row(
        cod_unico="3548906001",
        cep="13560-001",
        tipo="AV",
        nome="SÃO CARLOS",
        numero="1500",
        modificador="A",
        lat="-22,015100",
        lon="-47,891200",
    )
    parsed = cnefe.parse_cnefe_row(row_num)
    assert parsed is not None
    assert parsed["cep"] == "13560001"
    assert parsed["logradouro_norm"] == cnefe.normalize_logradouro("AVENIDA SAO CARLOS")
    assert parsed["numero"] == 1500
    assert parsed["sufixo"] == "A"
    assert parsed["lat"] == pytest.approx(-22.0151)
    assert parsed["lon"] == pytest.approx(-47.8912)

    # CNEFE sem número (ex.: NUM_ENDERECO = "0" ou vazio) não falha e fica com numero=None.
    row_sn = _cnefe_row(
        cod_unico="3548906002",
        cep="13560-001",
        tipo="RUA",
        nome="EPISCOPAL",
        numero="0",
        lat="-22.018000",
        lon="-47.892000",
    )
    parsed_sn = cnefe.parse_cnefe_row(row_sn)
    assert parsed_sn is not None
    assert parsed_sn["numero"] is None
    assert parsed_sn["lat"] == pytest.approx(-22.018)


def test_match_levels_exact_street_cep_and_not_found() -> None:
    cnefe = _cnefe_module()
    rows = [
        cnefe.parse_cnefe_row(
            _cnefe_row(
                cod_unico="c1",
                cep="13560001",
                tipo="RUA",
                nome="EPISCOPAL",
                numero="100",
                lat="-22.0100",
                lon="-47.8900",
            )
        ),
        cnefe.parse_cnefe_row(
            _cnefe_row(
                cod_unico="c2",
                cep="13560001",
                tipo="RUA",
                nome="EPISCOPAL",
                numero="140",
                lat="-22.0110",
                lon="-47.8910",
            )
        ),
        cnefe.parse_cnefe_row(
            _cnefe_row(
                cod_unico="c3",
                cep="13560001",
                tipo="AVENIDA",
                nome="SAO CARLOS",
                numero="500",
                lat="-22.0130",
                lon="-47.8930",
            )
        ),
    ]
    index = cnefe.build_cnefe_index(rows)

    # 1. Nível numero_exato (com abreviação e acento)
    exact = cnefe.match_address(
        {"cep": "13560-001", "logradouro": "R. Episcopál", "numero": "100"},
        index,
    )
    assert exact["nivel"] == "numero_exato"
    assert exact["lat"] == pytest.approx(-22.0100)
    assert exact["lon"] == pytest.approx(-47.8900)

    # 2. Nível logradouro_cep (número 112 mais próximo de 100 que de 140 → distância 12)
    street = cnefe.match_address(
        {"cep": "13560001", "logradouro": "RUA EPISCOPAL", "numero": "112"},
        index,
    )
    assert street["nivel"] == "logradouro_cep"
    assert street["distancia_numero"] == 12
    assert street["lat"] == pytest.approx(-22.0100)
    assert street["lon"] == pytest.approx(-47.8900)

    # 3. Nível cep (logradouro diferente, mesmo CEP → centroide dos 3 pontos do CEP)
    by_cep = cnefe.match_address(
        {"cep": "13560001", "logradouro": "RUA INEXISTENTE", "numero": "10"},
        index,
    )
    assert by_cep["nivel"] == "cep"
    assert by_cep["lat"] == pytest.approx((-22.0100 - 22.0110 - 22.0130) / 3)
    assert by_cep["lon"] == pytest.approx((-47.8900 - 47.8910 - 47.8930) / 3)

    # 4. Nível nao_localizado (CEP ausente → nunca inventa coordenada)
    missing = cnefe.match_address(
        {"cep": "99999999", "logradouro": "RUA QUALQUER", "numero": "1"},
        index,
    )
    assert missing["nivel"] == "nao_localizado"
    assert missing["lat"] is None
    assert missing["lon"] is None


def test_match_tie_computes_centroid_and_records_tie() -> None:
    cnefe = _cnefe_module()
    rows = [
        cnefe.parse_cnefe_row(
            _cnefe_row(
                cod_unico="tie-1",
                cep="13560100",
                tipo="RUA",
                nome="GEMINIANO COSTA",
                numero="200",
                lat="-22.0200",
                lon="-47.8800",
            )
        ),
        cnefe.parse_cnefe_row(
            _cnefe_row(
                cod_unico="tie-2",
                cep="13560100",
                tipo="RUA",
                nome="GEMINIANO COSTA",
                numero="200",
                lat="-22.0220",
                lon="-47.8820",
            )
        ),
    ]
    index = cnefe.build_cnefe_index(rows)

    res = cnefe.match_address(
        {"cep": "13560-100", "logradouro": "RUA GEMINIANO COSTA", "numero": "200"},
        index,
    )
    assert res["nivel"] == "numero_exato"
    assert res["empate"] is True
    assert res["lat"] == pytest.approx(-22.0210)
    assert res["lon"] == pytest.approx(-47.8810)


def test_match_sn_address_and_cnefe_without_number() -> None:
    cnefe = _cnefe_module()
    rows = [
        cnefe.parse_cnefe_row(
            _cnefe_row(
                cod_unico="sn-1",
                cep="13560200",
                tipo="ESTRADA",
                nome="MUNICIPAL",
                numero="0",
                lat="-22.0300",
                lon="-47.8700",
            )
        ),
    ]
    index = cnefe.build_cnefe_index(rows)

    res = cnefe.match_address(
        {"cep": "13560-200", "logradouro": "EST. MUNICIPAL", "numero": "S/N"},
        index,
    )
    assert res["nivel"] in ("logradouro_cep", "cep")
    assert res["lat"] == pytest.approx(-22.0300)
    assert res["lon"] == pytest.approx(-47.8700)


def test_match_is_idempotent_and_order_independent() -> None:
    cnefe = _cnefe_module()
    r1 = cnefe.parse_cnefe_row(
        _cnefe_row(cod_unico="o1", cep="13560300", tipo="RUA", nome="ALFA", numero="50", lat="-22.01", lon="-47.88")
    )
    r2 = cnefe.parse_cnefe_row(
        _cnefe_row(cod_unico="o2", cep="13560300", tipo="RUA", nome="ALFA", numero="50", lat="-22.02", lon="-47.89")
    )
    idx_a = cnefe.build_cnefe_index([r1, r2])
    idx_b = cnefe.build_cnefe_index([r2, r1])

    addr = {"cep": "13560-300", "logradouro": "R. ALFA", "numero": "50"}
    first = cnefe.match_address(addr, idx_a)
    second = cnefe.match_address(addr, idx_a)
    reordered = cnefe.match_address(addr, idx_b)

    assert first == second
    assert first == reordered
