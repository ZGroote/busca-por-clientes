"""Lista de supressão independente do banco de pesquisa."""

import argparse
import hashlib
import hmac
import re
import sqlite3
from contextlib import closing
from datetime import datetime, UTC
from pathlib import Path

from ics.site_verifier import registrable_domain


LISTA_PADRAO = Path(r"C:\ics\state\supressao.sqlite3")


def _normalizar(tipo, valor):
    valor = valor.strip()
    if tipo in {"cnpj", "raiz"}:
        return re.sub(r"[^A-Z0-9]", "", valor.upper())
    if tipo == "dominio":
        return registrable_domain(valor.lower().rstrip(".").encode("idna").decode("ascii"))
    if tipo == "email":
        return valor.lower()
    if tipo == "telefone":
        numero = re.sub(r"[^0-9]", "", valor)
        return numero[2:] if len(numero) in {12, 13} and numero.startswith("55") else numero
    raise ValueError("Tipo de chave de supressão inválido")


class Supressao:
    def __init__(self, caminho=LISTA_PADRAO,
                 segredo=Path(r"C:\ics\secrets\supressao-hmac.key")):
        self.caminho = Path(caminho)
        self.segredo = Path(segredo)

    def _segredo(self):
        segredo = self.segredo.read_bytes().strip()
        if not segredo:
            raise ValueError("Segredo de supressão indisponível")
        return segredo

    @staticmethod
    def _chave(segredo, tipo, valor):
        mensagem = f"{tipo}:{_normalizar(tipo, valor)}".encode("utf-8")
        return hmac.new(segredo, mensagem, hashlib.sha256).hexdigest()

    def inicializar(self):
        """Cria a lista vazia por ação explícita, sem ler nem criar o segredo."""
        with closing(sqlite3.connect(self.caminho)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS supressao (
                tipo TEXT NOT NULL, chave TEXT NOT NULL, escopo TEXT NOT NULL,
                data_pedido TEXT NOT NULL, referencia TEXT NOT NULL, aplicado_em TEXT NOT NULL
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS supressao_chave ON supressao(tipo, chave)")

    def registrar(self, *, tipo, valor, escopo, data_pedido, referencia):
        if escopo not in {"contato", "tudo"} or not _normalizar(tipo, valor):
            raise ValueError("Pedido de supressão inválido")
        chave = self._chave(self._segredo(), tipo, valor)
        self.inicializar()
        with closing(sqlite3.connect(self.caminho)) as db, db:
            db.execute("INSERT INTO supressao VALUES (?, ?, ?, ?, ?, ?)",
                       (tipo, chave, escopo, data_pedido, referencia, datetime.now(UTC).isoformat()))

    def suprimido(self, **chaves):
        """Retorna o escopo mais restritivo. Indisponibilidade bloqueia contatos."""
        try:
            if chaves.get("cnpj") and not chaves.get("raiz"):
                chaves["raiz"] = _normalizar("cnpj", chaves["cnpj"])[:8]
            segredo = self._segredo()
            uri = self.caminho.resolve().as_uri() + "?mode=ro"
            with closing(sqlite3.connect(uri, uri=True)) as db:
                # Valida a lista mesmo quando nenhuma chave foi fornecida.
                db.execute("SELECT chave FROM supressao LIMIT 0")
                contato = False
                for tipo, valor in chaves.items():
                    if not valor:
                        continue
                    chave = self._chave(segredo, tipo, valor)
                    escopos = {row[0] for row in db.execute(
                        "SELECT escopo FROM supressao WHERE tipo=? AND chave=?", (tipo, chave)
                    )}
                    if "tudo" in escopos:
                        return "tudo"
                    contato |= bool(escopos)
                return "contato" if contato else None
        except (OSError, sqlite3.Error, ValueError):
            return "contato"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    comandos = parser.add_subparsers(dest="comando", required=True)
    inicializar = comandos.add_parser("inicializar", help="Cria a lista, preservando os pedidos existentes")
    inicializar.add_argument("--lista", type=Path, default=LISTA_PADRAO)
    args = parser.parse_args(argv)
    Supressao(args.lista).inicializar()


if __name__ == "__main__":
    main()
