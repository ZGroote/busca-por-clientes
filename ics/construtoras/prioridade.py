"""Prioridade comercial (hipótese) para construtoras, separada da confiança."""

import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_SINAIS_VISUAIS_PREVIOS = ("tour_360", "tour_3d", "matterport", "maquete_interativa")


def load_prioridade_config(regras_path=ROOT / "config/construtoras.toml"):
    with Path(regras_path).open("rb") as f:
        data = tomllib.load(f)
    if "prioridade" not in data:
        raise ValueError("Seção [prioridade] ausente na configuração")
    return data["prioridade"]


def _evidencia_etapa(emp, dimensao):
    evidencias = (emp.get("etapas") or {}).get(dimensao, {}).get("evidencias") or []
    if evidencias and isinstance(evidencias[0], dict):
        return evidencias[0].get("url") or emp.get("url"), evidencias[0].get("data")
    return emp.get("url"), None


def _evidencia_sinal(emp, sinal):
    ev = (emp.get("sinais") or {}).get(sinal, {}).get("evidencia") or {}
    if isinstance(ev, dict):
        return ev.get("url") or emp.get("url"), ev.get("data")
    return emp.get("url"), None


def _esta_encerrado(emp):
    etapas = emp.get("etapas") or {}
    comercial = (etapas.get("comercial") or {}).get("estado")
    construtiva = (etapas.get("construtiva") or {}).get("estado")
    return comercial == "esgotado" or construtiva == "concluida"


def _sufixo_coleta(data_coleta):
    return f" (coletado em {data_coleta}; data da coleta, não do anúncio)" if data_coleta else ""


def avaliar_prioridade(
    registro,
    *,
    estande_autorizado=None,
    regras_path=ROOT / "config/construtoras.toml",
    config=None,
):
    """Calcula pontuação de prioridade comercial como hipótese, com motivo e evidência."""
    cfg = config if config is not None else load_prioridade_config(regras_path)
    versao = cfg["versao"]
    pesos = cfg["pesos"]
    min_simultaneos = int(cfg.get("minimo_lancamentos_simultaneos", 2))
    ignorar_encerrados = bool(cfg.get("ignorar_esgotado_ou_concluida", True))

    empreendimentos = list(registro.get("empreendimentos") or [])
    pendencias = list(registro.get("pendencias") or [])
    motivos_pendencia = {p.get("motivo") for p in pendencias if isinstance(p, dict)}

    if "fonte_desabilitada" in motivos_pendencia or not empreendimentos:
        return {
            "natureza": "hipotese_comercial",
            "pontos": None,
            "situacao": "informacao_insuficiente",
            "motivos": [],
            "versao_regras": versao,
        }

    ativos = [e for e in empreendimentos if not (ignorar_encerrados and _esta_encerrado(e))]
    motivos = []

    pre_lancamentos = [
        e for e in ativos
        if ((e.get("etapas") or {}).get("comercial") or {}).get("estado") == "pre_lancamento"
    ]
    lancamentos = [
        e for e in ativos
        if ((e.get("etapas") or {}).get("comercial") or {}).get("estado") == "lancamento"
    ]

    if pre_lancamentos:
        emp = pre_lancamentos[0]
        url, data = _evidencia_etapa(emp, "comercial")
        motivos.append({
            "regra": "pre_lancamento",
            "pontos": int(pesos["pre_lancamento"]),
            "evidencia_url": url,
            "observacao": f"Pré-lançamento detectado em {emp.get('nome') or 'empreendimento'}{_sufixo_coleta(data)}",
        })

    if lancamentos:
        emp = lancamentos[0]
        url, data = _evidencia_etapa(emp, "comercial")
        motivos.append({
            "regra": "lancamento",
            "pontos": int(pesos["lancamento"]),
            "evidencia_url": url,
            "observacao": f"Lançamento detectado em {emp.get('nome') or 'empreendimento'}{_sufixo_coleta(data)}",
        })

    em_lancamento = pre_lancamentos + lancamentos
    if len(em_lancamento) >= min_simultaneos:
        emp = em_lancamento[0]
        url, data = _evidencia_etapa(emp, "comercial")
        motivos.append({
            "regra": "varios_lancamentos_simultaneos",
            "pontos": int(pesos["varios_lancamentos_simultaneos"]),
            "evidencia_url": url,
            "observacao": f"{len(em_lancamento)} lançamentos/pré-lançamentos simultâneos detectados{_sufixo_coleta(data)}",
        })

    if estande_autorizado and isinstance(estande_autorizado, dict):
        ev_url = estande_autorizado.get("evidencia_url") or estande_autorizado.get("url")
        if ev_url:
            data = estande_autorizado.get("data")
            motivos.append({
                "regra": "estande_autorizado",
                "pontos": int(pesos["estande_autorizado"]),
                "evidencia_url": ev_url,
                "observacao": f"Estande de vendas autorizado em licenciamento{_sufixo_coleta(data)}",
            })

    com_plantas_2d = [
        e for e in ativos
        if ((e.get("sinais") or {}).get("plantas_2d") or {}).get("estado") == "detectado"
    ]
    if com_plantas_2d:
        emp = com_plantas_2d[0]
        url, data = _evidencia_sinal(emp, "plantas_2d")
        motivos.append({
            "regra": "plantas_2d",
            "pontos": int(pesos["plantas_2d"]),
            "evidencia_url": url,
            "observacao": f"Plantas 2D detectadas em {emp.get('nome') or 'empreendimento'}{_sufixo_coleta(data)}",
        })

    visual_achado = None
    for emp in ativos:
        sinais = emp.get("sinais") or {}
        for sinal in _SINAIS_VISUAIS_PREVIOS:
            if (sinais.get(sinal) or {}).get("estado") == "detectado":
                visual_achado = (emp, sinal)
                break
        if visual_achado:
            break

    if visual_achado:
        emp, sinal = visual_achado
        url, data = _evidencia_sinal(emp, sinal)
        motivos.append({
            "regra": "investimento_visual_previo",
            "pontos": int(pesos["investimento_visual_previo"]),
            "evidencia_url": url,
            "observacao": f"Investimento visual prévio ({sinal}) detectado — cliente maduro{_sufixo_coleta(data)}",
        })

    return {
        "natureza": "hipotese_comercial",
        "pontos": sum(m["pontos"] for m in motivos),
        "situacao": "avaliada",
        "motivos": motivos,
        "versao_regras": versao,
    }
