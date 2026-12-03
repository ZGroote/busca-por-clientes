"""Carga versionada da configuração do núcleo temporal."""

import hashlib
import json
import tomllib
from pathlib import Path

from psycopg.types.json import Jsonb


CONFIG = Path(__file__).resolve().parents[1] / "config"


def pertence_ao_recorte(municipio_codigo, cnpj, cnpjs_conhecidos):
    """Inclui estabelecimentos conhecidos que mudaram de município."""
    return str(municipio_codigo) == "7079" or cnpj in cnpjs_conhecidos


def load_config(conn, resolution_path=CONFIG / "resolution.toml",
                freshness_path=CONFIG / "freshness.toml"):
    """Insere regras inéditas na transação do chamador e devolve a versão."""
    with Path(resolution_path).open("rb") as file:
        regras = tomllib.load(file)
    with Path(freshness_path).open("rb") as file:
        freshness = tomllib.load(file)

    if "desempate" in regras:
        raise ValueError("A resolução usa apenas ordem de autoridade")
    autoridade = regras.get("autoridade")
    if (not isinstance(autoridade, dict) or "default" not in autoridade
            or any(not isinstance(fontes, list) or any(
                not isinstance(fonte, str) or not fonte.strip() for fonte in fontes
            ) for fontes in autoridade.values())):
        raise ValueError("Listas de autoridade das fontes inválidas")
    verificacao = regras.get("verificacao", {})
    if not isinstance(verificacao, dict) or not isinstance(verificacao.get("por_presenca", []), list) or any(
        not isinstance(fonte, str) or not fonte.strip() for fonte in verificacao.get("por_presenca", [])
    ):
        raise ValueError("Lista verificacao.por_presenca inválida")
    prazos = freshness.get("prazo_dias")
    if (not isinstance(prazos, dict) or "default" not in prazos
            or any(type(dias) is not int or not 0 < dias <= 2147483647 for dias in prazos.values())):
        raise ValueError("Prazos precisam ser números inteiros positivos em dias")

    canonical = json.dumps(
        {"regras": regras, "freshness": freshness}, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False,
    ).encode("utf-8")
    versao = hashlib.sha256(canonical).hexdigest()
    conn.execute(
        """INSERT INTO public.resolution_config (versao, regras, freshness)
           VALUES (%s, %s, %s) ON CONFLICT (versao) DO NOTHING""",
        (versao, Jsonb(regras), Jsonb(freshness)),
    )
    return versao
