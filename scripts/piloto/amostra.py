"""Amostra do piloto (F2-04, ADR-011): 300 estratificados e subamostra de 100 para o padrao-ouro.

Estratos explicitos: segmento x relevancia x tem_candidato (minimo 1 por estrato, resto proporcional).
Natureza juridica entra como estratificacao implicita (sorteio sistematico dentro do estrato).
Os pesos N_h/n_h saem no CSV para que as metricas desfacam o minimo por estrato.
"""
from __future__ import annotations

import argparse
import csv
import heapq
import json
import random
from collections import defaultdict
from datetime import datetime
from pathlib import Path

SEED = 204_300_100
OUTPUT = Path(r"C:\ics\run\piloto\amostra.csv")
GOLD_INPUT = Path(r"C:\ics\run\gabarito\entrada.csv")
GOLD_FIELDS = ("id", "nome_fantasia", "razao_social", "logradouro", "numero", "bairro", "cep", "segmento")
SAMPLE_FIELDS = ("id", "segmento", "relevancia", "natureza", "tem_candidato", "peso", "peso_gabarito")

POPULATION_SQL = """
    WITH facts AS MATERIALIZED (
        SELECT entity_id, jsonb_object_agg(atributo, valor) AS f
        FROM public.estado_em(current_date, clock_timestamp())
        WHERE atributo IN ('situacao_cadastral', 'natureza_juridica', 'endereco', 'nome_fantasia', 'razao_social',
                           'segmento', 'relevancia_comercial', 'rel_pessoa_juridica', 'site_candidato',
                           'dominio_email')
          AND valor IS NOT NULL
        GROUP BY entity_id
    )
    SELECT e.chave_natural, branch.f, company.f
    FROM facts branch
    JOIN public.entity e ON e.id = branch.entity_id AND e.tipo = 'estabelecimento_cadastral'
    LEFT JOIN facts company ON company.entity_id = (branch.f->'rel_pessoa_juridica'->>'entity_id')::bigint
    WHERE branch.f->'endereco'->>'municipio' = '7079'
      AND branch.f->>'situacao_cadastral' = '02'
      AND branch.f->>'relevancia_comercial' <> 'nao_aplicavel'
    ORDER BY e.chave_natural
"""


def allocate(sizes: dict, total: int) -> dict:
    """Minimo 1 por estrato; as demais vagas vao pelo metodo de Webster (proporcional), sem passar de N_h."""
    if len(sizes) > total:
        raise ValueError(f"{len(sizes)} estratos nao cabem em {total} vagas")
    if sum(sizes.values()) < total:
        raise ValueError(f"populacao de {sum(sizes.values())} menor que a amostra de {total}")
    taken = {key: 1 for key in sizes}
    queue = [(-size / 1.5, str(key), key) for key, size in sizes.items() if size > 1]
    heapq.heapify(queue)
    for _ in range(total - len(sizes)):
        _, tie, key = heapq.heappop(queue)
        taken[key] += 1
        if taken[key] < sizes[key]:
            heapq.heappush(queue, (-sizes[key] / (taken[key] + 0.5), tie, key))
    return taken


def stratified(rows: list[dict], key, total: int, rng: random.Random, order=lambda row: "") -> list[tuple[dict, float]]:
    """Devolve (linha, peso N_h/n_h). Dentro do estrato: embaralha, ordena por `order`, sorteio sistematico."""
    groups = defaultdict(list)
    for row in rows:
        groups[key(row)].append(row)
    taken = allocate({name: len(items) for name, items in groups.items()}, total)
    chosen = []
    for name in sorted(groups, key=str):
        items = sorted(groups[name], key=lambda row: row["id"])
        rng.shuffle(items)
        items.sort(key=order)
        step = len(items) / taken[name]
        start = rng.random() * step
        chosen += [(items[int(start + i * step)], step) for i in range(taken[name])]
    return chosen


def draw(population: list[dict], seed: int = SEED, size: int = 300, gold: int = 100):
    rng = random.Random(seed)
    first = stratified(population, lambda r: (r["segmento"], r["relevancia"], r["tem_candidato"]), size, rng,
                       order=lambda r: r["natureza"])
    sample = [{**row, "peso": weight, "peso_gabarito": ""} for row, weight in first]
    if len({row["segmento"] for row in sample}) < 6:
        raise ValueError("a amostra cobre menos de 6 segmentos (exigencia do brief)")
    # Estratos mais grossos no segundo estagio: com 100 vagas os finos virariam quase um por estrato.
    coarse = lambda r: (r["segmento"], r["tem_candidato"])
    subsample = [row for row, _ in stratified(sample, coarse, gold, rng,
                                              order=lambda r: (r["relevancia"], r["natureza"]))]
    # Peso por razao: dentro de cada grupo os pesos dos 100 somam o mesmo que os dos 300.
    whole, part = defaultdict(float), defaultdict(float)
    for row in sample:
        whole[coarse(row)] += row["peso"]
    for row in subsample:
        part[coarse(row)] += row["peso"]
    for row in subsample:
        row["peso_gabarito"] = row["peso"] * whole[coarse(row)] / part[coarse(row)]
    rng.shuffle(subsample)  # a ordem de rotulagem nao revela o estrato
    return sample, subsample


def population_from_db(env: str) -> list[dict]:
    from ics.importers.cnpj import app_connection

    with app_connection(env) as conn:
        rows = conn.execute(POPULATION_SQL).fetchall()
    population = []
    for cnpj, branch, company in rows:
        company = company or {}
        address = branch.get("endereco") or {}
        population.append({
            "id": cnpj,
            "segmento": branch.get("segmento") or "nao_verificado",
            "relevancia": branch.get("relevancia_comercial") or "nao_verificado",
            "natureza": str(branch.get("natureza_juridica") or company.get("natureza_juridica") or ""),
            # 'compartilhado' e marcador sem dominio: nao ha o que verificar
            "tem_candidato": "sim" if branch.get("site_candidato")
            or branch.get("dominio_email") not in (None, "compartilhado") else "nao",
            "nome_fantasia": branch.get("nome_fantasia") or "",
            "razao_social": company.get("razao_social") or branch.get("razao_social") or "",
            "logradouro": " ".join(filter(None, (address.get("tipo_logradouro"), address.get("logradouro")))),
            "numero": address.get("numero") or "",
            "bairro": address.get("bairro") or "",
            "cep": address.get("cep") or "",
        })
    return population


def exclude_used_ids(population: list[dict], excluded_ids: set[str]) -> tuple[list[dict], int]:
    selected = [row for row in population if str(row["id"]) not in excluded_ids]
    return selected, len(population) - len(selected)


def write_csv(path: Path, fields, rows) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env", default="dev")
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--saida", type=Path, default=OUTPUT)
    parser.add_argument("--gabarito", type=Path, default=GOLD_INPUT)
    parser.add_argument("--excluir", type=Path)
    args = parser.parse_args(argv)
    if args.saida.exists() or args.gabarito.exists():
        parser.error("a amostra ja existe: sortear de novo invalidaria a rotulagem; apague a mao se for a intencao")
    population = population_from_db(args.env)
    excluded_ids = set()
    if args.excluir:
        with args.excluir.open(encoding="utf-8-sig", newline="") as source:
            reader = csv.DictReader(source)
            if not reader.fieldnames or "id" not in reader.fieldnames:
                parser.error("CSV de exclusão deve conter a coluna id")
            excluded_ids = {row["id"] for row in reader if row.get("id")}
    population, excluded_count = exclude_used_ids(population, excluded_ids)
    sample, subsample = draw(population, args.seed)
    write_csv(args.saida, SAMPLE_FIELDS, sample)
    write_csv(args.gabarito, GOLD_FIELDS, subsample)
    summary = {
        "semente": args.seed, "gerado_em": datetime.now().isoformat(timespec="seconds"),
        "populacao": len(population), "amostra": len(sample), "gabarito": len(subsample),
        "excluidos": excluded_count,
        "sem_candidato_na_populacao": sum(r["tem_candidato"] == "nao" for r in population),
        "sem_candidato_na_amostra": sum(r["tem_candidato"] == "nao" for r in sample),
        "segmentos_na_amostra": len({r["segmento"] for r in sample}),
    }
    args.saida.with_suffix(".json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
