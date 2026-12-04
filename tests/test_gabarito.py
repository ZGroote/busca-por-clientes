import importlib.util
from pathlib import Path


MODULE_PATH = Path(__file__).resolve().parents[1] / "scripts" / "piloto" / "gabarito.py"
SPEC = importlib.util.spec_from_file_location("gabarito", MODULE_PATH)
gabarito = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(gabarito)


def test_render_uses_only_allowed_csv_fields_and_encodes_search_links():
    fixture = '''id,nome_fantasia,razao_social,logradouro,numero,bairro,cep,segmento,resultado_automatico
fx-1,"Café ""Luz"" & Cia",Luz Ltda,Rua Um,12,Centro,13560-000,alimentação,SEGREDO_NAO_EXIBIR
fx-2,Mercado Teste,Mercado Teste Ltda,Rua Dois,4,Centro,13560-001,mercado,SEGREDO_NAO_EXIBIR
fx-3,Loja São Carlos,Loja SC Ltda,Rua Três,7,Vila,13560-002,varejo,SEGREDO_NAO_EXIBIR
'''
    rows = gabarito.read_csv_text(fixture)
    page = gabarito.render(rows)
    assert len(rows) == 3
    assert "SEGREDO_NAO_EXIBIR" not in page
    assert r'\"Luz\"' in page and r'\u0026' in page
    assert "https://www.google.com/search?q=Caf%C3%A9+%22Luz%22+%26+Cia+%22S%C3%A3o+Carlos%22" in page
    assert r"https://www.google.com/maps/search/?api=1\u0026query=Caf%C3%A9+%22Luz%22+%26+Cia+S%C3%A3o+Carlos" in page
    assert "site%3Ainstagram.com+%22Caf%C3%A9+%22Luz%22+%26+Cia%22" in page
    assert "localStorage" in page and "${done}/${rows.length} concluídos" in page
    assert "tempo_segundos" in page and "google_business" in page
    assert "MAX_GAP_MS = 15 * 60 * 1000" in page
    assert "Math.min(now-lastTick,MAX_GAP_MS)" in page
    assert 'a.addEventListener("click",()=>setActive(index))' in page
    assert "visibilitychange" not in page and "milliseconds" in page and "displaySeconds" in page


def test_rejects_duplicate_ids():
    fixture = "id,nome_fantasia,razao_social,logradouro,numero,bairro,cep,segmento\ndup,Exemplo,,,,,,\ndup,Exemplo 2,,,,,,\n"
    try:
        gabarito.read_csv_text(fixture)
    except ValueError as exc:
        assert "únicos" in str(exc)
    else:
        raise AssertionError("IDs duplicados deveriam ser rejeitados")
