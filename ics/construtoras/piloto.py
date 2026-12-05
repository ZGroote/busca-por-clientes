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
import math
import sqlite3
from time import time, sleep
from collections import Counter, defaultdict
from contextlib import closing, contextmanager
from datetime import datetime, UTC
from email.utils import parsedate_to_datetime
from pathlib import Path

from ics.construtoras.canais import extrair_canais
from ics.construtoras.inventario import inventariar
from ics.construtoras.supressao import Supressao
from ics.fetch import FetchDeferred
from ics.importers.cnpj import PERSONAL_IN_NAME, REMOVED, natural_person
from ics.site_verifier import (
    ROOT, SOURCE, SiteBlocked, SiteTemporarilyUnavailable, SiteVerificationError, SiteVerifier, _configured,
    _configured_storage, _request_pinned, expire_site_html, registrable_domain, store_site_html,
)


CIDADES = ("São Carlos", "Ribeirão Preto", "São Paulo")
CONFIG = ROOT / "config/sources.toml"
ESTADO = Path(r"C:\ics\state\fetch.sqlite3")
_SITES_VALIDOS = {"confirmado", "provavel"}
_TEMPORARIA = "pendencia_temporaria"
ESPERA_PADRAO_S = 60
MAX_ESPERA_EMPRESA_S = 300
MAX_TENTATIVAS_EMPRESA = 3


def _horario(valor, agora):
    try:
        if isinstance(valor, datetime):
            valor = valor.replace(tzinfo=valor.tzinfo or UTC).timestamp()
        if valor is not None and math.isfinite(valor):
            return float(valor)
    except (ValueError, TypeError, OverflowError, OSError):
        pass
    return agora + ESPERA_PADRAO_S


def _retry_after(headers, agora):
    valor = next((v.strip() for k, v in headers.items() if k.lower() == "retry-after"), "")
    if valor.isascii() and valor.isdecimal():
        return _horario(agora + float(valor), agora)
    try:
        return _horario(parsedate_to_datetime(valor), agora)
    except (ValueError, TypeError, OverflowError):
        return _horario(None, agora)


def _pendencia_temporaria(resultado, horario, fonte=None):
    resultado["site"]["motivo"] = _TEMPORARIA
    resultado["site"]["cobertura"] = "limitada"
    pendencia = {"motivo": _TEMPORARIA, "retomar_em": horario}
    if fonte:
        pendencia["fonte"] = fonte
    resultado["pendencias"].append(pendencia)
    return resultado


def _motivo_site(erro):
    if isinstance(erro, SiteBlocked) and str(erro).startswith("Limite de "):
        return "orcamento"
    return getattr(erro, "reason_code", None) or type(erro).__name__


def _estado_site(estado, query, parametros):
    try:
        uri = Path(estado).resolve().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as db:
            return db.execute(query, parametros).fetchone()
    except sqlite3.Error:
        return None


def _adiamento_dominio(estado, dominio, agora):
    linha = _estado_site(estado, "SELECT retry_after FROM site_domain_state WHERE domain=?", (dominio,))
    return linha[0] if linha and linha[0] > agora else None


def _converter_adiamento_sem_horario(estado, dominio, horario):
    # Uma versão anterior registrava 429 sem Retry-After com a sentinela -1.
    linha = _estado_site(estado, "SELECT retry_after FROM site_domain_state WHERE domain=?", (dominio,))
    if linha != (-1,):
        return
    with closing(sqlite3.connect(estado)) as db, db:
        db.execute("UPDATE site_domain_state SET retry_after=? WHERE domain=? AND retry_after=-1",
                   (horario, dominio))


def _orcamento_inventario(estado, dominio, config, agora):
    limites = _configured(config, "site_inventario")
    corte = agora - limites["janela_orcamento_dias"] * 86400
    linha = _estado_site(estado, "SELECT count(*) FROM site_inventory_page_history WHERE domain=? AND visited_at>?",
                         (dominio, corte))
    return linha and linha[0] >= limites["max_pages"]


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


def _coletar(cnpj, cadastro, grupo, *, config, estado, supressao, transporte, storage, fontes, agora,
             checkpoint, gravar_etapa):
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
    adiado_ate = None

    def protegido(url, ip, timeout, agente):
        nonlocal adiado_ate
        dominio = _dominio(url)
        if supressao.suprimido(**chaves, dominio=dominio) == "tudo":
            raise SiteBlocked("Domínio suprimido", reason_code="suprimido_tudo")
        if dominio != dominio_ativo:
            raise SiteBlocked("Redirecionamento para outro domínio registrável",
                              reason_code="redirecionamento_outro_dominio")
        try:
            resposta = transporte(url, ip, timeout, agente)
        except FetchDeferred as erro:
            adiado_ate = _horario(erro.ready_at, agora())
        except SiteTemporarilyUnavailable as erro:
            adiado_ate = _horario(erro.retry_at, agora())
        else:
            if resposta.status != 429 and (
                resposta.status in {401, 403} or resposta.status < 300
                or not any(k.lower() == "retry-after" for k in resposta.headers)
            ):
                return resposta
            adiado_ate = _retry_after(resposta.headers, agora())
        # Usa o mesmo adiamento persistente que bloqueia outras empresas do domínio.
        verifier._defer_domain(dominio, adiado_ate)
        raise SiteTemporarilyUnavailable("Resposta temporariamente adiada", retry_at=adiado_ate)

    verifier = SiteVerifier(config_path=config, state_path=estado, transport=protegido)
    escolhido = None
    site["motivo"] = "sem_candidato"

    def preparar_storage():
        if verifier.storage is None:
            try:
                verifier.storage = _Armazenamento(storage() if callable(storage) else storage)
                expire_site_html(estado, verifier.storage)
            except Exception as erro:
                raise FalhaArmazenamento("Falha ao preparar retenção") from erro

    titularidade_salva = checkpoint.get("titularidade")
    if titularidade_salva and titularidade_salva["candidato_original"] in grupo["urls"]:
        candidato = titularidade_salva["site"]
        if supressao.suprimido(**chaves, dominio=_dominio(candidato["url"])) != "tudo":
            escolhido = candidato, titularidade_salva

    for url in sorted(grupo["urls"]) if escolhido is None else ():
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
        preparar_storage()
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
        except (FetchDeferred, SiteTemporarilyUnavailable) as erro:
            prazo = erro.ready_at if isinstance(erro, FetchDeferred) else erro.retry_at
            horario = _horario(prazo, agora())
            if prazo is None:
                _converter_adiamento_sem_horario(estado, dominio, horario)
            return _pendencia_temporaria(resultado, horario, SOURCE)
        except (SiteVerificationError, ValueError) as erro:
            motivo = _motivo_site(erro)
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
            meta = json.loads(verificado["evidence"])
            escolhido = candidato, {
                "site": candidato, "candidato_original": url,
                "evidencia": verificado["evidence_sha256"],
                "paginas": list(zip(meta["paginas_prioritarias_lidas"]["urls_lidas"],
                                    meta["html_sha256"], strict=True)),
            }
            if titularidade["estado"] == "confirmado":
                break
        elif escolhido is None:
            site.update(candidato)

    if escolhido is None:
        if site["motivo"] and not any(p["motivo"] == site["motivo"] for p in pendencias):
            pendencias.append({"motivo": site["motivo"]})
        return resultado
    candidato, titularidade_salva = escolhido
    site.update(candidato)
    site["evidencia_titularidade"] = titularidade_salva["evidencia"]
    if checkpoint.get("titularidade") != titularidade_salva:
        checkpoint = {"titularidade": titularidade_salva}
        gravar_etapa(checkpoint)
    dominio = _dominio(site["url"])
    dominio_ativo = dominio
    inventario_paginas = []
    data = datetime.now(UTC)
    anterior = checkpoint.get("inventario", {})
    projetos = {item["url"]: item for item in anterior.get("empreendimentos", [])}
    html_anterior = anterior.get("html", {})
    arquivos = {(p["url"], p["sha256"]): p for p in html_anterior.get("paginas", [])}
    if html_anterior:
        site["html_inventario"] = html_anterior
    if fontes["site_inventario"]:
        preparar_storage()
        try:
            expire_site_html(estado, verifier.storage)
        except Exception as erro:
            raise FalhaArmazenamento("Falha na expiração de evidência") from erro
        try:
            inventario = inventariar(
                site["url"], config_path=config, state_path=estado, transport=protegido,
                ao_ler=lambda url, corpo: inventario_paginas.append((url, corpo)),
            )
        except (FetchDeferred, SiteTemporarilyUnavailable) as erro:
            adiado_ate = _horario(erro.ready_at if isinstance(erro, FetchDeferred) else erro.retry_at, agora())
            inventario = {"cobertura": "limitada", "empreendimentos": [], "pendencias": []}
        if inventario_paginas:
            try:
                grupo_html, refs = store_site_html(
                    estado, verifier.storage, [corpo for _, corpo in inventario_paginas], collected_at=data
                )
                for (url, corpo), ref in zip(inventario_paginas, refs, strict=True):
                    digest = sha256(corpo).hexdigest()
                    arquivos[url, digest] = {"url": url, "sha256": digest, "ref": ref, "grupo": grupo_html}
                site["html_inventario"] = {"grupo": grupo_html, "paginas": list(arquivos.values())}
            except Exception as erro:
                raise FalhaArmazenamento("Falha ao guardar HTML do inventário") from erro
        site["cobertura"] = inventario["cobertura"]
        projetos.update((item["url"], item) for item in inventario["empreendimentos"])
        resultado["empreendimentos"] = list(projetos.values())
        if projetos or arquivos:
            gravar_etapa({**checkpoint, "inventario": {
                "empreendimentos": resultado["empreendimentos"], "html": site.get("html_inventario", {}),
            }})
        pendencias.extend(inventario["pendencias"])
        temporarias = {"SiteTemporarilyUnavailable", "FetchDeferred", _TEMPORARIA}
        avisos = [p for p in inventario["pendencias"] if p["motivo"] in temporarias]
        if adiado_ate is not None or avisos:
            instante = agora()
            horarios = [p.get("retomar_em", p.get("retry_at")) for p in avisos]
            horarios.extend([adiado_ate, _adiamento_dominio(estado, dominio, instante)])
            horario = max((_horario(h, instante) for h in horarios if h is not None),
                          default=instante + ESPERA_PADRAO_S)
            if all(h is None for h in horarios):
                _converter_adiamento_sem_horario(estado, dominio, horario)
            return _pendencia_temporaria(resultado, horario, "site_inventario")
        if any(p["motivo"] == "SiteBlocked" for p in inventario["pendencias"]):
            if _orcamento_inventario(estado, dominio, config, agora()):
                pendencias.append({"fonte": "site_inventario", "motivo": "orcamento"})
    if (natureza_conhecida and not empresa["mei_ou_empresario_individual"]
            and supressao.suprimido(**chaves, dominio=dominio) is None):
        preparar_storage()
        referencias = dict(titularidade_salva["paginas"])
        referencias.update((p["url"], p["ref"]) for p in arquivos.values())
        paginas = [(url, gzip.decompress(verifier.storage.get(ref, local_only=False)))
                   for url, ref in referencias.items()]
        resultado["canais"] = extrair_canais(paginas, dominio=dominio, data=data.isoformat())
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
            temporarias = sum(any(p["motivo"] == _TEMPORARIA for p in r["pendencias"]) for r in grupo)
            etapas = Counter(
                (dimensao, item["estado"])
                for r in grupo for projeto in r["empreendimentos"]
                for dimensao, item in projeto["etapas"].items()
            )
            arquivo.write(f"\n## {cidade}\n\n- {len(grupo) + erros} na amostra. Cobertura ampliada em {ampliada}, "
                          f"limitada em {len(grupo) - ampliada} (temporárias: {temporarias}), "
                          f"falhas sem publicação em {erros}.\n")
            for dimensao in ("regulatoria", "construtiva", "comercial"):
                contagens = [(etapa, n) for (d, etapa), n in sorted(etapas.items()) if d == dimensao]
                if not contagens:
                    arquivo.write(f"- {dimensao}, 0 empreendimentos ({fontes}).\n")
                for etapa, n in contagens:
                    arquivo.write(f"- {dimensao}, {etapa}: {n} ({fontes}).\n")


def _conta_cota(config):
    titular, inventario = (_configured(config, fonte) for fonte in (SOURCE, "site_inventario"))
    paginas = 20 * (titular["max_pages"] + inventario["max_pages"])
    acessos_pagina = 20 * sum(
        regra["max_pages"] * (1 + regra["max_redirects"]) for regra in (titular, inventario)
    )
    intervalo = max(titular["min_interval_s"], inventario["min_interval_s"])
    total = acessos_pagina * 7  # Cada página e salto pode exigir robots com mais cinco saltos.
    print(
        f"Cota de referência para 20 sites: {paginas} páginas "
        f"({titular['max_pages']} + {inventario['max_pages']} por domínio em "
        f"{titular['janela_orcamento_dias']}/{inventario['janela_orcamento_dias']} dias), "
        f"intervalo por domínio de {intervalo:g} s. Somente páginas: cerca de "
        f"{paginas * intervalo / 60:.0f} min de intervalos. Com um robots por página sem saltos: "
        f"{2 * paginas} requisições (~{2 * paginas * intervalo / 60:.0f} min). "
        f"Com todos os saltos: até {total} requisições (~{total * intervalo / 60:.0f} min), "
        "mais respostas, Retry-After e checagens de robots em tentativas sem página. "
        "Robots e saltos contam no intervalo e ficam fora da cota de páginas. "
        "As fontes site_* não configuram teto por hora ou dia nem agregam sites distintos por host.",
        flush=True,
    )


def executar(universo, candidatos, pasta, *, config=CONFIG, estado=ESTADO, supressao=None,
             transporte=_request_pinned, storage=_configured_storage, agora=time, esperar=sleep,
             refazer_falhas=False):
    _conta_cota(config)
    pasta = Path(pasta)
    empresas, grupos = _entradas(universo, candidatos)
    supressao = supressao if supressao is not None else Supressao()
    fontes = {fonte: _configured(config, fonte)["enabled"] for fonte in (SOURCE, "site_inventario")}
    saida = pasta / "resultados.jsonl"
    registro_falhas = pasta / "falhas.jsonl"
    registro_etapas = pasta / "etapas.jsonl"
    etapas = {}
    if registro_etapas.exists():
        for etapa in _jsonl(registro_etapas):
            cnpj = etapa["cnpj"]
            if cnpj not in grupos or etapa["cidade_piloto"] != grupos[cnpj]["cidade"]:
                continue
            titularidade = etapa["dados"]["titularidade"]
            if (titularidade["candidato_original"] in grupos[cnpj]["urls"]
                    and supressao.suprimido(cnpj=cnpj, dominio=_dominio(titularidade["site"]["url"])) != "tudo"):
                etapas[cnpj] = etapa
        _gravar_jsonl(registro_etapas, etapas.values())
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
        if anterior is None and cnpj in falhas and not refazer_falhas:
            continue
        pendencias = anterior["pendencias"] if anterior else []
        if anterior and not any(
            p["motivo"] in {_TEMPORARIA, "SiteTemporarilyUnavailable", "FetchDeferred"}
            or (p["motivo"] == "fonte_desabilitada" and fontes.get(p.get("fonte")))
            for p in pendencias
        ):
            falhas.pop(cnpj, None)
            continue
        # Migra o checkpoint antigo do verificador, que gravava o nome da exceção.
        if anterior and not any(p["motivo"] == _TEMPORARIA for p in pendencias) and any(
            p["motivo"] in {"SiteTemporarilyUnavailable", "FetchDeferred"} for p in pendencias
        ):
            _pendencia_temporaria(anterior, agora() + ESPERA_PADRAO_S)
            _gravar_jsonl(saida, resultados.values())
        limite_espera = agora() + MAX_ESPERA_EMPRESA_S

        def gravar_etapa(dados):
            etapas[cnpj] = {"cnpj": cnpj, "cidade_piloto": grupos[cnpj]["cidade"], "dados": dados}
            _gravar_jsonl(registro_etapas, etapas.values())

        for _ in range(MAX_TENTATIVAS_EMPRESA):
            prazos = [p["retomar_em"] for p in pendencias if p["motivo"] == _TEMPORARIA]
            if prazos:
                prazo = max(prazos)
                if prazo > limite_espera:
                    break
                while (restante := prazo - agora()) > 0:
                    esperar(restante)
            try:
                resultado = _coletar(cnpj, empresa, grupos[cnpj], config=config, estado=estado,
                                     supressao=supressao, transporte=transporte, storage=storage,
                                     fontes=fontes, agora=agora, checkpoint=etapas.get(cnpj, {}).get("dados", {}),
                                     gravar_etapa=gravar_etapa)
            except Exception as erro:
                resultados.pop(cnpj, None)
                falhas[cnpj] = {"cnpj": cnpj, "cidade_piloto": grupos[cnpj]["cidade"],
                                 "motivo": type(erro).__name__}
                pendencias = []
            else:
                resultados[cnpj] = resultado
                falhas.pop(cnpj, None)
                pendencias = resultado["pendencias"]
            _gravar_jsonl(saida, resultados.values())
            _gravar_jsonl(registro_falhas, falhas.values())
            if not any(p["motivo"] == _TEMPORARIA for p in pendencias):
                break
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
    executar_cmd.add_argument("--refazer-falhas", action="store_true",
                              help="Tenta novamente as empresas com falha registrada, dentro da cota")
    args = parser.parse_args(argv)
    if args.comando == "amostra":
        linhas = amostrar(args.universo, args.candidatos, por_estrato=args.por_estrato, semente=args.semente)
        _gravar_csv(args.saida, ("cnpj", "url", "cidade_piloto"), linhas)
    else:
        executar(args.universo, args.candidatos, args.saida, refazer_falhas=args.refazer_falhas)


if __name__ == "__main__":
    main()
