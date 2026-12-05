"""Conversor construtoras-v1 -> JSON do conecta-crm (K-10).

Implementa falha fechada para trava de privacidade (LGPD.md 0.1), lista de
supressão injetada (K-07), exclusão de MEI/empresário individual/natureza
desconhecida e bloqueio de contatos americanos.
"""

from __future__ import annotations

import re
import tomllib
import uuid
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = ROOT / "config" / "crm.toml"

US_STATES = frozenset({
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA",
    "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD",
    "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ",
    "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC",
    "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY",
})

VALID_STAGES = frozenset({
    "under_review",
    "approved",
    "under_construction",
    "completed_active_sales",
    "unknown",
})

VALID_BUILDING_TYPES = frozenset({
    "apartments",
    "multifamily",
    "condominium",
    "single_family",
    "unknown",
})

VALID_COMPANY_TYPES = frozenset({
    "developer",
    "integrated_developer_builder",
    "general_contractor",
    "broker",
    "unknown",
})

VALID_SIZE_TIERS = frozenset({"small_medium", "large", "unknown"})

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_NATUREZAS_RECUSADAS = frozenset({"2135", "213-5", "mei", "empresario_individual", "desconhecida", "unknown"})


class ErroTravaExportacao(RuntimeError):
    """Erro de falha fechada quando pré-requisitos obrigatórios não são atendidos."""


def carregar_config(config_path: Path | str = DEFAULT_CONFIG_PATH) -> dict[str, Any]:
    with Path(config_path).open("rb") as f:
        return tomllib.load(f)


def _dominio_host(url_ou_dominio: str | None) -> str | None:
    if not url_ou_dominio or not isinstance(url_ou_dominio, str):
        return None
    raw = url_ou_dominio.strip().lower()
    if "://" in raw:
        host = urlsplit(raw).hostname
    else:
        host = raw.split("/")[0].split(":")[0]
    if not host:
        return None
    return host[4:] if host.startswith("www.") else host


def _url_valida(url: str | None, *, exigir_https: bool = False) -> bool:
    if not url or not isinstance(url, str):
        return False
    u = url.strip()
    if not (8 <= len(u) <= 2000):
        return False
    parsed = urlsplit(u)
    if exigir_https and parsed.scheme != "https":
        return False
    if not exigir_https and parsed.scheme not in {"http", "https"}:
        return False
    return bool(parsed.netloc and "." in parsed.netloc)


def _data_iso_valida(valor: str | None) -> bool:
    if not valor or not isinstance(valor, str):
        return False
    try:
        date.fromisoformat(valor.strip())
        return True
    except ValueError:
        return False


def _datetime_iso_estrito(valor: str | None) -> str | None:
    if not valor or not isinstance(valor, str):
        return None
    s = valor.strip()
    try:
        if len(s) == 10:
            date.fromisoformat(s)
            return f"{s}T00:00:00Z"
        datetime.fromisoformat(s.replace("Z", "+00:00"))
        return s
    except ValueError:
        return None


def _datetime_iso(valor: str | None, fallback: str) -> str:
    return _datetime_iso_estrito(valor) or fallback


def validar_trava_privacidade(config: dict[str, Any]) -> tuple[bool, list[str]]:
    """Confere a trava de privacidade (LGPD.md 0.1). Falha fechada."""
    priv = config.get("privacidade") or {}
    motivos: list[str] = []
    email = (priv.get("email_titular") or "").strip()
    url = (priv.get("url_aviso_privacidade") or "").strip()
    data_conf = (priv.get("email_presente_no_aviso_em") or "").strip()

    if not email or not _EMAIL_RE.fullmatch(email):
        motivos.append("email_titular_ausente_ou_invalido")
    if not _url_valida(url, exigir_https=True):
        motivos.append("url_aviso_privacidade_ausente_ou_nao_https")
    if not _data_iso_valida(data_conf):
        motivos.append("data_conferencia_aviso_ausente_ou_invalida")
    return (len(motivos) == 0), motivos


def mapear_stage(etapas: dict[str, Any] | None, config: dict[str, Any]) -> str:
    """Mapeia as três dimensões (regulatoria, construtiva, comercial) para stage único.

    Usa exclusivamente a tabela e precedência declaradas em config/crm.toml.
    Sem correspondência -> "unknown".
    """
    if not isinstance(etapas, dict):
        return "unknown"
    cfg_etapas = config.get("etapas") or {}
    precedencia = cfg_etapas.get("precedencia") or []

    # Regra composta explícita: concluída só vira completed_active_sales com prova comercial.
    estado_construtiva = _extrair_estado_dimensao(etapas.get("construtiva"))
    estado_comercial = _extrair_estado_dimensao(etapas.get("comercial"))
    if estado_construtiva == "concluida":
        vendas_ativas = set((cfg_etapas.get("compostas") or {}).get("concluida_com_venda_ativa") or [])
        if estado_comercial in vendas_ativas:
            return "completed_active_sales"
        return "unknown"

    for dimensao in precedencia:
        mapa = cfg_etapas.get(dimensao) or {}
        estado = _extrair_estado_dimensao(etapas.get(dimensao))
        if estado and estado in mapa:
            candidato = mapa[estado]
            if candidato in VALID_STAGES:
                return candidato
    return "unknown"


def _extrair_estado_dimensao(valor: Any) -> str | None:
    if isinstance(valor, dict):
        estado = valor.get("estado")
        return estado.strip() if isinstance(estado, str) and estado.strip() else None
    if isinstance(valor, str) and valor.strip():
        return valor.strip()
    return None


def calcular_confianca(registro: dict[str, Any], config: dict[str, Any]) -> float:
    """Calcula confidence apenas pela regra declarada em config (nunca usa prioridade)."""
    cfg_conf = config.get("confianca") or {}
    por_tit = cfg_conf.get("por_titularidade") or {}
    titularidade = ((registro.get("site") or {}).get("titularidade") or "").strip()
    if titularidade in por_tit:
        valor = float(por_tit[titularidade])
    else:
        valor = float(cfg_conf.get("padrao", 0.5))
    return max(0.0, min(1.0, valor))


def _registrar_contatos_eua_bloqueados(
    canais: list[dict[str, Any]],
    *,
    contatos_omitidos: list[dict[str, Any]],
    identificador: str,
) -> list[dict[str, Any]]:
    """Nenhum contato americano é exportado enquanto regras dos EUA não forem refeitas."""
    for canal in canais:
        contatos_omitidos.append({
            "empresa": identificador,
            "tipo": canal.get("tipo"),
            "motivo": "contato_eua_bloqueado",
        })
    return []


def _data_evidencia_projeto(projeto: dict[str, Any]) -> str | None:
    """Extrai a data ISO da primeira evidência datada do projeto (evidencias ou etapas)."""
    ev_map = projeto.get("evidencias") or {}
    if isinstance(ev_map, dict):
        for ev in ev_map.values():
            if isinstance(ev, dict):
                dt = _datetime_iso_estrito(ev.get("data"))
                if dt:
                    return dt
    etapas = projeto.get("etapas") or {}
    if isinstance(etapas, dict):
        for info in etapas.values():
            if isinstance(info, dict):
                for ev in info.get("evidencias") or []:
                    if isinstance(ev, dict):
                        dt = _datetime_iso_estrito(ev.get("data"))
                        if dt:
                            return dt
    return None


def _eh_mei_ou_ei_ou_desconhecida(empresa: dict[str, Any]) -> tuple[bool, str | None]:
    if empresa.get("mei_ou_empresario_individual") is True:
        return True, "mei_ou_empresario_individual"
    nat = empresa.get("natureza_juridica")
    if nat is None or not str(nat).strip():
        return True, "natureza_juridica_desconhecida"
    nat_norm = str(nat).strip().lower()
    if nat_norm in _NATUREZAS_RECUSADAS:
        motivo = "mei_ou_empresario_individual" if nat_norm in {"2135", "213-5", "mei", "empresario_individual"} else "natureza_juridica_desconhecida"
        return True, motivo
    return False, None


def _tem_canal(registro: dict[str, Any]) -> bool:
    canais = registro.get("canais") or []
    site_url = ((registro.get("site") or {}).get("url") or "").strip()
    return bool(canais) or bool(site_url)


def _coletar_evidencias_empresa(
    registro: dict[str, Any],
    *,
    website: str,
    confidence: float,
    observed_at: str,
) -> list[dict[str, Any]]:
    evidencias: list[dict[str, Any]] = []
    vistos: set[tuple[str, str]] = set()
    for emp in registro.get("empreendimentos") or []:
        ev_map = emp.get("evidencias") or {}
        if isinstance(ev_map, dict):
            for campo, ev in ev_map.items():
                if not isinstance(ev, dict):
                    continue
                url = ev.get("url") or emp.get("url")
                trecho = (ev.get("trecho") or "").strip()
                if not (_url_valida(url) and trecho):
                    continue
                chave = (url, trecho)
                if chave in vistos:
                    continue
                vistos.add(chave)
                evidencias.append({
                    "source_url": url[:2000],
                    "source_title": f"Evidencia {campo}"[:240],
                    "observed_at": _datetime_iso(ev.get("data"), observed_at),
                    "confidence": confidence,
                    "claim": trecho[:1000],
                    "document_date": None,
                })
                if len(evidencias) >= 30:
                    return evidencias
        etapas = emp.get("etapas") or {}
        if isinstance(etapas, dict):
            for dim, info in etapas.items():
                if not isinstance(info, dict):
                    continue
                for ev in info.get("evidencias") or []:
                    if not isinstance(ev, dict):
                        continue
                    url = ev.get("url") or emp.get("url")
                    trecho = (ev.get("trecho") or "").strip()
                    if not (_url_valida(url) and trecho):
                        continue
                    chave = (url, trecho)
                    if chave in vistos:
                        continue
                    vistos.add(chave)
                    evidencias.append({
                        "source_url": url[:2000],
                        "source_title": f"Evidencia etapa {dim}"[:240],
                        "observed_at": _datetime_iso(ev.get("data"), observed_at),
                        "confidence": confidence,
                        "claim": trecho[:1000],
                        "document_date": None,
                    })
                    if len(evidencias) >= 30:
                        return evidencias
    return evidencias


def converter_para_crm(
    registros: list[dict[str, Any]],
    *,
    suprimido: Callable[..., str | None] | None,
    config: dict[str, Any] | None = None,
    config_path: Path | str = DEFAULT_CONFIG_PATH,
    job_id: str | None = None,
    generated_at: str | None = None,
) -> dict[str, Any]:
    """Converte registros construtoras-v1 para o JSON do conecta-crm + relatório de lacunas.

    Falha fechada:
    - Sem `suprimido` callable injetado -> levanta ErroTravaExportacao.
    - Sem trava de privacidade completa -> recusa qualquer empresa com canal (inclusive site).
    - Recusa MEI, empresário individual e natureza jurídica desconhecida.
    - Empresas brasileiras não são forçadas para US; vão para o relatório de lacunas.
    """
    if suprimido is None or not callable(suprimido):
        raise ErroTravaExportacao("Interface suprimido(**chaves) obrigatória (falha fechada).")

    cfg = config if config is not None else carregar_config(config_path)
    trava_ok, motivos_trava = validar_trava_privacidade(cfg)
    agora = generated_at or datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

    recusadas: list[dict[str, Any]] = []
    lacunas: list[dict[str, Any]] = []
    projetos_omitidos: list[dict[str, Any]] = []
    contatos_omitidos: list[dict[str, Any]] = []
    companies: list[dict[str, Any]] = []
    warnings: list[str] = []

    cfg_porte = (cfg.get("empresa") or {}).get("porte") or {}

    for idx, reg in enumerate(registros):
        empresa = reg.get("empresa") or {}
        cnpj = (empresa.get("cnpj") or "").strip()
        nome = (empresa.get("nome_fantasia") or empresa.get("razao_social") or "").strip()
        ident = cnpj or nome or f"registro_{idx}"

        # 1. Trava de privacidade (falha fechada, sem opção para pular)
        if not trava_ok and _tem_canal(reg):
            recusadas.append({
                "empresa": ident,
                "motivo": "trava_privacidade_incompleta",
                "detalhes": list(motivos_trava),
            })
            continue

        # 2. MEI, empresário individual e natureza jurídica desconhecida
        recusar_nat, motivo_nat = _eh_mei_ou_ei_ou_desconhecida(empresa)
        if recusar_nat:
            recusadas.append({"empresa": ident, "motivo": motivo_nat})
            continue

        # 3. Lista de supressão (falha fechada se a consulta falhar)
        site_url = ((reg.get("site") or {}).get("url") or "").strip()
        dominio = _dominio_host(site_url)
        try:
            chaves: dict[str, Any] = {}
            if cnpj:
                chaves["cnpj"] = cnpj
                if len(cnpj) >= 8:
                    chaves["raiz"] = cnpj[:8]
            if dominio:
                chaves["dominio"] = dominio
            escopo_sup = suprimido(**chaves) if chaves else None
        except Exception as exc:
            raise ErroTravaExportacao(f"Falha ao consultar lista de supressão: {exc}") from exc

        if escopo_sup is not None:
            recusadas.append({"empresa": ident, "motivo": f"suprimido:{escopo_sup}"})
            continue

        # 4. Compatibilidade de mercado: UF nunca decide o mercado (AL, MA, MS, MT, PA, SC existem nos dois países).
        # Registro com CNPJ ou cidade_piloto é brasileiro; só exporta se declarar mercado="US" explicitamente.
        mercado_declarado = (reg.get("mercado") or "").strip().upper()
        cidade_piloto = (reg.get("cidade_piloto") or "").strip()
        uf_sede = (empresa.get("uf_sede") or "").strip().upper()
        if cnpj or cidade_piloto or mercado_declarado != "US":
            lacunas.append({
                "empresa": ident,
                "uf_sede": uf_sede or None,
                "motivo": "mercado_brasileiro_ou_nao_us",
            })
            continue

        estados_projetos = {
            (p.get("uf") or "").strip().upper()
            for p in (reg.get("empreendimentos") or [])
            if (p.get("uf") or "").strip()
        }
        estados_us = sorted(s for s in ({uf_sede} | estados_projetos) if s in US_STATES)
        if not estados_us or (uf_sede and uf_sede not in US_STATES):
            lacunas.append({
                "empresa": ident,
                "uf_sede": uf_sede or None,
                "motivo": "estado_us_invalido_ou_ausente",
            })
            continue

        # 5. Campos obrigatórios de Company: name, website, evidence (nunca preencher com suposição)
        if not nome:
            lacunas.append({"empresa": ident, "motivo": "campo_obrigatorio_ausente:name"})
            continue
        if not _url_valida(site_url):
            lacunas.append({"empresa": ident, "motivo": "campo_obrigatorio_ausente:website"})
            continue

        confidence = calcular_confianca(reg, cfg)
        evidencias = _coletar_evidencias_empresa(
            reg, website=site_url, confidence=confidence, observed_at=agora
        )
        if not evidencias:
            lacunas.append({"empresa": ident, "motivo": "campo_obrigatorio_ausente:evidence"})
            continue

        # 6. Projetos (omitir projeto sem campo obrigatório, nunca inventar)
        projects: list[dict[str, Any]] = []
        for p in reg.get("empreendimentos") or []:
            p_nome = (p.get("nome") or "").strip()
            p_url = (p.get("url") or "").strip()
            p_city = (p.get("cidade") or "").strip()
            p_state = (p.get("uf") or "").strip().upper()
            p_observed_at = _data_evidencia_projeto(p)
            faltantes = []
            if not p_nome:
                faltantes.append("name")
            if not _url_valida(p_url):
                faltantes.append("source_url")
            if not p_city:
                faltantes.append("city")
            if p_state not in US_STATES:
                faltantes.append("state")
            if not p_observed_at:
                faltantes.append("observed_at")
            if faltantes:
                projetos_omitidos.append({
                    "empresa": ident,
                    "projeto": p_nome or p_url or None,
                    "motivo": f"campos_obrigatorios_ausentes:{','.join(faltantes)}",
                })
                continue

            btype = (p.get("building_type") or "unknown").strip()
            if btype not in VALID_BUILDING_TYPES:
                btype = "unknown"
            stage = mapear_stage(p.get("etapas"), cfg)
            stage_as_of = p.get("stage_as_of") if _data_iso_valida(p.get("stage_as_of")) else None

            projects.append({
                "source_url": p_url[:2000],
                "source_title": p_nome[:240],
                "observed_at": p_observed_at,
                "confidence": confidence,
                "name": p_nome[:240],
                "address": ((p.get("endereco") or "").strip())[:1000],
                "city": p_city[:240],
                "state": p_state,
                "building_type": btype,
                "stage": stage,
                "stage_as_of": stage_as_of,
            })
            if len(projects) >= 20:
                break

        # 7. Contatos (contato americano bloqueado)
        contacts = _registrar_contatos_eua_bloqueados(
            reg.get("canais") or [],
            contatos_omitidos=contatos_omitidos,
            identificador=ident,
        )

        ctype = (empresa.get("company_type") or "unknown").strip()
        if ctype not in VALID_COMPANY_TYPES:
            ctype = "unknown"
        porte_raw = str(empresa.get("porte") or "").strip()
        size_tier = cfg_porte.get(porte_raw, "unknown")
        if size_tier not in VALID_SIZE_TIERS:
            size_tier = "unknown"

        companies.append({
            "name": nome[:240],
            "website": site_url[:2000],
            "company_type": ctype,
            "size_tier": size_tier,
            "states_active": estados_us[:50],
            "projects": projects,
            "contacts": contacts,
            "evidence": evidencias[:30],
            "status": "unverified",
        })
        if len(companies) >= 50:
            warnings.append("Limite de 50 empresas do contrato atingido; excedentes omitidos.")
            break

    payload: dict[str, Any] | None = None
    if companies:
        estado_principal = companies[0]["states_active"][0]
        jid = job_id if (job_id and re.fullmatch(r"[a-f0-9]{32}", job_id)) else uuid.uuid4().hex
        if lacunas:
            warnings.append(f"{len(lacunas)} registro(s) omitido(s) por lacuna de contrato.")
        if recusadas:
            warnings.append(f"{len(recusadas)} registro(s) recusado(s) por trava/regra LGPD.")
        payload = {
            "job_id": jid,
            "market": "US",
            "state": estado_principal,
            "target_count": len(companies),
            "generated_at": agora,
            "companies": companies,
            "warnings": [w[:500] for w in warnings[:20]],
        }

    relatorio_lacunas = {
        "contagens": {
            "total_entrada": len(registros),
            "exportadas": len(companies),
            "recusadas": len(recusadas),
            "lacunas": len(lacunas),
            "projetos_omitidos": len(projetos_omitidos),
            "contatos_omitidos": len(contatos_omitidos),
        },
        "recusadas": recusadas,
        "lacunas": lacunas,
        "projetos_omitidos": projetos_omitidos,
        "contatos_omitidos": contatos_omitidos,
    }
    return {"payload": payload, "relatorio_lacunas": relatorio_lacunas}
