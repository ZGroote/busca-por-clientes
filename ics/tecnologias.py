"""Detecção determinística de tecnologias no HTML e nos cabeçalhos já coletados."""

from __future__ import annotations

import re
import tomllib
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

from ics.site_verifier import _EMAIL, _PHONE

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / "config" / "tecnologias.toml"
_HIDDEN = {"script", "style", "noscript", "template", "article"}
_DOMAIN_TOKEN = re.compile(r"(?i)\b(?:[a-z0-9-]+\.)+[a-z]{2,}(?:/[^\s]*)?")


class _Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.resources = []
        self.anchors = []
        self.scripts = []
        self.iframes = []
        self.generators = []
        self.metas = []
        self.text = []
        self.hidden = 0
        self.in_script = False

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        attrs = {str(key).lower(): value or "" for key, value in attrs}
        if tag in _HIDDEN:
            self.hidden += 1
        if tag == "script":
            self.in_script = True
        for attr in ("src", "href"):
            value = attrs.get(attr)
            if value and tag in {"script", "link", "iframe", "img"}:
                self.resources.append((tag, value))
        if tag == "a" and attrs.get("href"):
            self.anchors.append(attrs["href"])
        if tag == "iframe" and attrs.get("src"):
            self.iframes.append(attrs["src"])
        if tag == "meta":
            name = attrs.get("name", "").strip().lower()
            content = attrs.get("content", "")
            self.metas.append((name, content))
            if name == "generator" and content:
                self.generators.append(content)

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag == "script":
            self.in_script = False
        if tag in _HIDDEN and self.hidden:
            self.hidden -= 1

    def handle_data(self, data):
        if self.in_script:
            self.scripts.append(data)
        elif not self.hidden and data.strip():
            self.text.append(" ".join(data.split()))


def _rules(path):
    try:
        with Path(path).open("rb") as source:
            technologies = tomllib.load(source)["tecnologias"]
    except (OSError, KeyError, tomllib.TOMLDecodeError) as error:
        raise ValueError(f"Configuração de tecnologias ausente ou inválida: {path}") from error
    if not isinstance(technologies, dict):
        raise ValueError("tecnologias.toml deve conter a tabela [tecnologias]")
    list_keys = ("recursos", "ancoras", "scripts", "iframes", "meta", "meta_generator",
                 "cabecalhos", "fracas", "dominios", "dominios_ancora")
    for key, item in technologies.items():
        if (not isinstance(item, dict) or not isinstance(item.get("nome"), str)
                or not isinstance(item.get("categoria"), str)
                or any(not isinstance(item.get(name, []), list) for name in list_keys)):
            raise ValueError(f"Assinatura inválida para tecnologia: {key}")
    return technologies


def _pattern(patterns, value, *, insensitive=True):
    flags = re.IGNORECASE if insensitive else 0
    for pattern in patterns:
        match = re.search(pattern, value, flags)
        if match:
            return {"padrao": pattern, "trecho": match.group(0)[:200]}
    return None


def _host_match(value, domains):
    try:
        host = (urlsplit(value).hostname or "").rstrip(".").lower().encode("idna").decode("ascii")
    except (UnicodeError, ValueError):
        return None
    for domain in domains:
        expected = domain.rstrip(".").lower()
        if host == expected or host.endswith("." + expected):
            return {"padrao": f"host igual ou subdomínio de {expected}", "trecho": value[:200]}
    return None


def _resource_evidence(rule, page):
    for tag, value in page.resources:
        host = _host_match(value, rule.get("dominios", []))
        path = _pattern(rule.get("recursos", []), value)
        if host and (path or not rule.get("dominios_exigem_recurso", False)):
            evidence = {**host, **({"recurso": path["trecho"]} if path else {})}
            return {"tipo": f"{tag}_src_href", **evidence}
        if not rule.get("dominios") and path:
            return {"tipo": f"{tag}_src_href", **path}
    for value in page.anchors:
        evidence = _host_match(value, rule.get("dominios_ancora", []))
        if evidence:
            return {"tipo": "a_href", **evidence}
        evidence = _pattern(rule.get("ancoras", []), value)
        if evidence:
            return {"tipo": "a_href", **evidence}
    return None


def _strong_evidence(rule, page, header_text):
    evidence = _resource_evidence(rule, page)
    if evidence:
        return evidence
    for value in page.iframes:
        evidence = _pattern(rule.get("iframes", []), value,
                            insensitive=not rule.get("scripts_case_sensitive", False))
        if evidence:
            return {"tipo": "iframe_src", **evidence}
    for value in page.scripts:
        evidence = _pattern(rule.get("scripts", []), value,
                            insensitive=not rule.get("scripts_case_sensitive", False))
        if evidence:
            return {"tipo": "script", **evidence}
    for value in page.generators:
        evidence = _pattern(rule.get("meta_generator", []), value)
        if evidence:
            return {"tipo": "meta_generator", **evidence}
    for name, content in page.metas:
        evidence = _pattern(rule.get("meta", []), f"{name} {content}")
        if evidence:
            return {"tipo": "meta", **evidence}
    evidence = _pattern(rule.get("cabecalhos", []), header_text)
    return {"tipo": "cabecalho", **evidence} if evidence else None


def _weak_evidence(rule, visible_text, technology_id):
    text = _DOMAIN_TOKEN.sub(" ", visible_text)
    if technology_id in {"site_em_construcao", "dominio_estacionado"} and len(text.strip()) > 160:
        return None
    for pattern in rule.get("fracas", []):
        match = re.search(r"(?<!\w)(?:" + pattern + r")(?!\w)", text, re.IGNORECASE)
        if match:
            return {"tipo": "texto", "padrao": pattern, "trecho": match.group(0)[:200]}
    return None


def detectar_tecnologias(html: str, headers: dict[str, str], url: str, *, config_path=DEFAULT_CONFIG) -> dict:
    """Retorna a observação `site_tecnologias`; não faz requisições nem persiste dados."""
    if not isinstance(html, str) or not isinstance(headers, dict) or not isinstance(url, str):
        raise TypeError("html, headers e url devem ser str, dict e str")
    rules = _rules(config_path)
    normalized_headers = {str(key).lower(): str(value) for key, value in headers.items()}
    header_text = "\n".join(f"{key}: {value}" for key, value in normalized_headers.items())
    page = _Page()
    page.feed(html)
    visible_text = " ".join(page.text)
    detections = []

    for key, rule in rules.items():
        evidence = None
        state = "provavel"
        if rule.get("modo") == "https":
            if urlsplit(url).scheme.lower() == "https":
                evidence = {"tipo": "url", "padrao": "https://", "trecho": urlsplit(url).scheme}
                state = "confirmado"
        else:
            evidence = _strong_evidence(rule, page, header_text)
            if evidence is None:
                evidence = _weak_evidence(rule, visible_text, key)
                state = "provavel"
            else:
                state = "confirmado"
        if evidence:
            # ADR-012: o link wa.me carrega o telefone; evidência não guarda e-mail nem telefone.
            for field in ("trecho", "recurso"):
                if field in evidence:
                    evidence[field] = _PHONE.sub("[telefone removido]", _EMAIL.sub("[email removido]", evidence[field]))
            detections.append({"id": key, "nome": rule["nome"], "categoria": rule["categoria"],
                               "estado": state, "evidencia": evidence})

    observation_state = ("confirmado" if any(item["estado"] == "confirmado" for item in detections)
                         else "provavel" if detections else "nao_verificado")
    return {"site_tecnologias": {"estado": observation_state,
                                 "valor": {"url_candidata": url, "tecnologias": detections}}}
