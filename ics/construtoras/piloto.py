"""Amostragem e execução retomável do piloto de construtoras."""

import argparse
import csv
import gzip
from hashlib import sha256
import json
import os
import random
import re
import tempfile
from collections import Counter, defaultdict
from contextlib import contextmanager
from datetime import datetime, UTC
from pathlib import Path

from ics.construtoras.canais import extrair_canais
from ics.construtoras.inventario import inventariar
from ics.construtoras.supressao import Supressao
from ics.importers.cnpj import PERSONAL_IN_NAME, REMOVED, natural_person
from ics.site_verifier import (
    ROOT, SOURCE, SiteBlocked, SiteVerificationError, SiteVerifier, _configured,
    _configured_storage, _request_pinned, expire_site_html, registrable_domain, store_site_html,
)


CIDADES = ("São Carlos", "Ribeirão Preto", "São Paulo")
CONFIG = ROOT / "config/sources.toml"
ESTADO = Path(r"C:\ics\state\fetch.sqlite3")
_SITES_VALIDOS = {"confirmado", "provavel"}


class FalhaArmazenamento(RuntimeError):
    pass


class _Armazenamento:
    def __init__(self, storage):
        if not storage.config.cold_remote.startswith("crypt:"):
            raise FalhaArmazenamento("HTML exige armazenamento cifrado")
        self.storage = storage
        self.config = storage.config
        self.pacotes = 0

    def __getattr__(self, nome):
        def executar(*args, **kwargs):
            try:
                resultado = getattr(self.storage, nome)(*args, **kwargs)
                if nome == "pack":
                    self.pacotes = len(resultado)
                if nome == "upload_pending" and (
                    resultado["failed"] or len(resultado["verified"]) != self.pacotes
                ):
                    raise FalhaArmazenamento("Falha na confirmação do HTML cifrado")
                return resultado
            except Exception as erro:
                raise FalhaArmazenamento("Falha no armazenamento de evidência") from erro
        return executar


def _cnpj(valor):
    return re.sub(r"[^A-Z0-9]", "", valor.upper())


def _jsonl(caminho):
    with Path(caminho).open(encoding="utf-8") as arquivo:
        for linha in arquivo:
            if linha.strip():
                yield json.loads(linha)


def _entradas(universo, candidatos):
    grupos = {}
    with Path(candidatos).open(encoding="utf-8-sig", newline="") as arquivo:
        for linha in csv.DictReader(arquivo):
            cnpj, cidade, url = _cnpj(linha["cnpj"]), linha["cidade_piloto"].strip(), linha["url"].strip()
            if cidade not in CIDADES or not re.fullmatch(r"[A-Z0-9]{12}[0-9]{2}", cnpj):
                raise ValueError("CNPJ ou cidade inválidos no CSV")
            grupo = grupos.setdefault(cnpj, {"cidade": cidade, "urls": set()})
            if grupo["cidade"] != cidade:
                raise ValueError("CNPJ associado a duas cidades no CSV")
            if url:
                grupo["urls"].add(url)

    empresas = {}
    for cadastro in _jsonl(universo):
        cnpj = _cnpj(cadastro["cnpj"])
        if cnpj in grupos:
            empresas[cnpj] = cadastro
    if grupos.keys() - empresas.keys():
        raise ValueError("Há CNPJs candidatos ausentes no universo")
    return empresas, grupos


def amostrar(universo, candidatos, *, por_estrato, semente):
    if por_estrato < 1:
        raise ValueError("A amostra precisa de pelo menos uma vaga por estrato")
    empresas, grupos = _entradas(universo, candidatos)
    estratos = defaultdict(list)
    for cnpj, empresa in sorted(empresas.items()):
        estratos[grupos[cnpj]["cidade"], str(empresa.get("porte") or "desconhecido")].append(cnpj)
    sorteio = random.Random(semente)
    return [
        {"cnpj": cnpj, "url": url, "cidade_piloto": cidade}
        for (cidade, _), membros in sorted(estratos.items())
        for cnpj in sorted(sorteio.sample(membros, min(por_estrato, len(membros))))
        for url in sorted(grupos[cnpj]["urls"] or {""})
    ]


def _dominio(url):
    return registrable_domain(SiteVerifier.validate_url(url).hostname)


def _empresa(cnpj, cadastro):
    natureza = str(cadastro.get("natureza_juridica") or "").replace("-", "")
    individual = bool(cadastro.get("mei") or cadastro.get("mei_ou_empresario_individual")
                      or (natureza and natural_person(natureza)))
    conhecida = re.fullmatch(r"[1-5][0-9]{3}", natureza) is not None
    return {
        "cnpj": cnpj,
        "razao_social": None if individual or not conhecida else PERSONAL_IN_NAME.sub(REMOVED, cadastro.get("razao_social") or "") or None,
        "nome_fantasia": None if individual or not conhecida else PERSONAL_IN_NAME.sub(REMOVED, cadastro.get("nome_fantasia") or "") or None,
        "natureza_juridica": natureza or None, "porte": cadastro.get("porte"),
        "uf_sede": cadastro.get("uf_sede"),
        "municipio_sede": cadastro.get("municipio_sede") or (
            cadastro.get("municipio") if cadastro.get("tipo") == "matriz" else None
        ),
        "mei_ou_empresario_individual": individual,
    }, conhecida


def _resultado(empresa, cidade):
    return {
        "formato": "construtoras-v1", "cidade_piloto": cidade, "fontes_etapa": ["site", "receita"],
        "empresa": empresa, "sede_indica_local_da_obra": False,
        "site": {"url": None, "titularidade": "nao_verificado", "motivo": None, "cobertura": "limitada"},
        "canais": [], "empreendimentos": [], "pendencias": [],
    }


def _revisar_supressao(resultado, supressao):
    cnpj = resultado["empresa"]["cnpj"]
    chaves = {"cnpj": cnpj, "raiz": cnpj[:8]}
    url = resultado["site"]["url"]
    dominio = _dominio(url) if url else None
    escopo = supressao.suprimido(**chaves, dominio=dominio)
    if escopo == "tudo":
        bloqueado = _resultado(resultado["empresa"], resultado["cidade_piloto"])
        bloqueado["site"]["motivo"] = "suprimido_tudo"
        bloqueado["pendencias"].append({"motivo": "suprimido_tudo"})
        return bloqueado
    resultado["canais"] = [] if escopo else [
        canal for canal in resultado["canais"] if not supressao.suprimido(
            **chaves, dominio=dominio, **({canal["tipo"]: canal["valor"]}
                                        if canal["tipo"] in {"email", "telefone"} else {})
        )
    ]
    return resultado


def _coletar(cnpj, cadastro, grupo, *, config, estado, supressao, transporte, storage, fontes):
    empresa, natureza_conhecida = _empresa(cnpj, cadastro)
    resultado = _resultado(empresa, grupo["cidade"])
    site = resultado["site"]
    pendencias = resultado["pendencias"]
    chaves = {"cnpj": cnpj, "raiz": cnpj[:8]}
    if supressao.suprimido(**chaves) == "tudo":
        return _revisar_supressao(resultado, supressao)
    for fonte, habilitada in fontes.items():
        if not habilitada:
            pendencias.append({"fonte": fonte, "motivo": "fonte_desabilitada"})
    if not fontes[SOURCE]:
        site["motivo"] = "fonte_desabilitada"
        return resultado

    dominio_ativo = None

    def protegido(url, ip, timeout, agente):
        dominio = _dominio(url)
        if supressao.suprimido(**chaves, dominio=dominio) == "tudo":
            raise SiteBlocked("Domínio suprimido", reason_code="suprimido_tudo")
        if dominio != dominio_ativo:
            raise SiteBlocked("Redirecionamento para outro domínio registrável",
                              reason_code="redirecionamento_outro_dominio")
        return transporte(url, ip, timeout, agente)

    verifier = SiteVerifier(config_path=config, state_path=estado, transport=protegido)
    escolhido = None
    site["motivo"] = "sem_candidato"
    for url in sorted(grupo["urls"]):
        try:
            dominio = _dominio(url)
        except ValueError:
            pendencias.append({"motivo": "url_invalida"})
            site["motivo"] = "url_invalida"
            continue
        if supressao.suprimido(**chaves, dominio=dominio) == "tudo":
            pendencias.append({"motivo": "suprimido_tudo"})
            site["motivo"] = "suprimido_tudo"
            continue
        if verifier.storage is None:
            try:
                verifier.storage = _Armazenamento(storage() if callable(storage) else storage)
                expire_site_html(estado, verifier.storage)
            except Exception as erro:
                raise FalhaArmazenamento("Falha ao preparar retenção") from erro
        declarado = cadastro.get("dominio_email")
        try:
            declarado = declarado not in {None, "", "compartilhado"} and registrable_domain(declarado) == dominio
        except ValueError:
            declarado = False
        dominio_ativo = dominio
        try:
            verificado = verifier.check_candidate(
                url, establishment_cnpj=cnpj, establishment_name=empresa["nome_fantasia"] or "",
                establishment_legal_name=empresa["razao_social"] or "",
                establishment_city=cadastro.get("municipio_nome") or "",
                establishment_uf=cadastro.get("uf") or "", declared_domain=declarado,
            )
        except (SiteVerificationError, ValueError) as erro:
            motivo = getattr(erro, "reason_code", None) or type(erro).__name__
            pendencias.append({"fonte": SOURCE, "motivo": motivo})
            site["motivo"] = motivo
            continue
        observacoes = verificado["observations"]
        titularidade = observacoes["site_titularidade"]
        funcionalidades = observacoes["site_funcionalidades"]
        final = funcionalidades["valor"]["url_resposta"]
        if _dominio(final) != dominio:
            site["motivo"] = "redirecionamento_outro_dominio"
            continue
        candidato = {
            "url": final,
            "titularidade": titularidade["estado"],
            "motivo": titularidade["valor"].get("motivo") or (
                None if titularidade["estado"] in _SITES_VALIDOS else "titularidade_nao_verificada"
            ),
        }
        if titularidade["estado"] in _SITES_VALIDOS:
            escolhido = candidato, verificado
            if titularidade["estado"] == "confirmado":
                break
        elif escolhido is None:
            site.update(candidato)

    if escolhido is None:
        if site["motivo"] and not any(p["motivo"] == site["motivo"] for p in pendencias):
            pendencias.append({"motivo": site["motivo"]})
        return resultado
    candidato, verificado = escolhido
    site.update(candidato)
    dominio = _dominio(site["url"])
    dominio_ativo = dominio
    inventario_paginas = []
    data = datetime.now(UTC)
    if fontes["site_inventario"]:
        try:
            expire_site_html(estado, verifier.storage)
        except Exception as erro:
            raise FalhaArmazenamento("Falha na expiração de evidência") from erro
        inventario = inventariar(
            site["url"], config_path=config, state_path=estado, transport=protegido,
            ao_ler=lambda url, corpo: inventario_paginas.append((url, corpo)),
        )
        if inventario_paginas:
            try:
                grupo_html, refs = store_site_html(
                    estado, verifier.storage, [corpo for _, corpo in inventario_paginas], collected_at=data
                )
                site["html_inventario"] = {"grupo": grupo_html, "paginas": [
                    {"sha256": sha256(corpo).hexdigest(), "ref": ref}
                    for (_, corpo), ref in zip(inventario_paginas, refs, strict=True)
                ]}
            except Exception as erro:
                raise FalhaArmazenamento("Falha ao guardar HTML do inventário") from erro
        site["cobertura"] = inventario["cobertura"]
        resultado["empreendimentos"] = inventario["empreendimentos"]
        pendencias.extend(inventario["pendencias"])
    if (natureza_conhecida and not empresa["mei_ou_empresario_individual"]
            and supressao.suprimido(**chaves, dominio=dominio) is None):
        meta = json.loads(verificado["evidence"])
        urls = meta["paginas_prioritarias_lidas"]["urls_lidas"]
        paginas = [(url, gzip.decompress(verifier.storage.get(ref, local_only=True)))
                   for url, ref in zip(urls, meta["html_sha256"], strict=True)]
        resultado["canais"] = extrair_canais([*paginas, *inventario_paginas], dominio=dominio, data=data.isoformat())
    return _revisar_supressao(resultado, supressao)


@contextmanager
def _arquivo_atomico(caminho):
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    temporario = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="",
                                            dir=caminho.parent, delete=False)
    try:
        with temporario as arquivo:
            yield arquivo
            arquivo.flush()
            os.fsync(arquivo.fileno())
        os.replace(temporario.name, caminho)
    finally:
        Path(temporario.name).unlink(missing_ok=True)


def _gravar_jsonl(caminho, linhas):
    with _arquivo_atomico(caminho) as arquivo:
        for linha in linhas:
            arquivo.write(json.dumps(linha, ensure_ascii=False) + "\n")


def _gravar_csv(caminho, campos, linhas):
    with _arquivo_atomico(caminho) as arquivo:
        csv_out = csv.DictWriter(arquivo, fieldnames=campos)
        csv_out.writeheader()
        csv_out.writerows(linhas)


def _relatorios(pasta, resultados, falhas):
    linhas = [{
        "cnpj": r["empresa"]["cnpj"], "cidade_piloto": r["cidade_piloto"],
        "url": r["site"]["url"], "titularidade": r["site"]["titularidade"],
        "cobertura": r["site"]["cobertura"], "motivo": r["site"]["motivo"],
        "empreendimentos": len(r["empreendimentos"]), "canais": len(r["canais"]),
    } for r in resultados]
    linhas.extend({"cnpj": f["cnpj"], "cidade_piloto": f["cidade_piloto"], "motivo": f["motivo"]} for f in falhas)
    _gravar_csv(pasta / "revisao.csv", ("cnpj", "cidade_piloto", "url", "titularidade", "cobertura",
                                      "motivo", "empreendimentos", "canais"), linhas)
    gabarito = pasta / "gabarito.csv"
    if not gabarito.exists():
        _gravar_csv(gabarito, ("cidade_piloto", "cnpj", "cobertura", "associacao_societaria",
                              "identificacao_empreendimentos", "acerto_etapa", "evidencia"),
                    ({"cnpj": r["cnpj"], "cidade_piloto": r["cidade_piloto"]} for r in linhas))

    with _arquivo_atomico(pasta / "cobertura.md") as arquivo:
        arquivo.write("# Cobertura do piloto\n\nA sede da empresa não indica o local da obra.\n")
        for cidade in CIDADES:
            fontes = "site + Receita"
            if cidade == "São Paulo":
                fontes += "; licenciamento aberto parcial (K-02), sem ingestão neste piloto"
            grupo = [r for r in resultados if r["cidade_piloto"] == cidade]
            erros = sum(f["cidade_piloto"] == cidade for f in falhas)
            ampliada = sum(r["site"]["cobertura"] == "ampliada" for r in grupo)
            etapas = Counter(
                (dimensao, item["estado"])
                for r in grupo for projeto in r["empreendimentos"]
                for dimensao, item in projeto["etapas"].items()
            )
            arquivo.write(f"\n## {cidade}\n\n- {len(grupo) + erros} na amostra. Cobertura ampliada em {ampliada}, "
                          f"limitada em {len(grupo) - ampliada}, falhas sem publicação em {erros}.\n")
            for dimensao in ("regulatoria", "construtiva", "comercial"):
                contagens = [(etapa, n) for (d, etapa), n in sorted(etapas.items()) if d == dimensao]
                if not contagens:
                    arquivo.write(f"- {dimensao}, 0 empreendimentos ({fontes}).\n")
                for etapa, n in contagens:
                    arquivo.write(f"- {dimensao}, {etapa}: {n} ({fontes}).\n")


def executar(universo, candidatos, pasta, *, config=CONFIG, estado=ESTADO, supressao=None,
             transporte=_request_pinned, storage=_configured_storage):
    pasta = Path(pasta)
    empresas, grupos = _entradas(universo, candidatos)
    supressao = supressao if supressao is not None else Supressao()
    fontes = {fonte: _configured(config, fonte)["enabled"] for fonte in (SOURCE, "site_inventario")}
    saida = pasta / "resultados.jsonl"
    registro_falhas = pasta / "falhas.jsonl"
    resultados = {}
    if saida.exists():
        for item in _jsonl(saida):
            cnpj = item["empresa"]["cnpj"]
            if cnpj in grupos and item["cidade_piloto"] == grupos[cnpj]["cidade"]:
                item["empresa"], conhecida = _empresa(cnpj, empresas[cnpj])
                if not conhecida or item["empresa"]["mei_ou_empresario_individual"]:
                    item["canais"] = []
                resultados[cnpj] = _revisar_supressao(item, supressao)
    falhas = {item["cnpj"]: item for item in _jsonl(registro_falhas) if item["cnpj"] in grupos} if registro_falhas.exists() else {}
    _gravar_jsonl(saida, resultados.values())
    for cnpj, empresa in sorted(empresas.items()):
        anterior = resultados.get(cnpj)
        if anterior and not any(
            p["motivo"] == "fonte_desabilitada" and fontes.get(p.get("fonte"))
            for p in anterior["pendencias"]
        ):
            falhas.pop(cnpj, None)
            continue
        try:
            resultado = _coletar(cnpj, empresa, grupos[cnpj], config=config, estado=estado, supressao=supressao,
                                 transporte=transporte, storage=storage, fontes=fontes)
        except Exception as erro:
            resultados.pop(cnpj, None)
            falhas[cnpj] = {"cnpj": cnpj, "cidade_piloto": grupos[cnpj]["cidade"], "motivo": type(erro).__name__}
        else:
            resultados[cnpj] = resultado
            falhas.pop(cnpj, None)
        _gravar_jsonl(saida, resultados.values())
        _gravar_jsonl(registro_falhas, falhas.values())
    _gravar_jsonl(registro_falhas, falhas.values())
    _relatorios(pasta, resultados.values(), falhas.values())
    return len(resultados), len(falhas)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    comandos = parser.add_subparsers(dest="comando", required=True)
    amostra = comandos.add_parser("amostra")
    executar_cmd = comandos.add_parser("executar")
    for comando in (amostra, executar_cmd):
        comando.add_argument("--universo", required=True, type=Path)
        comando.add_argument("--candidatos", required=True, type=Path)
        comando.add_argument("--saida", required=True, type=Path)
    amostra.add_argument("--semente", required=True, type=int)
    amostra.add_argument("--por-estrato", required=True, type=int)
    args = parser.parse_args(argv)
    if args.comando == "amostra":
        linhas = amostrar(args.universo, args.candidatos, por_estrato=args.por_estrato, semente=args.semente)
        _gravar_csv(args.saida, ("cnpj", "url", "cidade_piloto"), linhas)
    else:
        executar(args.universo, args.candidatos, args.saida)


if __name__ == "__main__":
    main()
