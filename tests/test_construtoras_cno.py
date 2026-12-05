"""Testes unitários do parser em streaming do CNO (somente fixtures inventadas)."""

from __future__ import annotations

import inspect
import json

import pytest

from ics.construtoras.cno import (
    CNOHeaderError,
    CNONiFormatError,
    parse_cno_stream,
)


# Cabeçalho seguindo o layout oficial de 5 arquivos (cno-metadados.pdf).
CNO_HEADER = (
    "CNO,NI do responsável,Qualificação do responsável,Nome empresarial,Nome,"
    "Situação,Data da situação,Data de início,Data de registro,Nome do município,Estado,"
    "CEP,Logradouro,Número do logradouro,Complemento,Caixa postal,Bairro,Localização,Área total"
)


def _cnpj_with_dv(base12: str) -> str:
    """Calcula os 2 dígitos verificadores oficiais (numérico ou alfanumérico) para fixture."""
    nums = [ord(c) - 48 for c in base12.upper()]
    for weights in ((5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2),
                    (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)):
        rem = sum(v * w for v, w in zip(nums, weights)) % 11
        nums.append(0 if rem < 2 else 11 - rem)
    return base12.upper() + f"{nums[12]}{nums[13]}"


CNPJ_NUM_1 = _cnpj_with_dv("123456780001")
CNPJ_NUM_2 = _cnpj_with_dv("987654320001")
CNPJ_ALFA_1 = _cnpj_with_dv("AB12CD34EF56")


def _one_shot(lines):
    for line in lines:
        yield line


def test_streaming_layout_oficial_papeis_areas_totais_e_sem_cpf():
    cpf_ficticio = "11122233344"
    cno_lines = _one_shot([
        CNO_HEADER,
        f"900000000001,{CNPJ_NUM_1},0064,ALFA EMPREENDIMENTOS LTDA,RESIDENCIAL SOL 111.222.333-44,"
        "ATIVA,2026-01-10,2026-01-01,2026-01-05,SAO CARLOS,SP,13560000,RUA A,100,APTO 12,CP 99,CENTRO,URBANA,1200.50",
        f"900000000002,{cpf_ficticio},0070,,CASA PARTICULAR,ATIVA,2026-01-10,2026-01-01,2026-01-05,"
        "SAO CARLOS,SP,13560000,RUA B,200,CASA 2,CP 10,CENTRO,URBANA,150.00",
        "900000000003,,0070,,OBRA SEM NI,ATIVA,2026-01-10,2026-01-01,2026-01-05,"
        "SAO CARLOS,SP,13560000,RUA C,300,,,CENTRO,URBANA,80.00",
        f"900000000004,{CNPJ_ALFA_1},0053,BETA CONSTRUTORA contato@exemplo.com,TORRE NORTE,"
        "PARALISADA,2026-02-01,2025-05-01,2025-05-02,SAO CARLOS,SP,13560000,AV B,50,SALA 3,CP 77,VILA,URBANA,3400.00",
    ])
    cnaes_lines = _one_shot([
        "CNO,CNAE,Data de registro",
        "900000000001,4110700,2026-01-05",
        "900000000002,4120400,2026-01-05",
    ])
    # Caixa e acentos variados como no PDF (Tipo de Obra, Tipo de Area, Tipo de Área Complementar)
    areas_lines = _one_shot([
        "CNO,Categoria,Destinacao,Tipo de Obra,Tipo de Area,Tipo de Área Complementar,Metragem",
        "900000000001,OBRA NOVA,RESIDENCIAL MULTIFAMILIAR,ALVENARIA,PRINCIPAL,GARAGEM,1200.50",
        "900000000002,OBRA NOVA,RESIDENCIAL UNIFAMILIAR,ALVENARIA,PRINCIPAL,,150.00",
    ])
    vinculos_lines = _one_shot([
        "CNO,NI do responsável,Qualificação do contribuinte,Data de início,Data de fim,Data de registro",
        f"900000000001,{CNPJ_NUM_2},0111,2026-01-01,,2026-01-05",
        f"900000000001,{CNPJ_ALFA_1},0110,2026-01-01,,2026-01-05",
        f"900000000001,{cpf_ficticio},0070,2026-01-01,,2026-01-05",
    ])
    totais_lines = _one_shot([
        "Total de obras,Total de cnaes,Total de áreas,Total de vínculos",
        "4,2,2,3",
    ])

    stats = {}
    gen = parse_cno_stream(
        cno_lines,
        cnaes_lines=cnaes_lines,
        areas_lines=areas_lines,
        vinculos_lines=vinculos_lines,
        totais_lines=totais_lines,
        stats=stats,
    )
    assert inspect.isgenerator(gen)
    records = list(gen)

    assert len(records) == 2
    serialized = json.dumps({"records": records, "stats": stats}, ensure_ascii=False)
    assert cpf_ficticio not in serialized
    assert "111.222.333-44" not in serialized
    assert "APTO 12" not in serialized
    assert "CP 99" not in serialized

    r1, r2 = records
    assert r1["qualificacao"] == {"codigo": "0064", "papel_declarado": "incorporador"}
    assert r1["nome_obra"] == "RESIDENCIAL SOL [REMOVIDO]"
    assert r1["numero"] == "100"
    assert r1["situacao_cadastral_cno"] == "ATIVA"
    assert "em_execucao" not in serialized
    assert not {"regulatoria", "construtiva", "comercial"}.intersection(r1.keys())
    assert r1["areas"][0]["tipo_obra"] == "ALVENARIA"
    assert r1["areas"][0]["tipo_area"] == "PRINCIPAL"
    assert r1["areas"][0]["tipo_area_complementar"] == "GARAGEM"
    assert r1["vinculos"][0]["qualificacao"] == {"codigo": "0111", "papel_declarado": "sociedade_lider_de_consorcio"}
    assert r1["vinculos"][1]["qualificacao"] == {"codigo": "0110", "papel_declarado": "construcao_em_nome_coletivo"}

    assert r2["cnpj_responsavel"] == CNPJ_ALFA_1
    assert r2["qualificacao"] == {"codigo": "0053", "papel_declarado": "pessoa_juridica_construtora"}
    assert stats["areas_ausente"] is False
    assert stats["totais_divergentes"] == []
    assert stats["ni_comprimentos"]["cno"] == {0: 1, 11: 1, 14: 2}
    assert stats["ni_comprimentos"]["vinculos"] == {11: 1, 14: 2}


def test_rejeita_cnpj_com_dv_invalido_inclusive_cpf_com_zeros_a_esquerda():
    cpf_com_zeros = "00012345678901"  # 14 dígitos, DV inválido
    lines = [
        CNO_HEADER,
        f"900000000001,{CNPJ_NUM_1},0070,ALFA LTDA,OBRA 1,ATIVA,2026-01-10,,,,,,,,,CENTRO,,100",
        f"900000000002,{CNPJ_NUM_2},0057,BETA LTDA,OBRA 2,ATIVA,2026-01-10,,,,,,,,,CENTRO,,100",
        f"900000000003,{CNPJ_ALFA_1},0109,GAMA LTDA,OBRA 3,ATIVA,2026-01-10,,,,,,,,,CENTRO,,100",
        f"900000000004,{CNPJ_NUM_1},0064,DELTA LTDA,OBRA 4,ATIVA,2026-01-10,,,,,,,,,CENTRO,,100",
        f"900000000005,{cpf_com_zeros},0070,INVALIDO,OBRA 5,ATIVA,2026-01-10,,,,,,,,,CENTRO,,100",
    ]
    stats = {}
    records = list(parse_cno_stream(lines, stats=stats))
    assert len(records) == 4
    assert all(r["cnpj_responsavel"] != cpf_com_zeros for r in records)
    assert records[0]["qualificacao"] == {"codigo": "0070", "papel_declarado": "proprietario_do_imovel"}
    assert records[1]["qualificacao"] == {"codigo": "0057", "papel_declarado": "dono_da_obra"}
    assert records[2]["qualificacao"] == {"codigo": "0109", "papel_declarado": "consorcio"}
    assert stats["descartadas_sem_cnpj"]["cno"] == 1


def test_coluna_nome_da_obra_ausente_gera_erro():
    bad_header = CNO_HEADER.replace(",Nome,", ",OutroCampo,")
    lines = [
        bad_header,
        f"900000000001,{CNPJ_NUM_1},0064,ALFA LTDA,OBRA 1,ATIVA,2026-01-10,,,,,,,,,CENTRO,,100",
    ]
    with pytest.raises(CNOHeaderError):
        list(parse_cno_stream(lines))


def test_layout_antigo_sem_areas_e_divergencia_em_totais():
    cno_lines = [
        CNO_HEADER,
        f"900000000010,{CNPJ_NUM_1},0057,GAMA LTDA,EDIFICIO AZUL,ATIVA,2026-01-10,2026-01-01,"
        "2026-01-05,SAO CARLOS,SP,13560000,RUA X,10,,,CENTRO,URBANA,500.00",
    ]
    totais_lines = [
        "Total de obras,Total de cnaes,Total de áreas,Total de vínculos",
        "99,0,0,0",
    ]
    stats = {}
    records = list(parse_cno_stream(cno_lines, areas_lines=None, totais_lines=totais_lines, stats=stats))
    assert len(records) == 1
    assert stats["areas_ausente"] is True
    assert stats["totais_divergentes"] == ["CNO.CSV"]


def test_erro_ni_formato_inesperado_em_massa_sem_vazar_valor():
    valor_invalido = "00012345678901"
    lines = [
        CNO_HEADER,
        f"900000000001,{valor_invalido},0064,ALFA LTDA,OBRA 1,ATIVA,2026-01-10,,,,,,,,,CENTRO,,100",
        f"900000000002,{valor_invalido},0064,ALFA LTDA,OBRA 2,ATIVA,2026-01-10,,,,,,,,,CENTRO,,100",
    ]
    with pytest.raises(CNONiFormatError) as exc_info:
        list(parse_cno_stream(lines))
    assert valor_invalido not in str(exc_info.value)


def test_codificacao_como_parametro_latin1():
    lines = [
        (CNO_HEADER + "\n").encode("latin-1"),
        (
            f"900000000020,{CNPJ_NUM_1},0109,CONSORCIO SÃO JOÃO,OBRA PRAÇA,"
            "ATIVA,2026-01-10,2026-01-01,2026-01-05,SÃO CARLOS,SP,13560000,RUA É,1,,,CENTRO,,200\n"
        ).encode("latin-1"),
    ]
    records = list(parse_cno_stream(lines, encoding="latin-1"))
    assert len(records) == 1
    assert records[0]["nome_empresarial"] == "CONSORCIO SÃO JOÃO"
    assert records[0]["qualificacao"]["papel_declarado"] == "consorcio"
