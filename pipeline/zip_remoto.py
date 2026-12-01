"""Ler um zip que está num servidor sem baixar o arquivo inteiro.

O zip da ANATEL tem 1,07 GB e, num mês normal, só um dos arquivos de dentro
muda (o do ano corrente). O formato zip guarda no fim um índice com o nome, o
tamanho e o CRC de cada arquivo; o servidor aceita pedido por faixa de bytes
(`Accept-Ranges: bytes`). Juntando as duas coisas: lê-se o índice com alguns
KB, compara-se o CRC com o da última execução e baixa-se só o que mudou.

`ArquivoHttp` é um arquivo "de mentira", com `seek` e `read`, que o `zipfile`
da biblioteca padrão usa sem saber que está falando com a rede. Cada leitura
vira um pedido `Range`, com um buffer de leitura antecipada para não fazer um
pedido por bloco de 64 KB.

Se o servidor deixar de responder 206 (resposta parcial), a classe para com
erro em vez de fingir: um 200 com o arquivo inteiro no meio de uma leitura por
faixa corromperia o zip em silêncio.
"""
from __future__ import annotations

import io
import time

import requests

BUFFER = 8 * 1024 * 1024  # 8 MB por pedido
TENTATIVAS = 5


class FaixaNaoSuportada(RuntimeError):
    """O servidor ignorou o cabeçalho Range."""


class ArquivoHttp(io.RawIOBase):
    def __init__(self, url: str, sessao: requests.Session | None = None, timeout: int = 60):
        self.url = url
        self.sessao = sessao or requests.Session()
        self.timeout = timeout
        cab = self._com_retentativa(lambda: self.sessao.head(url, allow_redirects=True, timeout=timeout))
        cab.raise_for_status()
        if cab.headers.get("Accept-Ranges", "").lower() != "bytes":
            raise FaixaNaoSuportada("servidor não anuncia Accept-Ranges: bytes")
        self.tamanho = int(cab.headers["Content-Length"])
        self.etag = cab.headers.get("ETag")
        self.last_modified = cab.headers.get("Last-Modified")
        self.pos = 0
        self._buf = b""
        self._buf_ini = 0
        self.bytes_baixados = 0
        self.pedidos = 0

    # -- interface de arquivo -------------------------------------------------
    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.pos

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        if whence == io.SEEK_SET:
            self.pos = offset
        elif whence == io.SEEK_CUR:
            self.pos += offset
        elif whence == io.SEEK_END:
            self.pos = self.tamanho + offset
        else:
            raise ValueError(whence)
        self.pos = max(0, min(self.pos, self.tamanho))
        return self.pos

    def read(self, n: int = -1) -> bytes:
        if n is None or n < 0:
            n = self.tamanho - self.pos
        n = min(n, self.tamanho - self.pos)
        if n <= 0:
            return b""
        fim_buf = self._buf_ini + len(self._buf)
        if not (self._buf_ini <= self.pos and self.pos + n <= fim_buf):
            self._carregar(self.pos, max(n, BUFFER))
        ini = self.pos - self._buf_ini
        dados = self._buf[ini : ini + n]
        self.pos += len(dados)
        return dados

    def readinto(self, b) -> int:  # usado por io.BufferedReader
        dados = self.read(len(b))
        b[: len(dados)] = dados
        return len(dados)

    # -- rede -------------------------------------------------------------------
    def _carregar(self, ini: int, tam: int) -> None:
        fim = min(ini + tam, self.tamanho) - 1

        def pedir():
            r = self.sessao.get(self.url, headers={"Range": f"bytes={ini}-{fim}"}, timeout=self.timeout)
            if r.status_code != 206:
                raise FaixaNaoSuportada(f"esperava 206, veio {r.status_code}")
            esperado = fim - ini + 1
            if len(r.content) != esperado:
                raise IOError(f"faixa incompleta: {len(r.content)} de {esperado} bytes")
            return r

        r = self._com_retentativa(pedir)
        self._buf = r.content
        self._buf_ini = ini
        self.bytes_baixados += len(r.content)
        self.pedidos += 1

    @staticmethod
    def _com_retentativa(fn):
        espera = 2.0
        for tentativa in range(1, TENTATIVAS + 1):
            try:
                return fn()
            except FaixaNaoSuportada:
                raise
            except (requests.RequestException, IOError):
                if tentativa == TENTATIVAS:
                    raise
                time.sleep(espera)
                espera *= 2
        raise AssertionError("inalcançável")
