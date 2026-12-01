"""Fonte → bronze.

Regras desta camada:

1. **Só baixa o que mudou.** O índice do zip traz o CRC de cada arquivo; se o
   CRC bate com o da última carga, o arquivo é pulado sem baixar um byte dele.
2. **Bronze é a fonte, só que em Parquet.** Toda coluna entra como texto, com
   os nomes em snake_case e três colunas de rastreio (`_arquivo`, `_crc`,
   `_carregado_em`). Conversão de tipo, vírgula decimal e limpeza são da
   camada seguinte (dbt), onde cada regra tem teste.
3. **Contrato de esquema.** O cabeçalho de cada arquivo tem que ser uma das
   versões conhecidas. A ANATEL já mudou o layout uma vez (2021 ganhou
   Velocidade, Tipo de Pessoa e Tipo de Produto); se mudar de novo, a carga
   para com `MudancaDeEsquema` em vez de publicar coluna trocada.
4. **Troca atômica.** Cada Parquet é escrito ao lado e só então substitui o
   antigo, e o manifesto só anda depois disso. Cair no meio deixa a bronze
   anterior intacta e a próxima execução refaz só o que faltou.
"""
from __future__ import annotations

import io
import json
import os
import shutil
import unicodedata
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import duckdb

from . import config
from .zip_remoto import ArquivoHttp


class MudancaDeEsquema(RuntimeError):
    pass


def snake(nome: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", nome.strip().lstrip("﻿"))
    sem_acento = "".join(c for c in sem_acento if not unicodedata.combining(c))
    return "_".join(sem_acento.lower().replace("/", " ").split())


# Versões de layout conhecidas, como a ANATEL publica (já em snake_case).
ESQUEMAS_ACESSOS = {
    "v1_2007_2020": [
        "ano", "mes", "grupo_economico", "empresa", "cnpj", "porte_da_prestadora", "uf",
        "municipio", "codigo_ibge_municipio", "faixa_de_velocidade", "tecnologia",
        "meio_de_acesso", "acessos",
    ],
    "v2_2021_em_diante": [
        "ano", "mes", "grupo_economico", "empresa", "cnpj", "porte_da_prestadora", "uf",
        "municipio", "codigo_ibge_municipio", "faixa_de_velocidade", "velocidade", "tecnologia",
        "meio_de_acesso", "tipo_de_pessoa", "tipo_de_produto", "acessos",
    ],
}
ESQUEMA_TOTAL = ["ano", "mes", "acessos"]
ESQUEMA_DENSIDADE = ["ano", "mes", "uf", "municipio", "codigo_ibge", "densidade", "nivel_geografico_densidade"]


@dataclass
class ResultadoIngestao:
    fonte_etag: str | None = None
    fonte_last_modified: str | None = None
    membros_vistos: int = 0
    membros_carregados: list[str] = field(default_factory=list)
    membros_pulados: list[str] = field(default_factory=list)
    linhas_bronze: dict[str, int] = field(default_factory=dict)
    bytes_baixados: int = 0
    tamanho_fonte: int = 0


def _ler_manifesto() -> dict:
    p = config.ESTADO / "manifesto.json"
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return {"membros": {}}


def _gravar_manifesto(m: dict) -> None:
    config.ESTADO.mkdir(parents=True, exist_ok=True)
    p = config.ESTADO / "manifesto.json"
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(m, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, p)


def _destino(nome: str) -> Path:
    if nome == config.MEMBRO_TOTAL:
        return config.BRONZE / "total_oficial.parquet"
    if nome == config.MEMBRO_DENSIDADE:
        return config.BRONZE / "densidade.parquet"
    return config.BRONZE / "acessos" / (Path(nome).stem.lower() + ".parquet")


def _esquema_esperado(nome: str, colunas: list[str]) -> str:
    if nome == config.MEMBRO_TOTAL:
        ok = colunas == ESQUEMA_TOTAL
        versao = "total"
    elif nome == config.MEMBRO_DENSIDADE:
        ok = colunas == ESQUEMA_DENSIDADE
        versao = "densidade"
    else:
        versao = next((v for v, cols in ESQUEMAS_ACESSOS.items() if cols == colunas), "")
        ok = bool(versao)
    if not ok:
        raise MudancaDeEsquema(f"{nome}: cabeçalho fora do contrato: {colunas}")
    return versao


def _csv_para_parquet(csv: Path, nome: str, crc: int, destino: Path) -> int:
    with csv.open("r", encoding="utf-8-sig") as f:
        colunas = [snake(c) for c in f.readline().rstrip("\r\n").split(";")]
    versao = _esquema_esperado(nome, colunas)

    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_suffix(".parquet.tmp")
    agora = datetime.now(timezone.utc).isoformat(timespec="seconds")
    con = duckdb.connect()
    try:
        con.execute("SET preserve_insertion_order = false")
        con.execute("SET enable_progress_bar = false")
        nomes = ", ".join(f"'{c}'" for c in colunas)
        con.execute(
            f"""
            COPY (
                SELECT *,
                       '{nome}'    AS _arquivo,
                       {crc}::UBIGINT AS _crc,
                       '{versao}'  AS _versao_esquema,
                       '{agora}'::TIMESTAMPTZ AS _carregado_em
                FROM read_csv(?, delim=';', header=true, all_varchar=true,
                              names=[{nomes}], quote='"', strict_mode=true)
            ) TO '{tmp.as_posix()}' (FORMAT parquet, COMPRESSION zstd, ROW_GROUP_SIZE 500000)
            """,  # noqa: S608 nome passa pelo regex do escopo e colunas == esquema fixo
            [str(csv)],
        )
        linhas = con.execute("SELECT count(*) FROM read_parquet(?)", [tmp.as_posix()]).fetchone()[0]
    finally:
        con.close()
    os.replace(tmp, destino)
    return int(linhas)


def _abrir_zip() -> tuple[zipfile.ZipFile, ArquivoHttp | None]:
    """Zip local (BL_ZIP_LOCAL, para desenvolvimento) ou remoto por faixa."""
    local = os.environ.get("BL_ZIP_LOCAL")
    if local:
        return zipfile.ZipFile(local), None
    remoto = ArquivoHttp(config.URL_FONTE)
    leitor = io.BufferedReader(remoto, buffer_size=1024 * 1024)
    return zipfile.ZipFile(leitor), remoto


def ingerir(forcar: bool = False) -> ResultadoIngestao:
    res = ResultadoIngestao()
    manifesto = _ler_manifesto()
    zf, remoto = _abrir_zip()
    if remoto:
        res.fonte_etag, res.fonte_last_modified, res.tamanho_fonte = remoto.etag, remoto.last_modified, remoto.tamanho

    config.TEMP.mkdir(parents=True, exist_ok=True)
    try:
        for info in zf.infolist():
            nome = info.filename
            if not config.membro_no_escopo(nome):
                continue
            res.membros_vistos += 1
            anterior = manifesto["membros"].get(nome)
            destino = _destino(nome)
            if not forcar and anterior and anterior["crc"] == info.CRC and destino.exists():
                res.membros_pulados.append(nome)
                res.linhas_bronze[nome] = anterior["linhas"]
                continue

            csv = config.TEMP / nome
            with zf.open(info) as origem, csv.open("wb") as saida:
                shutil.copyfileobj(origem, saida, length=4 * 1024 * 1024)
            try:
                linhas = _csv_para_parquet(csv, nome, info.CRC, destino)
            finally:
                csv.unlink(missing_ok=True)

            manifesto["membros"][nome] = {
                "crc": info.CRC,
                "tamanho": info.file_size,
                "linhas": linhas,
                "carregado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }
            _gravar_manifesto(manifesto)
            res.membros_carregados.append(nome)
            res.linhas_bronze[nome] = linhas
        # Arquivo que saiu da fonte (ou do escopo) sai da bronze: senão o
        # dado dele continuaria somando no gold sem existir mais na origem.
        vigentes = {_destino(i.filename) for i in zf.infolist() if config.membro_no_escopo(i.filename)}
        for velho in (config.BRONZE / "acessos").glob("*.parquet"):
            if velho not in vigentes:
                velho.unlink()
        for nome in [n for n in manifesto["membros"] if _destino(n) not in vigentes]:
            del manifesto["membros"][nome]
    finally:
        zf.close()

    manifesto["fonte"] = {"etag": res.fonte_etag, "last_modified": res.fonte_last_modified}
    _gravar_manifesto(manifesto)
    if remoto:
        res.bytes_baixados = remoto.bytes_baixados
    return res
