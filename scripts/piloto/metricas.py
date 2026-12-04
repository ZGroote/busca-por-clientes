"""Metricas do piloto (F2-04, ADR-011): sistema x padrao-ouro cego, canal "site".

Unidade da precisao: cada afirmacao (estabelecimento, site). Recall: estabelecimentos que tem site no gabarito.
Cobertura/abstencao/falso positivo: estabelecimentos rotulados. Todas ponderadas por peso_gabarito (N_h/n_h),
com intervalo de Wilson sobre o n efetivo de Kish. Linha sem rotulo de site fica fora e e contada.
Instagram e Google Business nao sao medidos: o sistema ainda nao os afirma.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
from urllib.parse import urlsplit

from ics.importers.cnpj import load_public_suffixes, registrable_domain

NOT_FOUND = "não encontrado"
# Em plataformas compartilhadas o dominio nao identifica a pagina: compara tambem o primeiro trecho do caminho.
PLATFORMS = {"instagram.com", "facebook.com", "linktr.ee", "wa.me", "google.com", "linktree.com"}

PREDICTIONS_SQL = """
    SELECT chave_natural, url FROM (
        SELECT DISTINCT ON (e.id, r.url) e.chave_natural, r.url, o.estado
        FROM public.observation o
        JOIN public.entity e ON e.id = o.entity_id
        JOIN public.ingestion_run r ON r.id = o.ingestion_run_id
        WHERE o.atributo = 'site_titularidade' AND r.estado = 'concluida' AND e.chave_natural = ANY(%s)
        ORDER BY e.id, r.url, r.publicado_em DESC, o.id DESC
    ) latest WHERE estado IN ('confirmado', 'provavel')
"""


def site_key(url: str, rules) -> str | None:
    url = url.strip()
    parts = urlsplit(url if "://" in url else "https://" + url)
    host = (parts.hostname or "").rstrip(".").removeprefix("www.")
    if "." not in host:
        return None
    domain = registrable_domain(host.encode("idna").decode("ascii"), rules) or host
    if domain in PLATFORMS:
        return domain + "/" + parts.path.strip("/").split("/")[0].lower()
    return domain


def wilson(pairs: list[tuple[float, bool]], z: float = 1.96) -> dict:
    """pairs = (peso, acertou). Devolve proporcao ponderada, intervalo e contagens brutas."""
    result = {"valor": None, "ic95": None, "n": len(pairs), "acertos": sum(hit for _, hit in pairs)}
    total = sum(weight for weight, _ in pairs)
    if not total:
        return result
    p = sum(weight for weight, hit in pairs if hit) / total
    n = total ** 2 / sum(weight ** 2 for weight, _ in pairs)
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    result.update(valor=p, ic95=[max(0.0, centre - half), min(1.0, centre + half)])
    return result


def measure(units: list[dict]) -> dict:
    """units: {peso, ouro: chave|None, previsto: set de chaves}."""
    assertions = [(u["peso"], key == u["ouro"]) for u in units for key in u["previsto"]]
    return {
        "rotulados": len(units),
        "precisao": wilson(assertions),
        "recall": wilson([(u["peso"], u["ouro"] in u["previsto"]) for u in units if u["ouro"]]),
        "cobertura": wilson([(u["peso"], bool(u["previsto"])) for u in units]),
        "abstencao": wilson([(u["peso"], not u["previsto"]) for u in units]),
        "falso_positivo": wilson([(u["peso"], bool(u["previsto"] - {u["ouro"]})) for u in units]),
        "afirmou_site_que_o_gabarito_nao_achou": sum(bool(u["previsto"]) and u["ouro"] is None for u in units),
    }


def report(sample: list[dict], gold: list[dict], predictions: dict[str, list[str]], rules) -> dict:
    by_id = {row["id"]: row for row in sample}
    units, unlabeled = [], 0
    for row in gold:
        info = by_id.get(row["id"])
        if info is None or not info.get("peso_gabarito"):
            raise ValueError(f"id fora da subamostra do gabarito: {row['id']}")
        answer = (row.get("site") or "").strip()
        key = None if answer == NOT_FOUND else site_key(answer, rules) if answer else None
        if not answer or (answer != NOT_FOUND and key is None):
            unlabeled += 1
            continue
        units.append({"peso": float(info["peso_gabarito"]), "segmento": info["segmento"], "ouro": key,
                      "previsto": {k for url in predictions.get(row["id"], ()) if (k := site_key(url, rules))}})
    segments = sorted({unit["segmento"] for unit in units})
    return {
        "total": measure(units),
        "segmentos": {name: measure([u for u in units if u["segmento"] == name]) for name in segments},
        "sem_rotulo_ou_ilegivel": unlabeled,
        "fracao_sem_candidato": wilson([(float(r["peso"]), r["tem_candidato"] == "nao") for r in sample]),
        "taxa_informacao_inventada": "não calculada: exige conferir à mão a evidência de cada falso positivo",
    }


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source))


def predictions_from_db(env: str, ids: list[str]) -> dict[str, list[str]]:
    from ics.importers.cnpj import app_connection

    found: dict[str, list[str]] = {}
    with app_connection(env) as conn:
        for cnpj, url in conn.execute(PREDICTIONS_SQL, (ids,)).fetchall():
            found.setdefault(cnpj, []).append(url)
    return found


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gabarito", type=Path, help="CSV exportado pela página de rotulagem")
    parser.add_argument("--amostra", type=Path, default=Path(r"C:\ics\run\piloto\amostra.csv"))
    parser.add_argument("--env", default="dev")
    parser.add_argument("--saida", type=Path)
    args = parser.parse_args(argv)
    sample, gold = read_csv(args.amostra), read_csv(args.gabarito)
    result = report(sample, gold, predictions_from_db(args.env, [r["id"] for r in gold]), load_public_suffixes())
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.saida:
        args.saida.write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
