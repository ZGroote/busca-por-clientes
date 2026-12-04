"""Generate an offline page for blind, manual gold-standard labeling."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
from urllib.parse import urlencode


FIELDS = (
    "id", "nome_fantasia", "razao_social", "logradouro", "numero", "bairro", "cep", "segmento",
)
LABELS = {
    "id": "ID", "nome_fantasia": "Nome fantasia", "razao_social": "Razão social",
    "logradouro": "Logradouro", "numero": "Número", "bairro": "Bairro", "cep": "CEP",
    "segmento": "Segmento",
}
OUTPUT_FIELDS = FIELDS + ("site", "instagram", "google_business", "observacao", "tempo_segundos")
DEFAULT_OUTPUT = Path(r"C:\ics\run\gabarito\gabarito.html")


def _safe_json(value: object) -> str:
    return (json.dumps(value, ensure_ascii=False)
            .replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
            .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))


def _search_links(name: str) -> dict[str, str]:
    return {
        "google": "https://www.google.com/search?" + urlencode({"q": f'{name} "São Carlos"'}),
        "maps": "https://www.google.com/maps/search/?" + urlencode({"api": "1", "query": f'{name} São Carlos'}),
        "instagram": "https://www.google.com/search?" + urlencode({"q": f'site:instagram.com "{name}" São Carlos'}),
    }


def _rows_from_csv(reader: csv.DictReader) -> list[dict[str, str]]:
    missing = set(FIELDS) - set(reader.fieldnames or ())
    if missing:
        raise ValueError("Colunas obrigatórias ausentes: " + ", ".join(sorted(missing)))
    rows = [{field: (row.get(field) or "") for field in FIELDS} for row in reader]
    if not rows:
        raise ValueError("O CSV precisa ter ao menos um estabelecimento.")
    ids = [row["id"].strip() for row in rows]
    if any(not item for item in ids) or len(set(ids)) != len(ids):
        raise ValueError("Os IDs precisam estar preenchidos e ser únicos.")
    for row in rows:
        row["links"] = _search_links(row["nome_fantasia"] or row["razao_social"])
    return rows


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as source:
        return _rows_from_csv(csv.DictReader(source))


def read_csv_text(text: str) -> list[dict[str, str]]:
    return _rows_from_csv(csv.DictReader(io.StringIO(text, newline="")))


def render(rows: list[dict[str, str]]) -> str:
    data = _safe_json(rows)
    storage_key = "ics:gabarito:v1:" + hashlib.sha256(data.encode("utf-8")).hexdigest()[:20]
    labels = _safe_json(LABELS)
    fields = _safe_json(list(FIELDS))
    return f'''<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Padrão-ouro | Rotulagem cega</title>
<style>
:root {{ color-scheme: light; --ink:#172b3a; --muted:#526778; --line:#d6e0e7; --paper:#f2f6f8; --white:#fff; --teal:#075b57; --teal-soft:#e6f3f1; --gold:#e7b44c; }}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:var(--paper); color:var(--ink); font:16px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif; }}
header {{ background:#102e3d; color:#fff; padding:1.4rem max(1rem,calc((100vw - 1120px)/2)); border-bottom:4px solid var(--gold); }}
header p {{ margin:.25rem 0 0; color:#d2e0e7; }}
main {{ max-width:1120px; margin:1.5rem auto; padding:0 1rem 3rem; }}
.toolbar {{ display:flex; align-items:center; justify-content:space-between; gap:1rem; flex-wrap:wrap; margin-bottom:1rem; }}
.progress {{ font-weight:700; font-variant-numeric:tabular-nums; }}
button {{ border:0; border-radius:5px; padding:.7rem 1rem; background:var(--teal); color:white; font:inherit; font-weight:650; cursor:pointer; }}
button:hover {{ background:#064844; }}
button:focus-visible,input:focus-visible,textarea:focus-visible {{ outline:3px solid var(--gold); outline-offset:2px; }}
.notice {{ color:var(--muted); font-size:.9rem; }}
.record {{ background:var(--white); border:1px solid var(--line); border-left:4px solid transparent; border-radius:6px; margin:0 0 1rem; padding:1rem; }}
.record.active {{ border-left-color:var(--teal); box-shadow:0 2px 9px #163b4b12; }}
.record-head {{ display:flex; align-items:center; gap:.8rem; flex-wrap:wrap; border-bottom:1px solid var(--line); padding-bottom:.7rem; }}
.record-head h2 {{ font-size:1.05rem; margin:0; flex:1; }}
.timer {{ color:var(--muted); font-size:.9rem; font-variant-numeric:tabular-nums; }}
.details {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(190px,1fr)); gap:.35rem 1rem; padding:.8rem 0; }}
.detail {{ overflow-wrap:anywhere; }}
.detail b {{ color:var(--muted); font-size:.82rem; display:block; }}
.searches {{ display:flex; gap:.65rem; flex-wrap:wrap; margin:.15rem 0 1rem; }}
a {{ color:#075b57; font-weight:650; }}
.answers {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(230px,1fr)); gap:.75rem; }}
label {{ display:block; font-weight:650; font-size:.9rem; }}
input[type=text],textarea {{ width:100%; margin-top:.25rem; padding:.6rem .65rem; border:1px solid #9badb9; border-radius:4px; color:var(--ink); background:#fff; font:inherit; }}
.not-found {{ display:flex; align-items:center; gap:.45rem; margin-top:.35rem; font-weight:450; color:var(--muted); }}
.not-found input {{ width:1rem; height:1rem; accent-color:var(--teal); }}
.notes {{ margin-top:.8rem; }}
.notes textarea {{ min-height:4rem; resize:vertical; }}
.storage-warning {{ color:#7a3e00; background:#fff1d5; padding:.7rem; border-radius:4px; margin:.75rem 0; }}
@media (max-width:600px) {{ header {{ padding:1.1rem 1rem; }} main {{ margin-top:1rem; }} .record {{ padding:.8rem; }} }}
</style>
</head>
<body>
<header><h1>Rotulagem do padrão-ouro</h1><p>Busca manual independente. Nenhum resultado automático é exibido.</p></header>
<main>
  <div class="toolbar"><div><div class="progress" id="progress" role="status">0/{len(rows)} concluídos</div><div class="notice">Marque “não encontrado” quando a busca não localizar um canal.</div></div><button id="export" type="button">Exportar CSV</button></div>
  <p id="storage-warning" class="storage-warning" hidden>O armazenamento local está indisponível neste navegador. Exporte o CSV para guardar seu progresso.</p>
  <section id="records" aria-label="Estabelecimentos para rotular"></section>
</main>
<script type="application/json" id="source-data">{data}</script>
<script>
"use strict";
const rows = JSON.parse(document.getElementById("source-data").textContent);
const labels = {labels};
const sourceFields = {fields};
const key = "{storage_key}";
const channels = ["site", "instagram", "google_business"];
const channelLabels = {{site:"Site", instagram:"Instagram", google_business:"Google Business"}};
let state = {{answers:{{}}, active:0}};
try {{ state = Object.assign(state, JSON.parse(localStorage.getItem(key) || "{{}}")); }} catch (_) {{ document.getElementById("storage-warning").hidden = false; }}
if (!state.answers || typeof state.answers !== "object") state.answers = {{}};
Object.values(state.answers).forEach(value=>{{if(!Number.isFinite(value.milliseconds))value.milliseconds=(Number(value.seconds)||0)*1000;delete value.seconds;}});
state.active = null;
let lastTick = Date.now();
const MAX_GAP_MS = 15 * 60 * 1000;
function answer(id) {{ return state.answers[id] ||= {{site:"",instagram:"",google_business:"",not_found:{{}},notes:"",milliseconds:0}}; }}
function save() {{ try {{ localStorage.setItem(key, JSON.stringify(state)); }} catch (_) {{ document.getElementById("storage-warning").hidden = false; }} }}
function escapeCsv(value) {{ let s = String(value ?? ""); if (/^[=+\\-@\\t\\r]/.test(s)) s = "'" + s; return '"' + s.replaceAll('"','""') + '"'; }}
function isComplete(id) {{ const value=answer(id);return channels.every(channel=>Boolean(value[channel]?.trim())||Boolean(value.not_found[channel])); }}
function displaySeconds(id) {{ return Math.round((answer(id).milliseconds||0)/1000); }}
function render() {{
  const root = document.getElementById("records");
  rows.forEach((row, index) => {{
    const data = document.createElement("article"); data.className = "record"; data.dataset.index = index;
    const head = document.createElement("div"); head.className = "record-head";
    const title = document.createElement("h2"); title.textContent = row.nome_fantasia || row.razao_social || row.id;
    const timer = document.createElement("span"); timer.className="timer"; timer.dataset.timer= row.id;
    const activate = document.createElement("button"); activate.type="button"; activate.textContent = "Ativar cronômetro"; activate.setAttribute("aria-label", `Ativar cronômetro para ${{title.textContent}}`); activate.addEventListener("click", () => setActive(index));
    head.append(title,timer,activate); data.append(head);
    const details = document.createElement("div"); details.className="details";
    sourceFields.forEach(field => {{ const item=document.createElement("div"); item.className="detail"; const label=document.createElement("b"); label.textContent=labels[field]; const value=document.createElement("span"); value.textContent=row[field]; item.append(label,value); details.append(item); }});
    data.append(details);
    const links=document.createElement("nav"); links.className="searches"; links.setAttribute("aria-label","Links de busca");
    [["google","Google"],["maps","Google Maps"],["instagram","Instagram via Google"]].forEach(([href,label])=>{{const a=document.createElement("a");a.href=row.links[href];a.target="_blank";a.rel="noopener noreferrer";a.textContent=label;a.addEventListener("click",()=>setActive(index));links.append(a);}}); data.append(links);
    const values=answer(row.id); const form=document.createElement("div"); form.className="answers";
    channels.forEach(channel=>{{
      const wrap=document.createElement("div"); const label=document.createElement("label"); label.textContent=channelLabels[channel];
      const input=document.createElement("input"); input.type="text"; input.autocomplete="off"; input.placeholder="URL ou domínio encontrado"; input.value=values[channel]||""; input.setAttribute("aria-label",`${{channelLabels[channel]}} — URL`);
      input.addEventListener("focus",()=>setActive(index)); input.addEventListener("input",()=>{{accrue();values[channel]=input.value; if(input.value){{values.not_found[channel]=false;wrap.querySelector("input[type=checkbox]").checked=false;}} save();updateProgress();}}); label.append(input); wrap.append(label);
      const nf=document.createElement("label");nf.className="not-found";const check=document.createElement("input");check.type="checkbox";check.checked=Boolean(values.not_found[channel]);check.addEventListener("focus",()=>setActive(index));check.addEventListener("change",()=>{{accrue();values.not_found[channel]=check.checked;if(check.checked){{values[channel]="";input.value="";}}save();updateProgress();}});nf.append(check,document.createTextNode("Não encontrado"));wrap.append(nf);form.append(wrap);
    }});
    data.append(form);
    const note=document.createElement("label");note.className="notes";note.textContent="Observação";const textarea=document.createElement("textarea");textarea.value=values.notes||"";textarea.setAttribute("aria-label",`Observação — ${{title.textContent}}`);textarea.addEventListener("focus",()=>setActive(index));textarea.addEventListener("input",()=>{{values.notes=textarea.value;save();}});note.append(textarea);data.append(note);
    data.addEventListener("click",event=>{{if(!event.target.closest("a,button,input,textarea,label"))setActive(index);}});root.append(data);
  }});
  updateTimers();updateProgress();
}}
function setActive(index) {{ accrue();state.active=index;lastTick=Date.now();save();document.querySelectorAll(".record").forEach((item,i)=>{{item.classList.toggle("active",i===index);const b=item.querySelector(".record-head button");b.textContent=i===index?"Em foco":"Ativar cronômetro";}});updateTimers(); }}
function accrue() {{ const now=Date.now();if(rows[state.active]&&!isComplete(rows[state.active].id))answer(rows[state.active].id).milliseconds+=(lastTick?Math.max(0,Math.min(now-lastTick,MAX_GAP_MS)):0);lastTick=now; }}
function updateTimers() {{ document.querySelectorAll("[data-timer]").forEach(node=>{{const current=rows[state.active]?.id===node.dataset.timer&&!isComplete(node.dataset.timer)?Math.min(Date.now()-lastTick,MAX_GAP_MS):0;node.textContent=`Tempo: ${{Math.round((answer(node.dataset.timer).milliseconds+Math.max(0,current))/1000)}} s`;}}); }}
function updateProgress() {{ const done=rows.filter(row=>channels.every(channel=>Boolean(answer(row.id)[channel]?.trim())||Boolean(answer(row.id).not_found[channel]))).length;document.getElementById("progress").textContent=`${{done}}/${{rows.length}} concluídos`; }}
document.getElementById("export").addEventListener("click",()=>{{accrue();save();const output=[{_safe_json(list(OUTPUT_FIELDS))}];rows.forEach(row=>{{const value=answer(row.id);output.push([...sourceFields.map(field=>row[field]),...channels.map(channel=>value.not_found[channel]?"não encontrado":value[channel]||""),value.notes||"",displaySeconds(row.id)]);}});const csv="\\ufeff"+output.map(line=>line.map(escapeCsv).join(",")).join("\\r\\n");const blob=new Blob([csv],{{type:"text/csv;charset=utf-8"}});const url=URL.createObjectURL(blob);const link=document.createElement("a");link.href=url;link.download="gabarito-rotulado.csv";link.click();URL.revokeObjectURL(url);}});
render();
setInterval(()=>{{accrue();save();updateTimers();}},1000);
</script>
</body>
</html>
'''


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, help="CSV UTF-8 com os campos definidos na tarefa")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help=f"HTML de saída (padrão: {DEFAULT_OUTPUT})")
    args = parser.parse_args(argv)
    content = render(read_csv(args.csv))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(content, encoding="utf-8", newline="")
    print(f"HTML offline gerado: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
