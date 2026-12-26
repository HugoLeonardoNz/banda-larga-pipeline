"""Gold → app.

Copia os marts para app/dados em Parquet. O app nunca abre o warehouse nem a
bronze: lê só estes arquivos, que somam poucos MB e vão para o git. Assim o
Streamlit Cloud sobe sem baixar 1 GB e sem DuckDB com 46 milhões de linhas.

A cópia é atômica por arquivo e a lista de marts é fixa: mart novo que o app
ainda não conhece não é publicado por engano, e mart que sumiu quebra aqui,
não na tela.
"""
from __future__ import annotations

import os

import duckdb

from . import config

MARTS = [
    "mart_brasil_mensal",
    "mart_meio_acesso_mensal",
    "mart_uf_mensal",
    "mart_municipios",
    "mart_concorrentes",
]


def publicar() -> dict:
    config.APP_DADOS.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(config.WAREHOUSE), read_only=True)
    linhas = {}
    try:
        for mart in MARTS:
            destino = config.APP_DADOS / f"{mart}.parquet"
            tmp = destino.with_suffix(".parquet.tmp")
            con.execute(f"COPY main.{mart} TO '{tmp.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
            os.replace(tmp, destino)
            linhas[mart] = con.execute(f"SELECT count(*) FROM main.{mart}").fetchone()[0]  # noqa: S608 mart vem da lista fixa MARTS
        ultima, acessos, dif = con.execute(
            "SELECT competencia, acessos, diferenca_oficial FROM main.mart_brasil_mensal "
            "WHERE NOT provisorio ORDER BY competencia DESC LIMIT 1"
        ).fetchone()
    finally:
        con.close()
    return {
        "linhas_gold": linhas,
        "ultima_competencia": ultima.isoformat(),
        "acessos_ultima_competencia": int(acessos),
        "diferenca_oficial": int(dif),
    }
