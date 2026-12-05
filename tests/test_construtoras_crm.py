"""Testes do conversor construtoras-v1 -> conecta-crm (K-10).

Usa apenas fixtures inventadas e valida contra o schema do conecta-crm quando
presente no ambiente (skip declarado caso contrário).
"""

from __future__ import annotations

import copy
import json
import re
import unittest
from pathlib import Path

from ics.construtoras.exportar_crm import (
    DEFAULT_CONFIG_PATH,
    ErroTravaExportacao,
    carregar_config,
    converter_para_crm,
    mapear_stage,
)

SCHEMA_PATH = Path(r"C:\Users\respawn\Desktop\imobiliaria\conecta-crm\contracts\research_result.schema.json")


def _config_liberada() -> dict:
    cfg = carregar_config(DEFAULT_CONFIG_PATH)
    cfg["privacidade"] = {
        "email_titular": "privacidade@exemplo.test",
        "url_aviso_privacidade": "https://exemplo.test/privacidade",
        "email_presente_no_aviso_em": "2026-12-04",
    }
    return cfg


def _sem_supressao(**_chaves):
    return None


def _registro_us_valido(**overrides) -> dict:
    base = {
        "formato": "construtoras-v1",
        "mercado": "US",
        "cidade_piloto": "",
        "fontes_etapa": ["site"],
        "prioridade": 0.99,  # não deve virar confidence
        "empresa": {
            "cnpj": "",
            "razao_social": "Apex Fictional Builders LLC",
            "nome_fantasia": "Apex Fictional",
            "natureza_juridica": "2062",
            "porte": "03",
            "uf_sede": "TX",
            "municipio_sede": "Austin",
            "mei_ou_empresario_individual": False,
            "company_type": "developer",
        },
        "site": {
            "url": "https://apex-fictional.test",
            "titularidade": "confirmado",
            "motivo": None,
            "cobertura": "limitada",
        },
        "canais": [
            {
                "tipo": "email",
                "valor": "comercial@apex-fictional.test",
                "url": "https://apex-fictional.test/contato",
                "data": "2026-12-04",
            }
        ],
        "empreendimentos": [
            {
                "nome": "Horizon Fictional Lofts",
                "url": "https://apex-fictional.test/horizon",
                "endereco": "100 Main St",
                "cidade": "Austin",
                "uf": "TX",
                "building_type": "multifamily",
                "etapas": {
                    "regulatoria": {"estado": "aprovado", "evidencias": []},
                    "construtiva": {
                        "estado": "em_execucao",
                        "evidencias": [
                            {
                                "url": "https://apex-fictional.test/horizon",
                                "trecho": "Obras em andamento no lote 100",
                                "data": "2026-12-04",
                            }
                        ],
                    },
                    "comercial": {"estado": "lancamento", "evidencias": []},
                },
                "evidencias": {
                    "nome": {
                        "url": "https://apex-fictional.test/horizon",
                        "trecho": "Horizon Fictional Lofts",
                        "data": "2026-12-04",
                    }
                },
            }
        ],
        "pendencias": [],
    }
    base.update(overrides)
    return base


def _validar_contra_schema(instance, schema, defs, path="$"):
    if "$ref" in schema:
        ref_name = schema["$ref"].split("/")[-1]
        _validar_contra_schema(instance, defs[ref_name], defs, path)
        return

    if "anyOf" in schema:
        erros = []
        for sub in schema["anyOf"]:
            try:
                _validar_contra_schema(instance, sub, defs, path)
                return
            except AssertionError as exc:
                erros.append(str(exc))
        raise AssertionError(f"{path}: nenhum ramo de anyOf satisfeito: {erros}")

    if "const" in schema and instance != schema["const"]:
        raise AssertionError(f"{path}: esperado const={schema['const']!r}, obtido {instance!r}")

    if "enum" in schema and instance not in schema["enum"]:
        raise AssertionError(f"{path}: valor {instance!r} fora de enum {schema['enum']!r}")

    stype = schema.get("type")
    if stype == "null":
        assert instance is None, f"{path}: esperado null, obtido {instance!r}"
        return
    if stype == "object":
        assert isinstance(instance, dict), f"{path}: esperado object"
        for req in schema.get("required", []):
            assert req in instance, f"{path}: campo obrigatório ausente: {req}"
        props = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            extras = set(instance.keys()) - set(props.keys())
            assert not extras, f"{path}: additionalProperties não permitidas: {extras}"
        for k, v in instance.items():
            if k in props:
                _validar_contra_schema(v, props[k], defs, f"{path}.{k}")
    elif stype == "array":
        assert isinstance(instance, list), f"{path}: esperado array"
        if "minItems" in schema:
            assert len(instance) >= schema["minItems"], f"{path}: len < minItems"
        if "maxItems" in schema:
            assert len(instance) <= schema["maxItems"], f"{path}: len > maxItems"
        item_schema = schema.get("items")
        if item_schema:
            for i, item in enumerate(instance):
                _validar_contra_schema(item, item_schema, defs, f"{path}[{i}]")
    elif stype == "string":
        assert isinstance(instance, str), f"{path}: esperado string"
        if "minLength" in schema:
            assert len(instance) >= schema["minLength"], f"{path}: len < minLength"
        if "maxLength" in schema:
            assert len(instance) <= schema["maxLength"], f"{path}: len > maxLength"
        if "pattern" in schema:
            assert re.fullmatch(schema["pattern"], instance), f"{path}: {instance!r} não casa pattern"
    elif stype == "integer":
        assert isinstance(instance, int) and not isinstance(instance, bool), f"{path}: esperado integer"
        if "minimum" in schema:
            assert instance >= schema["minimum"], f"{path}: < minimum"
        if "maximum" in schema:
            assert instance <= schema["maximum"], f"{path}: > maximum"
    elif stype == "number":
        assert isinstance(instance, (int, float)) and not isinstance(instance, bool), f"{path}: esperado number"
        if "minimum" in schema:
            assert instance >= schema["minimum"], f"{path}: < minimum"
        if "maximum" in schema:
            assert instance <= schema["maximum"], f"{path}: > maximum"


class TestExportarCrm(unittest.TestCase):
    def test_config_padrao_tem_trava_privacidade_vazia(self):
        cfg = carregar_config(DEFAULT_CONFIG_PATH)
        priv = cfg["privacidade"]
        self.assertEqual(priv["email_titular"], "")
        self.assertEqual(priv["url_aviso_privacidade"], "")
        self.assertEqual(priv["email_presente_no_aviso_em"], "")

    def test_trava_privacidade_recusa_site_mesmo_sem_outros_canais(self):
        reg = _registro_us_valido(canais=[])
        res = converter_para_crm([reg], suprimido=_sem_supressao)
        self.assertIsNone(res["payload"])
        self.assertEqual(res["relatorio_lacunas"]["contagens"]["recusadas"], 1)
        self.assertEqual(res["relatorio_lacunas"]["recusadas"][0]["motivo"], "trava_privacidade_incompleta")

    def test_trava_privacidade_exige_https_e_data(self):
        cfg = _config_liberada()
        cfg["privacidade"]["url_aviso_privacidade"] = "http://exemplo.test/privacidade"
        res = converter_para_crm([_registro_us_valido()], suprimido=_sem_supressao, config=cfg)
        self.assertIsNone(res["payload"])
        self.assertIn("url_aviso_privacidade_ausente_ou_nao_https", res["relatorio_lacunas"]["recusadas"][0]["detalhes"])

        cfg2 = _config_liberada()
        cfg2["privacidade"]["email_presente_no_aviso_em"] = ""
        res2 = converter_para_crm([_registro_us_valido()], suprimido=_sem_supressao, config=cfg2)
        self.assertIsNone(res2["payload"])
        self.assertIn("data_conferencia_aviso_ausente_ou_invalida", res2["relatorio_lacunas"]["recusadas"][0]["detalhes"])

    def test_falha_fechada_sem_suprimido(self):
        with self.assertRaises(ErroTravaExportacao):
            converter_para_crm([_registro_us_valido()], suprimido=None, config=_config_liberada())

    def test_recusa_mei_empresario_individual_e_natureza_desconhecida(self):
        r_mei = _registro_us_valido()
        r_mei["empresa"]["mei_ou_empresario_individual"] = True
        r_ei = _registro_us_valido()
        r_ei["empresa"]["natureza_juridica"] = "2135"
        r_desc = _registro_us_valido()
        r_desc["empresa"]["natureza_juridica"] = None

        res = converter_para_crm([r_mei, r_ei, r_desc], suprimido=_sem_supressao, config=_config_liberada())
        self.assertIsNone(res["payload"])
        motivos = [r["motivo"] for r in res["relatorio_lacunas"]["recusadas"]]
        self.assertEqual(motivos, ["mei_ou_empresario_individual", "mei_ou_empresario_individual", "natureza_juridica_desconhecida"])

    def test_supressao_filtra_empresa(self):
        def _sup(**chaves):
            return "tudo" if chaves.get("dominio") == "apex-fictional.test" else None

        res = converter_para_crm([_registro_us_valido()], suprimido=_sup, config=_config_liberada())
        self.assertIsNone(res["payload"])
        self.assertEqual(res["relatorio_lacunas"]["recusadas"][0]["motivo"], "suprimido:tudo")

    def test_empresa_brasileira_e_seis_ufs_ambiguas_nunca_exportam_como_us(self):
        registros = []
        for i, uf in enumerate(("AL", "MA", "MS", "MT", "PA", "SC", "SP")):
            reg = _registro_us_valido()
            reg.pop("mercado", None)
            reg["empresa"]["cnpj"] = f"11222333000{i:03d}"
            reg["empresa"]["uf_sede"] = uf
            reg["empreendimentos"][0]["uf"] = uf
            reg["empreendimentos"][0]["cidade"] = "Cidade Ficticia"
            registros.append(reg)

        # Mesmo com mercado="US", presença de cidade_piloto ou CNPJ impede exportação como US.
        reg_com_piloto = _registro_us_valido(cidade_piloto="São Carlos")
        registros.append(reg_com_piloto)

        # Sem declarar mercado="US" explicitamente, também não exporta.
        reg_sem_mercado = _registro_us_valido()
        reg_sem_mercado.pop("mercado", None)
        registros.append(reg_sem_mercado)

        res = converter_para_crm(registros, suprimido=_sem_supressao, config=_config_liberada())
        self.assertIsNone(res["payload"])
        self.assertEqual(res["relatorio_lacunas"]["contagens"]["lacunas"], len(registros))
        for item in res["relatorio_lacunas"]["lacunas"]:
            self.assertEqual(item["motivo"], "mercado_brasileiro_ou_nao_us")

    def test_mapeamento_tres_dimensoes_precedencia_e_fallback(self):
        cfg = _config_liberada()
        # Construtiva vence regulatória e comercial
        self.assertEqual(
            mapear_stage({"construtiva": {"estado": "em_execucao"}, "regulatoria": {"estado": "aprovado"}, "comercial": {"estado": "pre_lancamento"}}, cfg),
            "under_construction",
        )
        # Regulatória vence comercial quando construtiva não mapeia
        self.assertEqual(
            mapear_stage({"construtiva": {"estado": "nao_iniciada"}, "regulatoria": {"estado": "em_aprovacao"}, "comercial": {"estado": "lancamento"}}, cfg),
            "under_review",
        )
        # Concluída SEM prova comercial -> unknown (não afirma venda sem prova)
        self.assertEqual(mapear_stage({"construtiva": {"estado": "concluida"}}, cfg), "unknown")
        # Concluída + esgotado -> unknown
        self.assertEqual(
            mapear_stage({"construtiva": {"estado": "concluida"}, "comercial": {"estado": "esgotado"}}, cfg),
            "unknown",
        )
        # Concluída + em_comercializacao ou lancamento -> completed_active_sales
        self.assertEqual(
            mapear_stage({"construtiva": {"estado": "concluida"}, "comercial": {"estado": "em_comercializacao"}}, cfg),
            "completed_active_sales",
        )
        self.assertEqual(
            mapear_stage({"construtiva": {"estado": "concluida"}, "comercial": {"estado": "lancamento"}}, cfg),
            "completed_active_sales",
        )
        # Sem correspondência -> unknown
        self.assertEqual(mapear_stage({"construtiva": {"estado": "paralisada"}}, cfg), "unknown")

    def test_contato_americano_bloqueado_e_confianca_do_config(self):
        res = converter_para_crm([_registro_us_valido()], suprimido=_sem_supressao, config=_config_liberada())
        payload = res["payload"]
        self.assertIsNotNone(payload)
        company = payload["companies"][0]
        self.assertEqual(company["contacts"], [])
        self.assertEqual(res["relatorio_lacunas"]["contagens"]["contatos_omitidos"], 1)
        self.assertEqual(res["relatorio_lacunas"]["contatos_omitidos"][0]["motivo"], "contato_eua_bloqueado")
        # confidence deve vir de confianca.por_titularidade["confirmado"] = 0.8, nunca prioridade=0.99
        self.assertEqual(company["evidence"][0]["confidence"], 0.8)
        self.assertEqual(company["projects"][0]["confidence"], 0.8)

    def test_observed_at_projeto_vem_da_evidencia_e_omite_sem_data(self):
        reg = _registro_us_valido()
        reg["empreendimentos"][0]["evidencias"]["nome"]["data"] = "2026-11-15"
        p_sem_data = copy.deepcopy(reg["empreendimentos"][0])
        p_sem_data["nome"] = "Sem Data Project"
        p_sem_data["evidencias"]["nome"]["data"] = ""
        p_sem_data["etapas"]["construtiva"]["evidencias"][0]["data"] = None
        reg["empreendimentos"].append(p_sem_data)

        res = converter_para_crm(
            [reg],
            suprimido=_sem_supressao,
            config=_config_liberada(),
            generated_at="2026-12-04T12:00:00Z",
        )
        projects = res["payload"]["companies"][0]["projects"]
        self.assertEqual(len(projects), 1)
        self.assertEqual(projects[0]["observed_at"], "2026-11-15T00:00:00Z")
        self.assertEqual(res["relatorio_lacunas"]["contagens"]["projetos_omitidos"], 1)
        self.assertIn("observed_at", res["relatorio_lacunas"]["projetos_omitidos"][0]["motivo"])

    def test_campos_obrigatorios_ausentes_omitem_item_sem_suposicao(self):
        reg = _registro_us_valido()
        p_sem_cidade = copy.deepcopy(reg["empreendimentos"][0])
        p_sem_cidade["cidade"] = None
        reg["empreendimentos"].append(p_sem_cidade)

        reg_sem_evidencia = _registro_us_valido()
        reg_sem_evidencia["empreendimentos"][0]["evidencias"] = {}
        reg_sem_evidencia["empreendimentos"][0]["etapas"]["construtiva"]["evidencias"] = []

        res = converter_para_crm([reg, reg_sem_evidencia], suprimido=_sem_supressao, config=_config_liberada())
        self.assertEqual(len(res["payload"]["companies"]), 1)
        self.assertEqual(len(res["payload"]["companies"][0]["projects"]), 1)
        self.assertEqual(res["relatorio_lacunas"]["contagens"]["projetos_omitidos"], 1)
        self.assertEqual(res["relatorio_lacunas"]["contagens"]["lacunas"], 1)

    def test_payload_valido_contra_schema_oficial(self):
        if not SCHEMA_PATH.exists():
            self.skipTest(f"Schema não encontrado em {SCHEMA_PATH}")
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        res = converter_para_crm([_registro_us_valido()], suprimido=_sem_supressao, config=_config_liberada())
        self.assertIsNotNone(res["payload"])
        _validar_contra_schema(res["payload"], schema, schema.get("$defs", {}))


if __name__ == "__main__":
    unittest.main()
