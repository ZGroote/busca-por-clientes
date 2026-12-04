import tomllib

import pytest

from ics.tecnologias import DEFAULT_CONFIG, detectar_tecnologias


def _detectar(html, url="https://lojinha.example/", headers=None):
    return detectar_tecnologias(html, headers or {}, url)["site_tecnologias"]


@pytest.mark.parametrize(("technology", "html"), [
    ("wordpress", '<script src="/wp-content/themes/theme.js"></script>'),
    ("wordpress", '<meta name="generator" content="WordPress 6.8">'),
    ("wix", '<script src="https://static.wixstatic.com/site.js"></script>'),
    ("squarespace", '<script src="https://static1.squarespace.com/site.js"></script>'),
    ("shopify", '<script src="https://cdn.shopify.com/theme.js"></script>'),
    ("nuvemshop", '<script src="https://cdn.nuvemshop.com/site.js"></script>'),
    ("tray", '<script src="https://traycheckout.com.br/checkout.js"></script>'),
    ("loja_integrada", '<script src="https://cdn.awsli.com.br/site.js"></script>'),
    ("vtex", '<script src="https://vtexassets.com/site.js"></script>'),
    ("ifood", '<a href="https://www.ifood.com.br/delivery/">Peça</a>'),
    ("anota_ai", '<a href="https://anota.ai/loja">Cardápio</a>'),
    ("goomer", '<a href="https://goomer.app/loja">Cardápio</a>'),
    ("booksy", '<a href="https://booksy.com/br/agenda">Agende</a>'),
    ("trinks", '<a href="https://www.trinks.com/agenda">Agende</a>'),
    ("agendor", '<script src="https://agendor.com.br/widget.js"></script>'),
    ("simples_agenda", '<a href="https://simplesagenda.com.br/agenda">Agende</a>'),
    ("whatsapp", '<a href="https://wa.me/5516999990000">WhatsApp</a>'),
    ("chat", '<script src="https://client.crisp.chat/l.js"></script>'),
    ("ga4", '<script src="https://www.googletagmanager.com/gtag/js?id=G-ABC1234"></script>'),
    ("gtm", '<script src="https://www.googletagmanager.com/gtm.js?id=GTM-ABCDE"></script>'),
    ("meta_pixel", '<script src="https://connect.facebook.net/pt_BR/fbevents.js"></script>'),
    ("viewport_movel", '<meta name="viewport" content="width=device-width, initial-scale=1">'),
    ("dominio_estacionado", '<script src="https://www.parkingcrew.net/park.js"></script>'),
])
def test_strong_signatures_are_confirmed_with_pattern_and_excerpt(technology, html):
    observation = _detectar(html)
    matches = [item for item in observation["valor"]["tecnologias"] if item["id"] == technology]
    assert observation["estado"] == "confirmado"
    assert len(matches) == 1 and matches[0]["estado"] == "confirmado"
    assert matches[0]["evidencia"]["padrao"]
    assert matches[0]["evidencia"]["trecho"]
    assert observation["valor"]["url_candidata"] == "https://lojinha.example/"


@pytest.mark.parametrize(("text", "technology"), [
    ("Nuvemshop", "nuvemshop"),
    ("iFood", "ifood"),
    ("Anota AI", "anota_ai"),
    ("Goomer", "goomer"),
    ("Booksy", "booksy"),
    ("Trinks", "trinks"),
    ("Agendor", "agendor"),
    ("Simples Agenda", "simples_agenda"),
    ("WhatsApp", "whatsapp"),
    ("Google Analytics", "ga4"),
    ("Facebook Pixel", "meta_pixel"),
    ("Site em construção", "site_em_construcao"),
    ("This domain is for sale", "dominio_estacionado"),
])
def test_name_or_text_only_is_probable(text, technology):
    observation = _detectar(f"<p>{text}</p>", url="http://loja.example/")
    matches = [item for item in observation["valor"]["tecnologias"] if item["id"] == technology]
    assert matches and matches[0]["estado"] == "provavel"
    assert observation["estado"] == "provavel"
    assert matches[0]["evidencia"]["tipo"] == "texto"


def test_blog_mention_is_not_a_shopify_store_and_script_text_is_not_visible():
    html = "<article><p>Este artigo compara Shopify com outras plataformas.</p></article>"
    html += "<script>Shopify; WhatsApp; Google Analytics</script>"
    observation = _detectar(html, url="http://loja.example/")
    assert observation["valor"]["tecnologias"] == []
    assert observation["estado"] == "nao_verificado"


@pytest.mark.parametrize(("html", "technology"), [
    ("<p>Veja como o cdn.shopify.com funciona; fale em nuvemshop.com</p>", {"shopify", "nuvemshop"}),
    ('<div class="gtm-wrapper"></div>', {"gtm"}),
    ('<a href="https://kawa.me/x">Fale conosco</a>', {"whatsapp"}),
    ("<script>window.__RUNTIME__={}</script>", {"vtex"}),
    ("<p>We portray the best trays</p>", {"tray"}),
    ("<p>Em breve novidades no cardapio</p>", {"site_em_construcao"}),
])
def test_review_probe_false_positives_are_not_detected(html, technology):
    observation = _detectar(html, url="http://lojinha.example/")
    found = {item["id"] for item in observation["valor"]["tecnologias"]}
    assert found.isdisjoint(technology)


def test_cms_anchor_is_not_structural_but_booking_anchor_is():
    cms = _detectar('<a href="https://cdn.shopify.com/theme.js">Veja esta plataforma</a>', url="http://lojinha.example/")
    provider = _detectar('<a href="https://agenda.booksy.com/reservar">Agende</a>', url="http://lojinha.example/")
    assert "shopify" not in {item["id"] for item in cms["valor"]["tecnologias"]}
    assert "booksy" in {item["id"] for item in provider["valor"]["tecnologias"]}


def test_domain_matching_accepts_subdomains_and_rejects_suffix_spoof():
    valid = _detectar('<script src="https://assets.cdn.shopify.com/theme.js"></script>', url="http://loja.example/")
    spoof = _detectar('<script src="https://cdn.shopify.com.evil.example/theme.js"></script>', url="http://loja.example/")
    assert "shopify" in {item["id"] for item in valid["valor"]["tecnologias"]}
    assert "shopify" not in {item["id"] for item in spoof["valor"]["tecnologias"]}


def test_gtm_id_is_case_sensitive_and_limited_to_script_or_iframe():
    script = _detectar('<script>window.dataLayer.push("GTM-ABCDE")</script>', url="http://loja.example/")
    lower = _detectar('<script>window.dataLayer.push("gtm-abcde")</script>', url="http://loja.example/")
    iframe = _detectar('<iframe src="https://www.googletagmanager.com/ns.html?id=GTM-ABCDE"></iframe>', url="http://loja.example/")
    assert "gtm" in {item["id"] for item in script["valor"]["tecnologias"]}
    assert "gtm" not in {item["id"] for item in lower["valor"]["tecnologias"]}
    iframe_detection = next(item for item in iframe["valor"]["tecnologias"] if item["id"] == "gtm")
    assert iframe_detection["evidencia"]["tipo"] == "iframe_src"


def test_em_breve_alone_does_not_mean_site_under_construction():
    result = _detectar("<p>Em breve</p>", url="http://loja.example/")
    assert "site_em_construcao" not in {item["id"] for item in result["valor"]["tecnologias"]}


def test_html_comment_is_not_a_structural_signature():
    html = '<!-- <script src="https://cdn.shopify.com/theme.js"></script> -->'
    result = _detectar(html, url="http://loja.example/")
    assert "shopify" not in {item["id"] for item in result["valor"]["tecnologias"]}


def test_https_and_headers_are_evidence_without_network():
    observation = _detectar("<p>Loja</p>", headers={"X-Wix-Request-Id": "fixture-123"})
    detections = {item["id"]: item for item in observation["valor"]["tecnologias"]}
    assert detections["https"]["estado"] == "confirmado"
    assert detections["https"]["evidencia"]["tipo"] == "url"
    assert detections["wix"]["estado"] == "confirmado"
    assert detections["wix"]["evidencia"]["tipo"] == "cabecalho"


def test_catalog_covers_requested_signatures_and_missing_candidate_is_one_observation():
    with DEFAULT_CONFIG.open("rb") as source:
        configured = tomllib.load(source)["tecnologias"]
    assert set(configured) == {
        "wordpress", "wix", "squarespace", "shopify", "nuvemshop", "tray", "loja_integrada", "vtex",
        "ifood", "anota_ai", "goomer", "booksy", "trinks", "agendor", "simples_agenda", "whatsapp",
        "chat", "ga4", "gtm", "meta_pixel", "https", "viewport_movel", "site_em_construcao",
        "dominio_estacionado",
    }
    assert _detectar("<p>Sem sinal</p>", url="http://lojinha.example/")["valor"] == {
        "url_candidata": "http://lojinha.example/", "tecnologias": [],
    }


def test_invalid_headers_raise_without_io():
    with pytest.raises(TypeError):
        detectar_tecnologias("<p>fixture</p>", [], "https://example.org/")


def test_evidence_never_keeps_phone_or_email():
    html = '<a href="https://wa.me/5516999990000?text=oi+fulano@exemplo.com">fale</a>'
    evidence = _detectar(html)["valor"]["tecnologias"]
    whatsapp = next(item for item in evidence if item["id"] == "whatsapp")
    assert "999990000" not in str(evidence) and "fulano@" not in str(evidence)
    assert "wa.me" in whatsapp["evidencia"]["trecho"]
