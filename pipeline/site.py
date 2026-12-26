"""Marts → arquivos da página do projeto no site (hugonazario.com/banda-larga).

    python -m pipeline.site

A malha dos municípios vira inteiros de 16 bits numa grade de ~150 m: 3 MB de
GeoJSON caem para ~560 kB, sem diferença visível no tamanho em que o mapa aparece.
"""
from __future__ import annotations

import json
import os
from array import array

import duckdb

from . import config
from .publicacao import MARTS

SAIDA = config.RAIZ / "saida"
LON0, LAT0, ESCALA = -74.0, 5.5, 700

CONSULTAS = {
    "brasil": """select strftime(competencia, '%Y-%m') as mes, acessos::bigint as acessos, round(pct_fibra, 4) as fibra,
        round(pct_pequeno_porte, 4) as pequenos, prestadoras, provisorio, diferenca_oficial::bigint as diferenca from mart_brasil_mensal order by 1""",
    "meio": """select strftime(competencia, '%Y-%m') as mes, meio_acesso as meio, acessos::bigint as acessos
        from mart_meio_acesso_mensal order by 1, 2""",
    "uf": """select uf, acessos::bigint as acessos, round(pct_fibra, 4) as fibra, round(pct_pequeno_porte, 4) as pequenos
        from mart_uf_mensal where competencia = (select max(competencia) from mart_municipios) order by pequenos desc""",
    "concorrente": """select concorrente, acessos::bigint as acessos, round(participacao, 4) as parte, top10
        from mart_concorrentes where competencia = (select max(competencia) from mart_municipios) order by acessos desc""",
    "municipio": """select cod_municipio as cod, municipio as nome, uf, acessos::bigint as acessos, round(pct_fibra, 3) as fibra,
        round(pct_pequeno_porte, 3) as pequenos, hhi, concorrentes, lider, round(share_lider, 3) as parte_lider,
        round(densidade, 1) as densidade, instavel, round(acessos_mediana_6m)::bigint as mediana_6m from mart_municipios order by cod""",
}


def malha(geojson: dict, posicao: dict[str, int]) -> array:
    """Sequência de anéis: índice do município, número de pontos, x, y, x, y…"""
    saida = array("h")
    for f in geojson["features"]:
        i = posicao.get(str(f["properties"]["codarea"]))
        if i is None:
            continue
        g = f["geometry"]
        poligonos = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
        for anel in (a for p in poligonos for a in p):
            pontos: list[tuple[int, int]] = []
            for lon, lat in anel:
                xy = (round((lon - LON0) * ESCALA), round((LAT0 - lat) * ESCALA))
                if not pontos or pontos[-1] != xy:
                    pontos.append(xy)
            if len(pontos) >= 3:
                saida.extend([i, len(pontos), *(v for xy in pontos for v in xy)])
    return saida


def exportar() -> dict:
    dados: dict = {}
    con = duckdb.connect()
    for nome, sql in CONSULTAS.items():
        for mart in MARTS:
            sql = sql.replace(f"from {mart}", f"from '{(config.APP_DADOS / mart).as_posix()}.parquet'")
        r = con.execute(sql)
        nomes = [d[0] for d in r.description]
        linhas = r.fetchall()
        dados[nome] = {n: [linha[i] for linha in linhas] for i, n in enumerate(nomes)}
    dados["malha"] = {"lon0": LON0, "lat0": LAT0, "escala": ESCALA}
    geo = json.loads((config.RAIZ / "app" / "geo" / "municipios.json").read_text(encoding="utf-8"))
    aneis = malha(geo, {c: i for i, c in enumerate(dados["municipio"]["cod"])})

    SAIDA.mkdir(exist_ok=True)
    for nome, conteudo in (("banda-larga.json", json.dumps(dados, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()),
                           ("malha.bin", aneis.tobytes())):
        tmp = SAIDA / f"{nome}.tmp"
        tmp.write_bytes(conteudo)
        os.replace(tmp, SAIDA / nome)
    return {"municipios": len(dados["municipio"]["cod"]), "kb": round(sum(f.stat().st_size for f in SAIDA.iterdir()) / 1e3)}


if __name__ == "__main__":
    print(exportar())
