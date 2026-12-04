"""Importação mensal do recorte CNPJ de São Carlos."""

import argparse
import csv
import ctypes
import gzip
import hashlib
import io
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import time
import uuid
import zlib
from collections import defaultdict
from contextlib import ExitStack, contextmanager, suppress
from datetime import UTC, date, datetime
from itertools import batched
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit
from unicodedata import normalize
from xml.etree import ElementTree

import psycopg
from psycopg.rows import tuple_row
from psycopg.types.json import Jsonb

from ics.fetch import FetchDeferred, FetchError, FetchRestartRequired, Fetcher, SourceSuspended
from ics.storage import StorageManager, _join_remote
from ics.temporal import load_config, pertence_ao_recorte


SOURCE = "receita_cnpj"
BASE_URL = "https://arquivos.receitafederal.gov.br/public.php/dav/files/YggdBLfdninEJX9/"
LAYOUT = "receita-30-7-7"
EXTRACTOR = "cnpj-v5"
# ADR-010: arquivo defeituoso na origem. Substituição explícita, só destes nomes deste mês, presa ao
# sha256 aprovado na pré-verificação. Sem regra genérica: outra anomalia para o backfill.
SUBSTITUICOES = {"2023-08": {
    "Estabelecimentos6.zip": ("Estabelecimentos6-RF0819000032530.zip", "6e05a9aaef5256db2c4531defc9e9cadc222dff6ad6c5bce911773a8fd16a55b"),
    "Estabelecimentos7.zip": ("Estabelecimentos7-RF0819000032530.zip", "deab45e1d69e96a7a509ac640857808996405ec75761f407596068f10c42d508"),
}}
EMAIL_DOMAINS_PATH = Path(__file__).resolve().parents[2] / "config" / "email_dominios_livres.txt"
PUBLIC_SUFFIX_LIST_PATH = EMAIL_DOMAINS_PATH.with_name("public_suffix_list.dat")
DOMAIN_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
ESTAB = tuple(f"Estabelecimentos{i}.zip" for i in range(10))
EMPRESAS = tuple(f"Empresas{i}.zip" for i in range(10))
SIMPLES = "Simples.zip"
FILES = ESTAB + EMPRESAS + (SIMPLES,)
BLOCK = 65536
BATCH = 200
DAV = "{DAV:}"
REMOVED = "[REMOVIDO]"
REDACTED_FIELDS = ("razao_social", "nome_fantasia", "complemento")
PHONE_WITH_AREA_CODE = r"(?:\+[0-9]{1,3} *)?\([0-9]{2}\) *[0-9]{5}[ .-]*[0-9]{4}"
PERSONAL_IN_NAME = re.compile(
    r"[\w.!#$%&'*+/=?^`{|}~-]+@[\w-]+(?:\.[\w-]+)*"
    # Um telefone com DDD entre parênteses não inclui o número da sala anterior.
    rf"|{PHONE_WITH_AREA_CODE}(?![0-9])"
    rf"|(?:\+ *)?(?:\( *)?[0-9](?:(?:(?! +{PHONE_WITH_AREA_CODE})[.\-/() +])*[0-9]){{10,}}\)?"
)


class ImportErrorCNPJ(RuntimeError):
    pass


class ZipError(ImportErrorCNPJ):
    pass


class DiscoCheio(ImportErrorCNPJ):
    pass


class UploadError(ImportErrorCNPJ):
    pass


class OriginalDivergente(ImportErrorCNPJ):
    pass


@contextmanager
def archive_original(month, name, size):
    """Recebe blocos pelo callable retornado e só promove o objeto após sucesso."""
    if (not re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", month)
            or not re.fullmatch(r"[A-Za-z0-9_-]+\.zip", name)
            or type(size) is not int or size < 0):
        raise ValueError("Mês, nome ou tamanho inválido para arquivamento")
    base = os.environ.get("ICS_ORIGINAIS_REMOTE", "crypt:receita/cnpj")
    final = _join_remote(base, month, name)
    staged = _join_remote(base, month, f".{name}.{uuid.uuid4().hex}.part")
    command = [os.environ.get("RCLONE_BIN", r"C:\ics\bin\rclone.exe"),
               "--config", os.environ.get("RCLONE_CONFIG", r"C:\ics\secrets\rclone.conf")]
    process = None
    written = 0

    with tempfile.TemporaryFile() as stderr:
        def abort():
            nonlocal process
            if process is None:
                return
            if process.poll() is None:
                with suppress(OSError):
                    process.kill()
            process.wait()
            with suppress(OSError):
                process.stdin.close()
            process = None
            with suppress(OSError):
                subprocess.run([*command, "deletefile", "--", staged],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        def failed(error):
            abort()
            stderr.seek(max(0, stderr.seek(0, os.SEEK_END) - 1200))
            tail = stderr.read().decode("utf-8", errors="replace").strip()
            return UploadError(tail[-300:] or type(error).__name__)

        def write(block):
            nonlocal process, written
            try:
                if process is None:
                    process = subprocess.Popen(
                        [*command, "rcat", "--size", str(size), "--", staged],
                        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=stderr,
                    )
                if written + len(block) > size:
                    raise ValueError("Original excede tamanho anunciado")
                process.stdin.write(block)
                written += len(block)
            except (OSError, ValueError) as error:
                raise failed(error) from None

        try:
            yield write
        except BaseException:
            abort()
            raise

        if process is not None:
            try:
                if written != size:
                    raise ValueError("Original incompleto")
                process.stdin.close()
                if process.wait():
                    raise subprocess.SubprocessError("rclone rcat")
                stat = subprocess.run(
                    [*command, "lsjson", "--stat", "--", staged], check=True,
                    stdout=subprocess.PIPE, stderr=stderr,
                )
                metadata = json.loads(stat.stdout)
                if not isinstance(metadata, dict) or metadata.get("Size") != size:
                    raise ValueError("Tamanho remoto divergente")
                subprocess.run(
                    [*command, "moveto", "--ignore-times", "--", staged, final], check=True,
                    stdout=subprocess.DEVNULL, stderr=stderr,
                )
            except (OSError, subprocess.SubprocessError, ValueError) as error:
                raise failed(error) from None
            except BaseException:
                abort()
                raise


class UploadAttempt:
    """Mede um envio opcional e isola suas falhas do fluxo da Receita."""

    def __init__(self, month, name, size, enabled):
        self.target = month, name, size
        self.enabled = enabled
        self.stack = ExitStack()
        self.writer = None
        self.started = None
        self.blocked = 0.0
        self.seconds = 0.0
        self.error = None
        self.ok = False

    def __enter__(self):
        return self

    def write(self, block):
        if not self.enabled or self.error is not None:
            return
        started = time.perf_counter()
        if self.started is None:
            self.started = started
        try:
            if self.writer is None:
                self.writer = self.stack.enter_context(archive_original(*self.target))
            self.writer(block)
        except (UploadError, OSError) as error:
            self.error = str(error) if isinstance(error, UploadError) else type(error).__name__
            self.stack.close()
        finally:
            self.blocked += time.perf_counter() - started

    def __exit__(self, *exc):
        if self.writer is None or self.error is not None:
            return
        started = time.perf_counter()
        try:
            self.stack.__exit__(*exc)
        except UploadError as error:
            self.error = str(error)
        else:
            self.ok = exc[0] is None
        finished = time.perf_counter()
        self.blocked += finished - started
        if self.ok:
            self.seconds = finished - self.started


class ZipInput:
    """Cursor com devolução de bytes lidos além do fim do membro."""

    def __init__(self, chunks):
        self.chunks = iter(chunks)
        self.pending = b""

    def block(self, size=BLOCK):
        while not self.pending:
            self.pending = next(self.chunks, None)
            if self.pending is None:
                self.pending = b""
                return b""
        head, self.pending = self.pending[:size], self.pending[size:]
        return head

    def take(self, size):
        value = bytearray()
        while len(value) < size:
            block = self.block(size - len(value))
            if not block:
                raise ZipError("ZIP truncado")
            value.extend(block)
        return bytes(value)

    def push(self, data):
        self.pending = data + self.pending

    def unpack(self, fmt):
        return struct.unpack(fmt, self.take(struct.calcsize(fmt)))


def zip64_values(extra, *values):
    if 0xFFFFFFFF not in values:
        return values
    offset = 0
    while offset + 4 <= len(extra):
        kind, size = struct.unpack_from("<HH", extra, offset)
        offset += 4
        if offset + size > len(extra):
            break
        if kind == 1:
            needed = values.count(0xFFFFFFFF) * 8
            if size < needed:
                break
            ext = iter(struct.unpack_from("<" + "Q" * (needed // 8), extra, offset))
            return tuple(next(ext) if value == 0xFFFFFFFF else value for value in values)
        offset += size
    raise ZipError("Campos ZIP64 incompletos")


class ZipMember:
    """Lê um ZIP de membro único, inclusive ZIP64 e descritores de dados."""

    def __init__(self, stream):
        self.source = ZipInput(stream)
        sig, _, flags, method, _, _, crc, csize, size, nlen, xlen = self.source.unpack("<4s5H3I2H")
        if sig != b"PK\x03\x04" or method not in (0, 8) or flags & ~0x080E:
            raise ZipError("Cabeçalho ou método ZIP não suportado")
        self.name = self.source.take(nlen)
        self.flags, self.method, self.expected_crc = flags, method, crc
        self.zip64 = 0xFFFFFFFF in (size, csize)
        extra = self.source.take(xlen)
        self.size, self.csize = zip64_values(extra, size, csize)
        self.header_size = 30 + nlen + xlen
        self.crc = self.read_size = self.read_csize = 0

    def _descriptor(self, data):
        fmt = "<IQQ" if self.zip64 else "<III"
        return struct.unpack(fmt, data)

    def _stored_unknown(self):
        # Em STORE sem tamanho local, o diretório central delimita o descritor.
        tail = b""
        descriptor_size = 20 if self.zip64 else 12
        keep = descriptor_size + 7
        while data := self.source.block():
            data = tail + data
            pos = data.find(b"PK\x01\x02", descriptor_size)
            while pos >= 0:
                start = pos - descriptor_size
                if start >= 4 and data[start - 4:start] == b"PK\x07\x08":
                    start -= 4
                prefix = data[:start]
                crc, csize, size = self._descriptor(data[pos - descriptor_size:pos])
                if (size == csize == self.read_size + len(prefix)
                        and crc == zlib.crc32(prefix, self.crc)):
                    self.source.push(data[start:])
                    self.read_csize += len(prefix)
                    if prefix:
                        yield prefix
                    return
                pos = data.find(b"PK\x01\x02", pos + 1)
            ready = max(0, len(data) - keep)
            if ready:
                self.read_csize += ready
                yield data[:ready]
            tail = data[ready:]
        raise ZipError("ZIP STORE sem descritor válido")

    def _payload(self):
        descriptor = bool(self.flags & 8)
        bound = self.csize if self.csize or not descriptor else None
        if self.method == 0:
            if bound is None:
                yield from self._stored_unknown()
            else:
                while self.read_csize < bound:
                    block = self.source.take(min(BLOCK, bound - self.read_csize))
                    self.read_csize += len(block)
                    yield block
            return

        decoder = zlib.decompressobj(-15)
        pending = b""
        while not decoder.eof:
            if not pending:
                remaining = BLOCK if bound is None else min(BLOCK, bound - self.read_csize)
                pending = self.source.block(remaining) if remaining else b""
                if not pending:
                    raise ZipError("Deflate ZIP truncado")
            try:
                plain = decoder.decompress(pending, BLOCK)
            except zlib.error as error:
                raise ZipError("Deflate ZIP inválido") from error
            rest = decoder.unused_data if decoder.eof else decoder.unconsumed_tail
            self.read_csize += len(pending) - len(rest)
            pending = rest
            if plain:
                yield plain
        if bound is not None and self.read_csize != bound:
            raise ZipError("Tamanho compactado do ZIP divergente")
        self.source.push(pending)

    def blocks(self):
        for data in self._payload():
            self.crc = zlib.crc32(data, self.crc)
            self.read_size += len(data)
            yield data
        expected = (self.crc, self.read_csize, self.read_size)
        center_offset = self.header_size + self.read_csize
        if self.flags & 8:
            # A assinatura do descritor é opcional (e pode coincidir com o CRC).
            length = 20 if self.zip64 else 12
            data = self.source.take(length)
            if self._descriptor(data) != expected:
                if data[:4] != b"PK\x07\x08" or self._descriptor(data[4:] + self.source.take(4)) != expected:
                    raise ZipError("CRC ou tamanho do descritor ZIP divergente")
                length += 4
            center_offset += length
        elif (self.expected_crc, self.csize, self.size) != expected:
            raise ZipError("CRC ou tamanho do ZIP divergente")
        self._directory(expected, center_offset)

    def _directory(self, expected, center_offset):
        sig, _, _, flags, method, _, _, crc, csize, size, nlen, xlen, clen, disk, _, _, offset = (
            self.source.unpack("<4s6H3I5H2I")
        )
        if sig != b"PK\x01\x02" or disk != 0 or (flags, method) != (self.flags, self.method):
            raise ZipError("ZIP deve conter exatamente um membro compatível")
        name = self.source.take(nlen)
        size, csize, offset = zip64_values(self.source.take(xlen), size, csize, offset)
        if name != self.name or offset != 0 or (crc, csize, size) != expected:
            raise ZipError("Diretório central ZIP divergente")
        self.source.take(clen)
        center_size = 46 + nlen + xlen + clen
        marker = self.source.take(4)
        if marker == b"PK\x06\x06":
            length, _, _, disk, cd_disk, local, total, cd_size, cd_offset = self.source.unpack("<Q2H2I4Q")
            if (length < 44 or (disk, cd_disk, local, total, cd_size, cd_offset)
                    != (0, 0, 1, 1, center_size, center_offset)):
                raise ZipError("Diretório final ZIP64 divergente")
            remaining = length - 44
            while remaining:
                step = min(remaining, BLOCK)
                self.source.take(step)
                remaining -= step
            if self.source.unpack("<4sIQI") != (b"PK\x06\x07", 0, center_offset + center_size, 1):
                raise ZipError("Localizador ZIP64 inválido")
            marker = self.source.take(4)
        disk, cd_disk, local, total, cd_size, cd_offset, comment = self.source.unpack("<4H2IH")
        if (marker != b"PK\x05\x06" or disk or cd_disk or local != 1 or total != 1
                or cd_size not in (center_size, 0xFFFFFFFF)
                or cd_offset not in (center_offset, 0xFFFFFFFF)):
            raise ZipError("ZIP deve terminar com exatamente um membro")
        self.source.take(comment)
        if self.source.block():
            raise ZipError("Dados após o fim do ZIP")


class CsvInput(io.RawIOBase):
    def __init__(self, chunks):
        self.source = ZipInput(chunks)

    def readable(self):
        return True

    def readinto(self, target):
        data = self.source.block(len(target)).replace(b"\x00", b"")
        while not data:
            block = self.source.block(len(target))
            if not block:
                return 0
            data = block.replace(b"\x00", b"")
        target[:len(data)] = data
        return len(data)


@contextmanager
def atomic_file(path):
    temp = tempfile.NamedTemporaryFile(dir=path.parent, prefix=f".{path.name}.", delete=False)
    name = Path(temp.name)
    try:
        with temp:
            yield temp
        name.replace(path)
    finally:
        name.unlink(missing_ok=True)


def json_bytes(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def save_json(path, value):
    with atomic_file(path) as file:
        file.write(json_bytes(value) + b"\n")


def file_sha256(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def wait_for_release(error, sleep):
    sleep(max(0, (error.ready_at - datetime.now(UTC)).total_seconds()))


def listing(fetcher, url, sleep):
    while True:
        try:
            reply = fetcher.fetch(SOURCE, url, method="PROPFIND")
            break
        except FetchDeferred as error:
            wait_for_release(error, sleep)
    if reply.status != 207:
        raise ImportErrorCNPJ(f"PROPFIND retornou HTTP {reply.status}")
    try:
        tree = ElementTree.fromstring(reply.body_bytes)
    except ElementTree.ParseError as error:
        raise ImportErrorCNPJ("Listagem WebDAV inválida") from error
    entries = {}
    for response in tree.findall(f"{DAV}response"):
        if response.find(f".//{DAV}resourcetype/{DAV}collection") is not None:
            continue
        href = response.findtext(f"{DAV}href") or ""
        path = unquote(urlsplit(href).path)
        if not path or path.endswith("/"):
            continue
        name = path.rsplit("/", 1)[-1]
        if name in (".", "..") or any(character in name for character in ("/", "\\", "\x00")):
            raise ImportErrorCNPJ("Nome de arquivo inválido na listagem WebDAV")
        properties = {}
        for propstat in response.findall(f"{DAV}propstat"):
            status = propstat.findtext(f"{DAV}status", "")
            if status and "200" not in status.split()[1:2]:
                continue
            for prop in propstat.findall(f"{DAV}prop/*"):
                properties[prop.tag] = prop.text
        length = properties.get(f"{DAV}getcontentlength") or ""
        modified = properties.get(f"{DAV}getlastmodified")
        if not re.fullmatch(r"[0-9]{1,19}", length) or not modified:
            raise ImportErrorCNPJ("Listagem com tamanho ou Last-Modified ausente/inválido")
        entry = {"nome": name, "url": url + quote(name), "bytes": int(length), "last_modified": modified}
        if name in entries and entries[name] != entry:
            raise ImportErrorCNPJ("Listagem WebDAV contém entradas conflitantes")
        entries[name] = entry
    missing = [name for name in FILES if name not in entries]
    if missing:
        raise ImportErrorCNPJ("Arquivos obrigatórios ausentes: " + ", ".join(missing))
    return entries, len(reply.body_bytes)


def extraction_date(name, month):
    found = re.search(rb"(?:^|[.])D([0-9])([0-9]{2})([0-9]{2})(?:[.]|$)", name)
    if not found:
        raise ZipError("Nome do membro ZIP sem data de extração")
    digit, mon, day = map(int, found.groups())
    expected = int(month[:4])
    base = expected // 10 * 10 + digit
    year = min((base - 10, base, base + 10), key=lambda value: abs(value - expected))
    try:
        reference = date(year, mon, day).isoformat()
    except ValueError as error:
        raise ZipError("Data de extração ZIP inválida") from error
    if reference[:7] != month:
        raise ZipError(f"Mês da data de extração {reference} diverge de {month}")
    return reference


def natural_person(natureza):
    return natureza == "2135" or re.fullmatch(r"4[0-9]{3}", natureza) is not None


def idna_domain(domain):
    domain = normalize("NFC", domain.lower())
    labels = domain.split(".")
    normalized = []
    for label in labels:
        ascii_label = label.encode("idna").decode("ascii")
        if not DOMAIN_LABEL.fullmatch(ascii_label):
            raise ValueError("Rótulo de domínio inválido")
        if ascii_label.startswith("xn--"):
            ascii_label.encode("ascii").decode("idna")
        normalized.append(ascii_label)
    result = ".".join(normalized)
    if len(result) > 253:
        raise ValueError("Domínio muito longo")
    return result


def load_public_suffixes():
    rules = set()
    try:
        for line in PUBLIC_SUFFIX_LIST_PATH.read_text(encoding="utf-8").splitlines():
            rule = line.partition("//")[0].strip()
            if rule:
                prefix = "*." if rule.startswith("*.") else "!" if rule.startswith("!") else ""
                domain = idna_domain(rule[len(prefix):])
                if prefix == "!" and "." not in domain:
                    raise ValueError("Exceção do PSL sem domínio pai")
                rules.add(prefix + domain)
        if not rules:
            raise ValueError("PSL vazio")
    except (OSError, ValueError) as error:
        raise ImportErrorCNPJ("Lista public_suffix_list.dat indisponível ou inválida") from error
    return rules


def registrable_domain(domain, suffix_rules):
    labels = domain.split(".")
    suffix_size = 1
    for index in range(len(labels)):
        suffix = ".".join(labels[index:])
        if "!" + suffix in suffix_rules:
            suffix_size = len(labels) - index - 1
            break
        wildcard = index + 1 < len(labels) and "*." + ".".join(labels[index + 1:]) in suffix_rules
        if suffix in suffix_rules or wildcard:
            suffix_size = max(suffix_size, len(labels) - index)
    if len(labels) > suffix_size:
        return ".".join(labels[-suffix_size - 1:])


def load_free_email_domains():
    try:
        lines = EMAIL_DOMAINS_PATH.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError) as error:
        raise ImportErrorCNPJ("Lista email_dominios_livres.txt indisponível") from error
    domains = {domain for line in lines if (domain := line.partition("#")[0].strip().lower())}
    try:
        if not domains or any("." not in domain for domain in domains):
            raise ValueError("Lista de provedores inválida")
        return {idna_domain(domain) for domain in domains}
    except ValueError as error:
        raise ImportErrorCNPJ("Lista email_dominios_livres.txt vazia ou inválida") from error


def sanitize_email(value, email_policy, *, raw=False):
    value = value.strip()
    if not value:
        return "@" if raw else ""
    if not raw and value in ("@", "@-", "@*"):
        return value
    _, separator, domain = value.rpartition("@")
    if not separator:
        return "@-"
    free_domains, suffix_rules = email_policy
    try:
        domain = idna_domain(domain.strip().removesuffix("."))
    except ValueError:
        return "@-"
    tld = domain.rsplit(".", 1)[-1]
    if (not (tld.startswith("xn--") or re.fullmatch(r"[a-z]{2,24}", tld))
            or re.search(r"[0-9]{11,}", domain)):
        return "@-"
    domain = registrable_domain(domain, suffix_rules)
    if domain is None:
        return "@-"
    suffix = domain
    while suffix:
        if suffix in free_domains:
            return "@-"
        suffix = suffix.partition(".")[2]
    return "@" + domain


def minimize(row, establishments, company, removals=None, *, email_policy=None, raw_email=False):
    if establishments:
        row[21:27] = [""] * 6
        row[27] = sanitize_email(row[27], email_policy, raw=raw_email)
    elif company:
        row[3:5] = ["", ""]
    fields = ((4, "nome_fantasia"), (16, "complemento")) if establishments else (
        ((1, "razao_social"),) if company else ()
    )
    for index, attribute in fields:
        row[index], removed = PERSONAL_IN_NAME.subn(REMOVED, row[index])
        if removed and removals is not None:
            removals[attribute] += 1


def in_scope(row, establishments, known, basics):
    if establishments:
        return pertence_ao_recorte(row[20], "".join(row[:3]), known)
    return row[0] in basics


def filter_zip(fetcher, entry, target, month, known, basics, traffic, *,
               email_policy, archive=False, send=True):
    name = entry["nome"]
    establishments, company = name in ESTAB, name in EMPRESAS
    columns = 30 if establishments else 7
    removals = dict.fromkeys(REDACTED_FIELDS, 0)

    # O original arquivado leva o nome do arquivo realmente baixado.
    upload = UploadAttempt(month, entry.get("arquivo_origem", name), entry["bytes"], archive and send)

    def counted(stream):
        for block in stream:
            traffic[0] += len(block)
            upload.write(block)
            yield block

    with upload, fetcher.fetch_stream(SOURCE, entry["url"]) as stream:
        member = ZipMember(counted(stream))
        extracted = extraction_date(member.name, month)
        with atomic_file(target) as raw:
            with gzip.GzipFile(fileobj=raw, filename="", mode="wb", mtime=0) as compressed, \
                    io.TextIOWrapper(compressed, encoding="latin-1", newline="") as output, \
                    io.TextIOWrapper(io.BufferedReader(CsvInput(member.blocks())),
                                     encoding="latin-1", newline="") as source:
                writer = csv.writer(output, delimiter=";", quoting=csv.QUOTE_ALL)
                read = kept = 0
                try:
                    for row in csv.reader(source, delimiter=";", strict=True):
                        read += 1
                        if len(row) != columns:
                            raise ImportErrorCNPJ(f"{name}: linha {read} possui {len(row)} colunas, esperado {columns}")
                        if in_scope(row, establishments, known, basics):
                            minimize(row, establishments, company, removals,
                                     email_policy=email_policy, raw_email=True)
                            writer.writerow(row)
                            kept += 1
                except csv.Error as error:
                    raise ImportErrorCNPJ(f"{name}: CSV inválido após {read} linhas") from error
            if stream.size != entry["bytes"] or not stream.sha256:
                raise ImportErrorCNPJ(f"{name}: tamanho do stream diverge da listagem WebDAV")
            if "sha256_aprovado" in entry and stream.sha256 != entry["sha256_aprovado"]:
                raise ImportErrorCNPJ(f"{name}: substituto diverge do sha256 aprovado (ADR-010)")
    return {**entry, "sha256": stream.sha256, "linhas_lidas": read,
            "linhas_mantidas": kept, "data_membro": extracted, "remocoes": removals,
            "arquivado": True if upload.ok else ("pendente" if archive else False),
            "erro_envio": upload.error, "segundos_envio": upload.seconds,
            "segundos_bloqueado_envio": upload.blocked}


def recorte_rows(artifact, *, replay_name=None, email_policy=None):
    source = io.BytesIO(artifact) if isinstance(artifact, bytes) else artifact
    with gzip.open(source, "rt", encoding="latin-1", newline="") as file:
        for row in csv.reader(file, delimiter=";", strict=True):
            if replay_name is not None:
                minimize(row, replay_name in ESTAB, replay_name in EMPRESAS, email_policy=email_policy)
            yield row


def set_fingerprint(values):
    digest = hashlib.sha256()
    for value in sorted(values):
        digest.update(value.encode("utf-8") + b"\n")
    return digest.hexdigest()


def check_disk(storage):
    if storage.should_pause():
        raise DiscoCheio("Pausa por limite de armazenamento local")


def note_upload_error(month, name, error):
    print(f"{month} {name} envio pendente: {' '.join(error.splitlines())}", file=sys.stderr, flush=True)


def report_file(report, meta, started, *, downloaded=False):
    for attribute, count in meta["remocoes"].items():
        report["remocoes"][attribute] += count
    report["arquivos"].append({key: meta[key] for key in (
        "nome", "linhas_lidas", "linhas_mantidas", "bytes", "sha256",
    )})
    if meta.get("arquivado") is True:
        report["originais_arquivados"] += 1
        report["originais_bytes"] += meta["bytes"]
        if downloaded:
            report["bytes_enviados"] += meta["bytes"]
            report["segundos_envio"] += meta.get("segundos_envio", 0)
            report["segundos_bloqueado_envio"] += meta.get("segundos_bloqueado_envio", 0)
    elif meta.get("arquivado") == "pendente":
        report["arquivos_pendentes"].append(meta["nome"])
        if meta.get("erro_envio"):
            report["erros_envio"][meta["nome"]] = meta["erro_envio"]
            if downloaded:
                note_upload_error(report["mes"], meta["nome"], meta["erro_envio"])
    print(f"{report['mes']} {meta['nome']} lidas={meta['linhas_lidas']} mantidas={meta['linhas_mantidas']} "
          f"segundos={time.perf_counter() - started:.3f}", file=sys.stderr, flush=True)


def download_cache(fetcher, storage, entries, folder, month, known, sleep, traffic, report, *,
                   email_policy, archive=False):
    listing_key = hashlib.sha256(json_bytes(entries)).hexdigest()
    known_key = set_fingerprint(known)
    # Depois de listing_key: os demais recortes do mês continuam válidos no cache.
    for name, (source, digest) in SUBSTITUICOES.get(report["mes"], {}).items():
        if source not in entries:
            raise ImportErrorCNPJ(f"{name}: substituto {source} ausente da listagem")
        entries[name] = {**entries[source], "nome": name, "arquivo_origem": source, "sha256_aprovado": digest}
        report.setdefault("substituicoes", {})[name] = source
    email_domains_key = [set_fingerprint(rules) for rules in email_policy]
    basics = set()
    selected = {}
    for name in FILES:
        started = time.perf_counter()
        target = folder / f"{Path(name).stem}.csv.gz"
        marker = folder / f"{Path(name).stem}.json"
        # shortcut: mude a versão do recorte em EXTRACTOR se a sanitização mudar.
        context = {"listagem": listing_key, "conhecidos": known_key, "extrator": EXTRACTOR}
        if name in ESTAB:
            context["dominios_livres"] = email_domains_key
        if name == EMPRESAS[0]:
            basics_key = set_fingerprint(basics)
        if name not in ESTAB:
            context["basicos"] = basics_key
        try:
            cached = json.loads(marker.read_bytes())
            if (cached["contexto"] != context
                    or cached["data_membro"][:7] != month
                    or cached["recorte_sha256"] != file_sha256(target)
                    or (archive and cached.get("arquivado") not in (True, "pendente"))):
                cached = None
        except (OSError, ValueError, KeyError, TypeError):
            cached = None
        downloaded = cached is None
        if downloaded:
            restarts = 0
            while True:
                check_disk(storage)
                try:
                    metadata = filter_zip(fetcher, entries[name], target, month, known, basics, traffic,
                                          email_policy=email_policy, archive=archive, send=restarts < 2)
                    break
                except FetchDeferred as error:
                    wait_for_release(error, sleep)
                except SourceSuspended:
                    raise
                except (FetchError, ImportErrorCNPJ, OSError) as error:
                    if restarts == 2 or (not archive and not isinstance(error, FetchRestartRequired)):
                        raise
                    restarts += 1
            cached = {**metadata, "contexto": context, "recorte_sha256": file_sha256(target)}
            save_json(marker, cached)
        selected[name] = (target, cached)
        report_file(report, cached, started, downloaded=downloaded)
        if name in ESTAB:
            basics.update(row[0] for row in recorte_rows(target))
    return selected, basics


def replay_recortes(storage, folder, month, report, email_policy):
    hashes = storage.objects(f"receita/manifesto/{month}")
    if not hashes:
        raise ImportErrorCNPJ(f"{month}: manifesto nacional não encontrado no armazenamento")
    manifest_hash = hashes[-1]
    get = getattr(storage, "get_local", storage.get)
    try:
        manifest = json.loads(get(manifest_hash))
        reference = date.fromisoformat(manifest["referencia"]).isoformat()
        entries = {entry["nome"]: entry for entry in manifest["arquivos"]}
    except (KeyError, OSError, TypeError, ValueError) as error:
        raise ImportErrorCNPJ(f"{month}: manifesto nacional indisponível ou inválido") from error
    if reference[:7] != month:
        raise ImportErrorCNPJ(f"{month}: referência do manifesto pertence a outro mês")

    selected = {}
    basics = set()
    for name in FILES:
        started = time.perf_counter()
        if name not in entries:
            raise ImportErrorCNPJ(f"{month}: manifesto sem {name}")
        entry = entries[name]
        digest = entry.get("recorte_sha256")
        marker = {}
        if not digest:
            try:
                path = folder / f"{Path(name).stem}.json"
                if not path.is_file():
                    path = folder / f"{name}.json"
                marker = json.loads(path.read_bytes())
                digest = marker["recorte_sha256"]
            except (OSError, ValueError, TypeError, KeyError) as error:
                raise ImportErrorCNPJ(f"{month}: hash do recorte de {name} ausente") from error
        if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
            raise ImportErrorCNPJ(f"{month}: hash do recorte de {name} inválido")
        if marker and entry.get("sha256") and marker.get("sha256") not in (None, entry["sha256"]):
            raise ImportErrorCNPJ(f"{month}: marcador de {name} diverge do manifesto")
        meta = {**marker, **entry, "recorte_sha256": digest, "arquivado": False}
        meta["bytes"] = entry.get("bytes", entry.get("tamanho"))
        meta["sha256"] = entry.get("sha256")
        removals = dict.fromkeys(REDACTED_FIELDS, 0)
        establishments, company = name in ESTAB, name in EMPRESAS
        try:
            artifact = get(digest)
            kept = 0
            for row in recorte_rows(artifact):
                if len(row) != (30 if establishments else 7):
                    raise ImportErrorCNPJ(f"{month}: layout inválido no recorte de {name}")
                minimize(row, establishments, company, removals, email_policy=email_policy)
                kept += 1
                if establishments:
                    basics.add(row[0])
        except (KeyError, OSError, EOFError, ValueError, csv.Error, zlib.error) as error:
            raise ImportErrorCNPJ(f"{month}: recorte de {name} indisponível ou com integridade inválida") from error
        previously = meta.get("remocoes", {})
        meta.update(remocoes={key: count + previously.get(key, 0) for key, count in removals.items()},
                    linhas_lidas=meta.get("linhas_lidas"), linhas_mantidas=kept)
        report_file(report, meta, started)
        selected[name] = artifact, meta
    return selected, basics, reference, manifest_hash


def shared_email_keys(selected, email_policy):
    seen = defaultdict(set)
    candidates = []
    for name in ESTAB:
        for row in recorte_rows(selected[name][0]):
            marker = sanitize_email(row[27], email_policy)
            if marker in ("", "@", "@-", "@*"):
                continue
            # Usar o domínio só para descobrir o site do próprio estabelecimento.
            basics = seen[marker]
            if len(basics) < 4:
                basics.add(row[0])
            candidates.append(("".join(row[:3]), marker))
    return {key for key, marker in candidates if len(seen[marker]) == 4}


def redact_email_recortes(selected, folder, report, email_policy, *, replay):
    companies = {
        row[0] for name in EMPRESAS for row in recorte_rows(selected[name][0])
        if re.fullmatch(r"[0-9]{4}", row[2]) and not natural_person(row[2])
    }
    if replay:
        shared = shared_email_keys(selected, email_policy)
    else:
        checkpoint = folder / ".redacao-email.json"
        context = hashlib.sha256(json_bytes([
            (meta["sha256"], meta["contexto"]) for _, meta in selected.values()
        ])).hexdigest()
        previous = json.loads(checkpoint.read_bytes()) if checkpoint.exists() else {}
        if previous.get("contexto") == context:
            shared = set(previous["compartilhados"])
        else:
            shared = shared_email_keys(selected, email_policy)
            # Persiste só os CNPJs classificados antes de substituir qualquer recorte.
            save_json(checkpoint, {"contexto": context, "compartilhados": sorted(shared)})

    counts = report["dominios_email"]
    for name in ESTAB:
        artifact, meta = selected[name]
        output = io.BytesIO()
        changed = False
        with gzip.GzipFile(fileobj=output, mode="wb", mtime=0) as compressed, \
                io.TextIOWrapper(compressed, encoding="latin-1", newline="") as file:
            writer = csv.writer(file, delimiter=";", quoting=csv.QUOTE_ALL)
            for row in recorte_rows(artifact):
                before = row[27]
                marker = sanitize_email(before, email_policy)
                if marker in ("", "@"):
                    bucket = "sem_email"
                elif row[0] not in companies:
                    marker, bucket = "@-", "pessoa_natural"
                elif marker == "@*" or (marker != "@-" and "".join(row[:3]) in shared):
                    marker, bucket = "@*", "compartilhados"
                else:
                    bucket = "descartados" if marker == "@-" else "mantidos"
                counts[bucket] += 1
                changed |= marker != before
                row[27] = marker
                writer.writerow(row)
        if changed:
            content = output.getvalue()
            if replay:
                selected[name] = (content, meta)
            else:
                with atomic_file(artifact) as file:
                    file.write(content)
                meta["recorte_sha256"] = hashlib.sha256(content).hexdigest()
                save_json(folder / f"{Path(name).stem}.json", meta)
        if not replay:
            for unfinished in folder.glob(f".{artifact.name}.*"):
                unfinished.unlink(missing_ok=True)


def source_date(value):
    if re.fullmatch(r"[0-9]{8}", value):
        try:
            parsed = date.fromisoformat(value)
            if parsed.year >= 1800:
                return parsed.isoformat()
        except ValueError:
            pass
    return None


def fact(entity, attribute, value, digest, *, effective=None, related=None, estado="confirmado",
         evidence_ref=None):
    missing = value is None or value == ""
    removed = (attribute in ("razao_social", "nome_fantasia") and not missing and REMOVED in value
               and not any(char.isalnum() for char in value.replace(REMOVED, "")))
    absence = "removido" if removed else "nao_informado" if missing and related is None else None
    return {"entity_id": entity, "atributo": attribute, "valor": None if missing or removed else value,
            "ausencia": absence, "estado": estado,
            "data_efetiva": effective, "relacao": related, "sha256": digest, "evidence_ref": evidence_ref}


def establishment_facts(row, entity, person, digest):
    fields = ("tipo_logradouro", "logradouro", "numero", "complemento", "bairro", "cep", "uf", "municipio")
    address = {key: value or None for key, value in zip(fields, row[13:21])}
    values = {
        "matriz_filial": row[3],
        "nome_fantasia": row[4],
        "motivo_situacao": row[7],
        "data_inicio_atividade": source_date(row[10]),
        "cnae_principal": row[11],
        "cnaes_secundarios": sorted({value.strip() for value in row[12].split(",") if value.strip()}),
        "endereco": address if any(address.values()) else None,
    }
    for attribute, value in values.items():
        yield fact(entity, attribute, value, digest)
    yield fact(entity, "situacao_cadastral", row[5], digest, effective=source_date(row[6]))
    yield fact(entity, "rel_pessoa_juridica", None, digest, related=person)
    if row[27]:
        email = row[27]
        if email == "@*":
            yield fact(entity, "dominio_email", "compartilhado", digest, estado="nao_aplicavel")
            return
        domain = None if email in ("@", "@-") else email[1:]
        observation = fact(entity, "dominio_email", domain, digest, estado="provavel")
        if email == "@-":
            observation["ausencia"] = "removido"
        yield observation


def company_facts(entity, company, simples, simples_digest):
    if company is not None:
        (name, nature, size), digest = company
        for attribute, value in (("razao_social", name), ("natureza_juridica", nature), ("porte", size),
                                 ("pessoa_natural_relacionada", natural_person(nature))):
            yield fact(entity, attribute, value, digest)

    for attribute, index in (("opcao_simples", 1), ("opcao_mei", 4)):
        option = simples[index] if simples is not None else ""
        flag = {"S": True, "N": False}.get(option)
        since = source_date(simples[index + 1]) if flag is not None else None
        until = source_date(simples[index + 2]) if flag is False else None
        # A exclusão continua sendo um fato booleano. A 0105 interpreta também a data de opção.
        interval = f"receita:opcao-desde:{since}" if since and until and since <= until else None
        yield fact(entity, attribute, flag, simples_digest, effective=since if flag else until,
                   evidence_ref=interval)


def entity_ids(cursor, kind, keys):
    cursor.execute(
        """INSERT INTO public.entity (tipo, chave_natural)
           SELECT %s, key FROM unnest(%s::text[]) AS keys(key)
           ON CONFLICT (tipo, chave_natural) DO NOTHING""",
        (kind, keys),
    )
    return dict(cursor.execute(
        """SELECT chave_natural, id FROM public.entity
           WHERE tipo = %s AND chave_natural = ANY(%s::text[])""",
        (kind, keys),
    ).fetchall())


def register_facts(cursor, facts, reference, run_id):
    return cursor.execute(
        """SELECT count(result.observation_id)
           FROM jsonb_to_recordset(%s::jsonb) AS f(
               entity_id bigint, atributo text, valor jsonb, ausencia text, estado text,
               data_efetiva date, relacao bigint, sha256 text, evidence_ref text
           )
           CROSS JOIN LATERAL public.registrar_observacao(
               f.entity_id, f.atributo, f.valor, %s, %s::date, %s, %s, %s,
               p_data_efetiva => f.data_efetiva, p_evidence_sha256 => f.sha256, p_evidence_ref => f.evidence_ref,
               p_valor_entity_id => f.relacao, p_ausencia => f.ausencia, p_estado => f.estado
           ) AS result""",
        (Jsonb(facts), SOURCE, reference, run_id, LAYOUT, EXTRACTOR),
    ).fetchone()[0]


def _prior_establishments(cursor, reference):
    previous = cursor.execute(
        """SELECT s.id, s.referencia, r.publicado_em FROM public.snapshot s
           JOIN public.ingestion_run r ON r.id = s.ingestion_run_id
           WHERE s.fonte = %s AND s.cobertura <> 'lacuna' AND r.estado = 'concluida'
             AND r.publicado_em IS NOT NULL AND s.referencia < %s
           ORDER BY s.referencia DESC, s.id DESC LIMIT 1""",
        (SOURCE, reference),
    ).fetchone()
    if not previous:
        return None, {}
    snapshot_id, prior_reference, published_at = previous
    rows = cursor.execute(
        """SELECT e.chave_natural, prior_status.valor
           FROM public.establishment_seen seen
           JOIN public.entity e ON e.id = seen.entity_id
           LEFT JOIN LATERAL (
               SELECT o.valor #>> '{}' AS valor
               FROM public.observation o
               JOIN public.ingestion_run origin ON origin.id = o.ingestion_run_id
               WHERE o.entity_id = e.id AND o.atributo = 'situacao_cadastral' AND o.fonte = %s
                 AND origin.estado = 'concluida' AND origin.publicado_em <= %s
               ORDER BY origin.publicado_em DESC, o.valido_desde_max DESC, o.id DESC
               LIMIT 1
           ) prior_status ON true
           WHERE seen.snapshot_id = %s AND e.tipo = 'estabelecimento_cadastral'""",
        (SOURCE, published_at, snapshot_id),
    ).fetchall()
    return prior_reference, {row[0]: row[1] for row in rows}


def stage_month(conn, cursor, run_id, reference, selected, basics, manifest_hash, report, email_policy):
    print(f"{report['mes']} carga de pessoas jurídicas", file=sys.stderr, flush=True)
    companies = {}
    for name in EMPRESAS:
        path, metadata = selected[name]
        for row in recorte_rows(path, replay_name=name):
            companies[row[0]] = ((row[1], row[2], row[5]), metadata["recorte_sha256"])
    simples_path, simples_meta = selected[SIMPLES]
    simples = {row[0]: row for row in recorte_rows(simples_path)}
    report["empresas_ausentes"] = len(basics - companies.keys())
    persons = {}
    for batch in batched(sorted(basics), BATCH):
        with conn.transaction():
            ids = entity_ids(cursor, "pessoa_juridica", list(batch))
            persons.update(ids)
            facts = [item for key, entity in ids.items()
                     for item in company_facts(entity, companies.get(key), simples.get(key),
                                               simples_meta["recorte_sha256"])]
            report["observacoes_novas"] += register_facts(cursor, facts, reference, run_id)

    print(f"{report['mes']} carga de estabelecimentos e presenças", file=sys.stderr, flush=True)
    def establishment_rows(state=None):
        # A Receita já publicou arquivos sobrepostos (2024-10: Estabelecimentos3 repete linhas do 4).
        # Linha idêntica conta uma vez e fica no relatório; mesma chave com conteúdo diferente segue falhando.
        state = state if state is not None else {"seen": {}}
        seen = state.setdefault("seen", {})
        state.setdefault("repetidas", 0)
        report["linhas_repetidas_identicas"] = 0
        for name in ESTAB:
            path, meta = selected[name]
            for row in recorte_rows(path, replay_name=name, email_policy=email_policy):
                key, content = "".join(row[:3]), hashlib.blake2b("\x1f".join(row).encode("utf-8"), digest_size=16).digest()
                if seen.get(key) == content:
                    state["repetidas"] += 1
                    report["linhas_repetidas_identicas"] = state["repetidas"]
                    continue
                if key in seen:
                    raise ImportErrorCNPJ(f"CNPJ repetido com conteúdo divergente em {name}")
                seen[key] = content
                yield row, meta["recorte_sha256"]

    scan = {"seen": {}}
    for _ in establishment_rows(scan):
        pass
    prior_reference, previous = _prior_establishments(cursor, reference)
    current_keys = scan["seen"].keys()
    missing_count = sum(key not in current_keys for key in previous)
    missing_closed_count = sum(status == "08" and key not in current_keys
                               for key, status in previous.items())
    previous_count = len(previous)
    missing_percent = missing_count * 100 / previous_count if previous_count else 0
    repeated_count = scan["repetidas"]
    reasons = {
        "snapshot_anterior": prior_reference.isoformat() if prior_reference else None,
        "linhas_repetidas_identicas": {"disparado": repeated_count > 0, "quantidade": repeated_count},
        "baixados_anteriores_ausentes": {"disparado": missing_closed_count > 0,
                                          "quantidade": missing_closed_count},
        "chaves_ausentes_acima_1_porcento": {
            "disparado": previous_count > 0 and missing_count * 100 > previous_count,
            "quantidade": missing_count, "total_anterior": previous_count,
            "percentual": round(missing_percent, 4),
        },
    }
    coverage = "parcial" if any(item["disparado"] for key, item in reasons.items()
                                 if key != "snapshot_anterior") else "completa"
    report["cobertura"] = coverage
    report["cobertura_motivos"] = reasons
    del scan, previous, current_keys

    snapshot, = cursor.execute(
        """INSERT INTO public.snapshot (fonte, referencia, layout_versao, manifesto_sha256,
                                        obtido_em, cobertura, ingestion_run_id)
           VALUES (%s, %s, %s, %s, clock_timestamp(), %s, %s) RETURNING id""",
        (SOURCE, reference, LAYOUT, manifest_hash, coverage, run_id),
    ).fetchone()

    rows = establishment_rows()
    for batch in batched(rows, BATCH):
        with conn.transaction():
            ids = entity_ids(cursor, "estabelecimento_cadastral", ["".join(row[:3]) for row, _ in batch])
            facts = []
            for row, digest in batch:
                facts.extend(establishment_facts(row, ids["".join(row[:3])], persons[row[0]], digest))
                if row[20] != "7079":
                    report["fora_do_territorio"] += 1
                    continue
                report["estabelecimentos_sao_carlos"] += 1
                bucket = {"02": "ativos", "08": "baixados"}.get(row[5], "outras_situacoes")
                report[bucket] += 1
            report["observacoes_novas"] += register_facts(cursor, facts, reference, run_id)
            cursor.execute("""INSERT INTO public.establishment_seen (entity_id, snapshot_id)
                            SELECT id, %s FROM unnest(%s::bigint[]) AS ids(id)""",
                         (snapshot, list(ids.values())))


def peak_memory():
    if os.name == "nt":
        class ProcessMemory(ctypes.Structure):
            _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong)] + [
                (name, ctypes.c_size_t) for name in (
                    "PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage", "QuotaPagedPoolUsage",
                    "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage",
                )
            ]

        stats = ProcessMemory()
        stats.cb = ctypes.sizeof(stats)
        get_memory = ctypes.windll.psapi.GetProcessMemoryInfo
        get_memory.argtypes = [ctypes.c_void_p, ctypes.POINTER(ProcessMemory), ctypes.c_ulong]
        if get_memory(ctypes.c_void_p(-1), ctypes.byref(stats), stats.cb):
            return stats.PeakWorkingSetSize
    else:
        import resource

        size = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return size if sys.platform == "darwin" else size * 1024
    return None


def empty_report(month):
    report = dict.fromkeys((
        "estabelecimentos_sao_carlos", "ativos", "baixados", "outras_situacoes", "fora_do_territorio",
        "empresas_ausentes", "observacoes_novas", "segundos", "bytes_trafegados", "hot_bytes",
        "originais_arquivados", "originais_bytes", "bytes_enviados", "segundos_envio",
        "segundos_bloqueado_envio",
    ), 0)
    return {**report, "mes": month, "referencia": None, "run_id": None,
            "cobertura": None, "cobertura_motivos": {},
            "status": "publicado", "arquivos": [], "pico_ram_bytes": peak_memory(),
            "remocoes": dict.fromkeys(REDACTED_FIELDS, 0), "banco_bytes": None,
            "dominios_email": dict.fromkeys(
                ("mantidos", "descartados", "sem_email", "pessoa_natural", "compartilhados"), 0),
            "upload_bytes_por_segundo": None, "arquivos_pendentes": [], "erros_envio": {}}


def store_recortes(storage, selected, entries, month, reference, *, archive=False):
    artifact_bytes = 0
    for path, _ in selected.values():
        body = path.read_bytes()
        storage.put(body, group=f"receita/sao-carlos/{month}", reproducible=True)
        artifact_bytes += len(body)
    files = []
    for name, entry in sorted(entries.items()):
        item = {**entry, "sha256": None}
        if name in selected:
            meta = selected[name][1]
            item.update({key: meta[key] for key in (
                "sha256", "recorte_sha256", "linhas_lidas", "linhas_mantidas", "remocoes",
            )})
            if archive:
                item["arquivo_cold"] = "ok" if meta["arquivado"] is True else "pendente"
        files.append(item)
    body = json_bytes({"mes": month, "referencia": reference, "arquivos": files})
    storage.put(body, group=f"receita/manifesto/{month}", reproducible=False)
    return hashlib.sha256(body).hexdigest(), artifact_bytes + len(body)


def enviar_pendente(fetcher, month, item, sleep):
    while True:
        upload = UploadAttempt(month, item.get("arquivo_origem", item["nome"]), item["bytes"], True)
        try:
            with upload, fetcher.fetch_stream(SOURCE, item["url"]) as stream:
                for block in stream:
                    upload.write(block)
                if not stream.sha256:
                    raise FetchError("Hash indisponível para o original")
                if stream.sha256 != item["sha256"]:
                    raise OriginalDivergente(item["nome"])
            return upload
        except FetchDeferred as error:
            wait_for_release(error, sleep)


def arquivar_pendentes(fetcher, storage, months, sleep):
    report = {"status": "concluido", "enviados": 0, "bytes_enviados": 0, "pendentes": 0,
              "divergentes": 0, "sem_manifesto": [], "erros_envio": {}}
    consecutive = 0
    for month in months:
        group = f"receita/manifesto/{month}"
        manifests = storage.objects(group)
        if not manifests:
            report["sem_manifesto"].append(month)
            continue
        manifest = json.loads(storage.get(manifests[-1]))
        changed = False
        try:
            for item in manifest["arquivos"]:
                if item.get("arquivo_cold") != "pendente":
                    continue
                try:
                    upload = enviar_pendente(fetcher, month, item, sleep)
                except OriginalDivergente:
                    item["arquivo_cold"] = "divergente"
                    report["divergentes"] += 1
                    changed = True
                    consecutive = 0
                    continue
                if upload.ok:
                    item["arquivo_cold"] = "ok"
                    report["enviados"] += 1
                    report["bytes_enviados"] += item["bytes"]
                    changed = True
                    consecutive = 0
                    continue
                error = upload.error or "EnvioIncompleto"
                report["erros_envio"][item["nome"]] = error
                note_upload_error(month, item["nome"], error)
                consecutive += 1
                if consecutive == 2:
                    report["status"] = "pausado"
                    break
        finally:
            if changed:
                storage.put(json_bytes(manifest), group=group, reproducible=False)
        report["pendentes"] += sum(item.get("arquivo_cold") == "pendente" for item in manifest["arquivos"])
        if report["status"] == "pausado":
            break
    return report


def import_month(conn, cursor, fetcher, storage, root, month, sleep, environment, *, replay=False, archive=False):
    started = time.perf_counter()
    report = empty_report(month)
    published = cursor.execute(
        """SELECT s.referencia, s.ingestion_run_id FROM public.snapshot s
           JOIN public.ingestion_run r ON r.id = s.ingestion_run_id
           WHERE s.fonte = %s AND s.cobertura <> 'lacuna' AND r.estado = 'concluida'
                 AND r.publicado_em IS NOT NULL
           ORDER BY s.referencia DESC LIMIT 1""",
        (SOURCE,),
    ).fetchone()
    if published:
        prior_month = published[0].isoformat()[:7]
        if month == prior_month:
            return {**report, "status": "ja_publicado", "referencia": published[0].isoformat(),
                    "run_id": published[1]}
        if month < prior_month:
            already = cursor.execute(
                """SELECT s.referencia, s.ingestion_run_id FROM public.snapshot s
                   JOIN public.ingestion_run r ON r.id = s.ingestion_run_id
                   WHERE s.fonte = %s AND s.cobertura <> 'lacuna' AND r.estado = 'concluida'
                     AND r.publicado_em IS NOT NULL AND to_char(s.referencia, 'YYYY-MM') = %s
                   ORDER BY s.referencia DESC LIMIT 1""",
                (SOURCE, month),
            ).fetchone()
            if already:
                return {**report, "status": "ja_publicado", "referencia": already[0].isoformat(),
                        "run_id": already[1]}
            raise ImportErrorCNPJ(f"{month}: já existe mês posterior publicado ({prior_month})")

    if storage is None:
        os.environ.setdefault("ICS_STORAGE_ROOT", str(Path(r"C:\ics\evidence") / environment))
        storage = StorageManager()
    folder = root / month
    folder.mkdir(parents=True, exist_ok=True)
    url = f"{BASE_URL}{month}/"
    with conn.transaction():
        load_config(conn)
        cursor.execute(
            """UPDATE public.ingestion_run SET estado = 'falhou', erro = 'Retomada do mês'
               WHERE fonte = %s AND url = %s AND estado = 'em_andamento'""",
            (SOURCE, url),
        )
        run_id, = cursor.execute(
            """INSERT INTO public.ingestion_run (fonte, url, metodo, versao_codigo, versao_schema)
               VALUES (%s, %s, %s, %s, %s) RETURNING id""",
            (SOURCE, url, "from-recorte" if replay else "PROPFIND+GET", EXTRACTOR, LAYOUT),
        ).fetchone()
    report["run_id"] = run_id
    traffic = [0]
    try:
        email_policy = load_free_email_domains(), load_public_suffixes()
        artifact_bytes = 0
        if replay:
            selected, basics, reference, manifest_hash = replay_recortes(storage, folder, month, report, email_policy)
            redact_email_recortes(selected, folder, report, email_policy, replay=True)
        else:
            entries, listing_bytes = listing(fetcher, url, sleep)
            traffic[0] += listing_bytes
            known = {key for key, in cursor.execute(
                """SELECT DISTINCT e.chave_natural
                   FROM public.establishment_seen seen
                   JOIN public.entity e ON e.id = seen.entity_id
                   JOIN public.snapshot s ON s.id = seen.snapshot_id
                   JOIN public.ingestion_run r ON r.id = s.ingestion_run_id
                   WHERE e.tipo = 'estabelecimento_cadastral' AND s.cobertura <> 'lacuna'
                     AND r.estado = 'concluida' AND r.publicado_em IS NOT NULL"""
            )}
            selected, basics = download_cache(fetcher, storage, entries, folder, month, known,
                                              sleep, traffic, report, email_policy=email_policy, archive=archive)
            reference = max(meta["data_membro"] for _, meta in selected.values())
            report["referencia"] = reference
            redact_email_recortes(selected, folder, report, email_policy, replay=False)
            check_disk(storage)
            print(f"{month} gravação de recortes e manifesto", file=sys.stderr, flush=True)
            manifest_hash, artifact_bytes = store_recortes(storage, selected, entries, month, reference,
                                                          archive=archive)
        report["referencia"] = reference
        check_disk(storage)
        stage_month(conn, cursor, run_id, reference, selected, basics, manifest_hash, report, email_policy)
        report["hot_bytes"] = storage.status()["hot_bytes"] if hasattr(storage, "status") else artifact_bytes
        cursor.execute("UPDATE public.ingestion_run SET bytes = %s, sha256_origem = %s WHERE id = %s",
                     (traffic[0], manifest_hash, run_id))
        print(f"{month} publicação do lote", file=sys.stderr, flush=True)
        with conn.transaction():
            cursor.execute("SELECT public.publicar_lote(%s)", (run_id,))
    except (Exception, KeyboardInterrupt) as error:
        cursor.execute("UPDATE public.ingestion_run SET estado = 'falhou', erro = %s, bytes = %s WHERE id = %s",
                     (type(error).__name__, traffic[0], run_id))
        if not isinstance(error, DiscoCheio):
            raise
        report.update(status="pausado", erro="DiscoCheio")
        print(f"{month} pausado por limite de armazenamento local", file=sys.stderr, flush=True)

    report.update(segundos=round(time.perf_counter() - started, 3),
                  bytes_trafegados=traffic[0], pico_ram_bytes=peak_memory())
    if not replay:
        report["banco_bytes"], = cursor.execute("SELECT pg_database_size(current_database())").fetchone()
        if report["segundos_envio"]:
            report["upload_bytes_por_segundo"] = report["bytes_enviados"] / report["segundos_envio"]
    save_json(folder / "relatorio.json", report)
    return report


def months_between(first, last):
    values = []
    for value in (first, last):
        if not re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", value) or value[:4] == "0000":
            raise ValueError("Use AAAA-MM")
        values.append(int(value[:4]) * 12 + int(value[5:]) - 1)
    start, end = values
    if start > end:
        raise ValueError("--desde deve ser anterior ou igual a --ate")
    for month in range(start, end + 1):
        year, index = divmod(month, 12)
        yield f"{year:04d}-{index + 1:02d}"


def app_connection(environment):
    directory = Path(os.environ.get("ICS_SECRETS_DIR", r"C:\ics\secrets"))
    keys = {"PGHOST": "host", "PGPORT": "port", "PGUSER": "user",
            "PGDATABASE": "dbname", "PGPASSWORD": "password"}
    options = {}
    for line in (directory / f".env.{environment}.app").read_text(encoding="utf-8-sig").splitlines():
        key, separator, value = line.partition("=")
        name = keys.get(key.strip())
        if separator and name is not None:
            if name in options:
                raise ImportErrorCNPJ("Chave duplicada no arquivo da role app")
            options[name] = value
    if options.keys() != set(keys.values()) or options["user"] != f"{environment}_app":
        raise ImportErrorCNPJ(f"Configuração da role {environment}_app inválida")
    try:
        return psycopg.connect(**options, autocommit=True, client_encoding="UTF8")
    except psycopg.Error:
        raise ImportErrorCNPJ("Falha de conexão com o banco da role app") from None


def main(argv=None, *, fetcher=None, storage=None, conn=None, workdir=None, sleep=time.sleep):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env", choices=("dev", "lab", "ops"), default="dev")
    parser.add_argument("--mes")
    parser.add_argument("--desde")
    parser.add_argument("--ate")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--from-recorte", action="store_true")
    modes.add_argument("--arquivar-originais", action="store_true")
    modes.add_argument("--arquivar-pendentes", action="store_true")
    args = parser.parse_args(argv)
    if args.mes is None and (args.desde is None or args.ate is None):
        parser.error("Use --mes ou --desde e --ate")
    if args.mes is not None and (args.desde is not None or args.ate is not None):
        parser.error("--mes não pode ser combinado com --desde ou --ate")
    try:
        months = tuple(months_between(args.mes or args.desde, args.mes or args.ate))
    except (ValueError, TypeError) as error:
        parser.error(str(error))
    root = Path(workdir) if workdir is not None else Path(r"C:\ics\state\import") / args.env
    if fetcher is None and not args.from_recorte:
        fetcher = Fetcher()

    reports = []
    with ExitStack() as resources:
        if conn is None:
            conn = resources.enter_context(app_connection(args.env))
        cursor = resources.enter_context(conn.cursor(row_factory=tuple_row))
        locked, = cursor.execute("SELECT pg_try_advisory_lock(hashtextextended(%s, 0))", (SOURCE,)).fetchone()
        if not locked:
            raise ImportErrorCNPJ("Já existe uma importação CNPJ em andamento neste banco")
        try:
            if args.arquivar_pendentes:
                if storage is None:
                    os.environ.setdefault("ICS_STORAGE_ROOT", str(Path(r"C:\ics\evidence") / args.env))
                    storage = StorageManager()
                report = arquivar_pendentes(fetcher, storage, months, sleep)
                print(json_bytes(report).decode("utf-8"))
                return report
            for month in months:
                report = import_month(conn, cursor, fetcher, storage, root, month, sleep, args.env,
                                      replay=args.from_recorte, archive=args.arquivar_originais)
                reports.append(report)
                print(json_bytes(report).decode("utf-8"))
                if report["status"] == "pausado":
                    break
        finally:
            cursor.execute("SELECT pg_advisory_unlock(hashtextextended(%s, 0))", (SOURCE,))
    if len(reports) == 1:
        return reports[0]
    return {"meses": reports, "status": reports[-1]["status"]}


if __name__ == "__main__":
    if main()["status"] == "pausado":
        raise SystemExit(1)
