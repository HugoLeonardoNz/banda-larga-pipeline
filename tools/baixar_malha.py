"""Baixa a malha municipal do IBGE (qualidade mínima) e arredonda as
coordenadas para 3 casas (~100 m), que é mais do que um mapa do Brasil
inteiro consegue mostrar. Roda uma vez; o arquivo vai para o git.

    python tools/baixar_malha.py
"""
import json
from pathlib import Path

import requests

URL = ("https://servicodados.ibge.gov.br/api/v3/malhas/paises/BR"
       "?formato=application/vnd.geo+json&qualidade=minima&intrarregiao=municipio")
DESTINO = Path(__file__).resolve().parent.parent / "app" / "geo" / "municipios.json"


def arredondar(c):
    return [arredondar(x) for x in c] if isinstance(c[0], list) else [round(c[0], 3), round(c[1], 3)]


def area(anel):
    return sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(anel, anel[1:]))


def horario(poligono):
    """O IBGE publica no padrão RFC 7946 (anel externo anti-horário). O Plotly
    desenha com d3, que espera o contrário: sem inverter, cada município vira
    "o planeta inteiro menos o município" e o mapa sai como um retângulo."""
    externo, *buracos = poligono
    if area(externo) > 0:
        externo = externo[::-1]
    return [externo] + [b if area(b) > 0 else b[::-1] for b in buracos]


def main():
    geo = requests.get(URL, timeout=120).json()
    for f in geo["features"]:
        f["geometry"]["coordinates"] = arredondar(f["geometry"]["coordinates"])
        g = f["geometry"]
        if g["type"] == "Polygon":
            g["coordinates"] = horario(g["coordinates"])
        elif g["type"] == "MultiPolygon":
            g["coordinates"] = [horario(p) for p in g["coordinates"]]
        f["id"] = f["properties"]["codarea"]
    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    DESTINO.write_text(json.dumps(geo, separators=(",", ":")), encoding="utf-8")
    print(len(geo["features"]), "municípios,", DESTINO.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
