import tomllib
from pathlib import Path


CONFIG = Path(__file__).resolve().parents[1] / "config"


def test_protocolos():
    with (CONFIG / "segmentos.toml").open("rb") as file:
        segmentos = tomllib.load(file)["segmentos"]
    with (CONFIG / "protocolos.toml").open("rb") as file:
        protocolos = tomllib.load(file)

    comuns = protocolos["sinais_comuns"]
    assert set(comuns) == {"whatsapp", "instagram", "analytics"}
    sinais_comuns = [sinal for sinais in comuns.values() for sinal in sinais]
    assert all(comuns.values())
    assert len(sinais_comuns) == len(set(sinais_comuns))

    cadastrados = protocolos["segmentos"]
    assert cadastrados
    assert cadastrados.keys() <= segmentos.keys()
    assert "industrias" not in cadastrados
    for chave, protocolo in cadastrados.items():
        assert protocolo["canais"], chave
        funcionalidades = protocolo["funcionalidades"]
        assert funcionalidades, chave
        ids = [item["id"] for item in funcionalidades]
        assert len(ids) == len(set(ids)), chave
        sinais_segmento = []
        for item in funcionalidades:
            assert item["hipotese"].strip(), (chave, item["id"])
            assert item["sinais"], (chave, item["id"])
            for sinal in item["sinais"]:
                if sinal.startswith("comum:"):
                    sinais_segmento.extend(comuns[sinal.removeprefix("comum:")])
                else:
                    assert sinal not in sinais_comuns, (chave, sinal)
                    sinais_segmento.append(sinal)
        assert len(sinais_segmento) == len(set(sinais_segmento)), chave
        for sinal in sinais_segmento + sinais_comuns:
            tipo, separador, padrao = sinal.partition(":")
            assert tipo.strip() and separador and padrao.strip(), (chave, sinal)
