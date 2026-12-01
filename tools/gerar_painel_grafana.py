"""Gera o painel do Grafana (observabilidade/grafana/paineis/pipeline.json).

O painel é código: este script é a fonte, o JSON é o artefato. Editar o JSON
à mão no Grafana e exportar de volta mistura posição de painel com regra de
negócio e ninguém revisa o diff; aqui cada painel é uma chamada legível.

    python tools/gerar_painel_grafana.py

A fonte é o run_log.json do repositório, lido pelo plugin Infinity (sem banco,
sem servidor). A variável `fonte` permite apontar para um arquivo local.
"""
from __future__ import annotations

import json
from pathlib import Path

DESTINO = Path(__file__).resolve().parent.parent / "observabilidade" / "grafana" / "paineis" / "pipeline.json"
URL_PADRAO = "https://raw.githubusercontent.com/HugoLeonardoNz/banda-larga-pipeline/main/observabilidade/run_log.json"

# Mesmas cores do site e do app (app/tema.py).
AZUL, AMBAR, VERMELHO, CINZA = "#4a83e8", "#d08a3c", "#e0604f", "#6b6560"
DS = {"type": "yesoreyeram-infinity-datasource", "uid": "run_log"}

COLUNAS = [
    ("inicio", "Início", "timestamp"),
    ("status", "Status", "string"),
    ("gatilho", "Gatilho", "string"),
    ("duracao_s", "Duração (s)", "number"),
    ("mb_baixados", "MB baixados", "number"),
    ("mb_fonte", "MB da fonte", "number"),
    ("arquivos_carregados", "Arquivos novos", "number"),
    ("linhas_bronze", "Linhas na bronze", "number"),
    ("testes_ok", "Testes ok", "number"),
    ("testes_alerta", "Alertas", "number"),
    ("testes_falha", "Falhas", "number"),
    ("diferenca_oficial", "Diferença p/ total oficial", "number"),
    ("dias_desde_ultima_competencia", "Dias desde o dado mais novo", "number"),
    ("ultima_competencia", "Dado até", "string"),
    ("erro", "Erro", "string"),
]


def consulta(colunas: list[str]) -> dict:
    escolhidas = [c for c in COLUNAS if c[0] in colunas]
    return {
        "refId": "A", "datasource": DS, "type": "json", "source": "url", "format": "table",
        "parser": "backend", "url": "${fonte}", "url_options": {"method": "GET", "data": ""},
        "root_selector": "",
        "columns": [{"selector": s, "text": t, "type": tp} for s, t, tp in escolhidas],
    }


_proximo_id = iter(range(1, 100))


def painel(tipo, titulo, x, y, w, h, colunas, descricao="", **extra) -> dict:
    p = {
        "id": next(_proximo_id), "type": tipo, "title": titulo, "description": descricao,
        "gridPos": {"x": x, "y": y, "w": w, "h": h}, "datasource": DS,
        "targets": [consulta(colunas)], "transparent": True,
    }
    p.update(extra)
    return p


def stat(titulo, x, y, w, campo, descricao, unidade="none", limites=None, mapeamentos=None, decimais=0):
    limites = limites or [{"color": AZUL, "value": None}]
    return painel(
        "stat", titulo, x, y, w, 5, ["inicio", campo], descricao,
        options={"reduceOptions": {"calcs": ["lastNotNull"], "fields": f"/^{dict((c[0], c[1]) for c in COLUNAS)[campo]}$/", "values": False},
                 "colorMode": "value", "graphMode": "none", "textMode": "value", "justifyMode": "center",
                 "text": {"valueSize": 44}},
        fieldConfig={"defaults": {"unit": unidade, "decimals": decimais, "color": {"mode": "thresholds"},
                                  "thresholds": {"mode": "absolute", "steps": limites},
                                  "mappings": mapeamentos or []}, "overrides": []},
    )


def serie(titulo, x, y, w, campos, descricao, unidade="none", barras=True):
    return painel(
        "timeseries", titulo, x, y, w, 8, ["inicio", "status", *campos], descricao,
        options={"legend": {"displayMode": "list", "placement": "bottom", "showLegend": len(campos) > 1},
                 "tooltip": {"mode": "multi", "sort": "none"}},
        fieldConfig={
            "defaults": {"unit": unidade, "color": {"mode": "fixed", "fixedColor": AZUL},
                         "custom": {"drawStyle": "bars" if barras else "line", "barAlignment": 0, "lineWidth": 2,
                                    "fillOpacity": 85 if barras else 12, "pointSize": 7, "showPoints": "always",
                                    "gradientMode": "none", "axisBorderShow": False,
                                    "spanNulls": True}},
            "overrides": [
                {"matcher": {"id": "byName", "options": dict((c[0], c[1]) for c in COLUNAS)[campos[1]]},
                 "properties": [{"id": "color", "value": {"mode": "fixed", "fixedColor": CINZA}}]}
            ] if len(campos) > 1 else [],
        },
    )


def montar() -> dict:
    cabecalho = {
        "id": next(_proximo_id), "type": "text", "title": "", "transparent": True,
        "gridPos": {"x": 0, "y": 0, "w": 24, "h": 4},
        "options": {"mode": "markdown", "content": (
            "### Pipeline Banda Larga Brasil · saúde de cada execução\n"
            "Cada execução do pipeline (ANATEL → bronze → dbt → marts) grava uma linha no "
            "[`run_log.json`](https://github.com/HugoLeonardoNz/banda-larga-pipeline/blob/main/observabilidade/run_log.json). "
            "Este painel lê esse arquivo direto do GitHub: sem banco, sem servidor. "
            "Painel gerado por código em `tools/gerar_painel_grafana.py`."
        )},
    }
    status_map = [{"type": "value", "options": {
        "sucesso": {"text": "Sucesso", "color": AZUL, "index": 0},
        "alerta": {"text": "Com alerta", "color": AMBAR, "index": 1},
        "falha": {"text": "Falhou", "color": VERMELHO, "index": 2},
    }}]
    paineis = [
        cabecalho,
        stat("Última execução", 0, 4, 5, "status", "Resultado da execução mais recente.", mapeamentos=status_map),
        stat("Dias desde o dado mais novo", 5, 4, 5, "dias_desde_ultima_competencia",
             "Dias entre hoje e o 1º dia do mês mais recente publicado. A ANATEL publica com ~2 meses de atraso; "
             "acima de 100 dias, a fonte atrasou ou o pipeline parou de rodar.",
             limites=[{"color": AZUL, "value": None}, {"color": AMBAR, "value": 100}, {"color": VERMELHO, "value": 130}]),
        stat("Testes de dado ok", 10, 4, 5, "testes_ok", "Testes do dbt que passaram na última execução."),
        stat("Testes com alerta", 15, 4, 4, "testes_alerta", "Alertas não derrubam a carga, mas pedem olho humano.",
             limites=[{"color": AZUL, "value": None}, {"color": AMBAR, "value": 1}]),
        stat("Diferença p/ total oficial", 19, 4, 5, "diferenca_oficial",
             "Soma dos acessos no gold menos o total oficial publicado pela ANATEL. Tem que ser zero.",
             limites=[{"color": VERMELHO, "value": None}, {"color": AZUL, "value": 0}, {"color": VERMELHO, "value": 1}]),
        serie("Duração da execução", 0, 9, 12, ["duracao_s"], "Segundos de ponta a ponta.", unidade="s"),
        serie("Download: o que baixou × tamanho da fonte", 12, 9, 12, ["mb_baixados", "mb_fonte"],
              "A leitura por faixa de bytes baixa só o arquivo que mudou. A barra azul é o que veio pela rede.",
              unidade="decmbytes"),
        serie("Linhas na bronze", 0, 17, 12, ["linhas_bronze"], "Crescimento esperado: ~650 mil linhas por mês novo.",
              unidade="short", barras=False),
        serie("Testes ok × alertas", 12, 17, 12, ["testes_ok", "testes_alerta"], "Testes do dbt por execução."),
        painel("table", "Execuções", 0, 25, 24, 10, [c[0] for c in COLUNAS], "Histórico completo, mais recente primeiro.",
               transformations=[{"id": "organize", "options": {"indexByName": {c[1]: i for i, c in enumerate(COLUNAS)}}}],
               options={"showHeader": True, "sortBy": [{"displayName": "Início", "desc": True}], "cellHeight": "sm"},
               fieldConfig={"defaults": {"custom": {"align": "auto", "cellOptions": {"type": "auto"}}},
                            "overrides": [{"matcher": {"id": "byName", "options": "Status"},
                                           "properties": [{"id": "mappings", "value": status_map},
                                                          {"id": "custom.cellOptions", "value": {"type": "color-text"}}]}]}),
    ]
    return {
        "uid": "banda-larga-pipeline", "title": "Pipeline Banda Larga Brasil", "tags": ["pipeline", "anatel", "dbt"],
        "timezone": "America/Sao_Paulo", "editable": False, "graphTooltip": 1, "schemaVersion": 41,
        "time": {"from": "now-90d", "to": "now"}, "refresh": "1h", "panels": paineis,
        "templating": {"list": [{
            "name": "fonte", "label": "Fonte do run_log", "type": "textbox", "hide": 2,
            "query": URL_PADRAO, "current": {"text": URL_PADRAO, "value": URL_PADRAO},
        }]},
    }


def main():
    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    DESTINO.write_text(json.dumps(montar(), indent=2, ensure_ascii=False), encoding="utf-8")
    print("ok:", DESTINO)


if __name__ == "__main__":
    main()
