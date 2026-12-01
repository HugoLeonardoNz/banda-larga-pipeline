"""Identidade visual do painel: a mesma do hugonazario.com.

Um lugar só para cor, fonte e template do Plotly. Se o site trocar de cor,
troca aqui e todos os gráficos acompanham.

Regra de cor (monocromática, validada para daltonismo no fundo escuro com o
validador da skill de dataviz, 30/11/2026):
- AZUL    é o que a frase do gráfico fala (a fibra, os provedores pequenos).
- CINZA   é o contexto (os outros meios, as outras empresas).
- ÂMBAR   é só alerta (teste com aviso, execução que falhou). Nunca série.
- Mapas usam uma rampa sequencial de um tom só (azul), do fundo ao claro.
"""
from __future__ import annotations

import plotly.graph_objects as go
import plotly.io as pio

FUNDO = "#0b0a0a"
PAPEL = "#141212"
TINTA = "#ede8e3"
TINTA2 = "#b3aca6"
TINTA3 = "#87807a"
FIO = "rgba(237,232,227,0.10)"
FIO2 = "rgba(237,232,227,0.22)"

AZUL = "#4a83e8"        # acento2 do site, com contraste no fundo escuro
AZUL_FUNDO = "#2f6bd8"  # acento do site, para superfície (botão, faixa)
CINZA = "#6b6560"
CINZA_CLARO = "#8a837d"
AMBAR = "#d08a3c"

# Rampa sequencial para mapa: do quase-fundo ao azul claro, luminosidade crescente.
RAMPA = ["#16213a", "#1d3566", "#24499a", "#2f6bd8", "#5d8fe9", "#9db8f0"]

FONTE = "Archivo, system-ui, sans-serif"
MONO = "Geist Mono, ui-monospace, monospace"


def _template() -> go.layout.Template:
    t = go.layout.Template()
    t.layout = go.Layout(
        font=dict(family=FONTE, color=TINTA2, size=13),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=8, r=8, t=8, b=8),
        colorway=[AZUL, CINZA_CLARO, CINZA],
        hoverlabel=dict(bgcolor=PAPEL, bordercolor=FIO2, font=dict(family=FONTE, color=TINTA, size=13)),
        xaxis=dict(showgrid=False, zeroline=False, linecolor=FIO2, ticks="", tickfont=dict(family=MONO, size=11, color=TINTA3)),
        yaxis=dict(gridcolor=FIO, zeroline=False, linecolor="rgba(0,0,0,0)", ticks="", tickfont=dict(family=MONO, size=11, color=TINTA3)),
        legend=dict(font=dict(color=TINTA2, size=12), bgcolor="rgba(0,0,0,0)", orientation="h", y=1.08, x=0),
        hovermode="x unified",
        separators=",.",
    )
    return t


pio.templates["hugo"] = _template()
pio.templates.default = "hugo"

CONFIG_GRAFICO = {"displayModeBar": False, "locale": "pt-BR"}

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62..125,300..800&family=Geist+Mono:wght@400;500&display=swap');

:root {{ --azul: {AZUL}; --tinta: {TINTA}; --tinta2: {TINTA2}; --tinta3: {TINTA3}; --fio: {FIO}; --fio2: {FIO2}; --papel: {PAPEL}; }}

html, body, [class*="st-"], .stMarkdown, .stText, button, input, select, textarea {{
  font-family: {FONTE};
}}
.stApp {{ background: {FUNDO}; }}
[data-testid="stHeader"] {{ background: transparent; }}
[data-testid="stSidebar"] {{ background: {PAPEL}; border-right: 1px solid {FIO}; }}
.block-container {{ padding-top: 2.4rem; max-width: 1240px; }}

.kicker {{ font-family: {MONO}; font-size: .74rem; letter-spacing: .14em; text-transform: uppercase; color: {TINTA3}; margin: 0 0 .9rem; }}
.kicker b {{ color: {AZUL}; font-weight: 500; }}
.titulo {{ font-stretch: 72%; font-weight: 700; font-size: clamp(2.2rem, 4.6vw, 3.9rem); line-height: .98; letter-spacing: -.02em; color: {TINTA}; margin: 0 0 1rem; }}
.titulo em {{ font-style: normal; color: {AZUL}; }}
.lede {{ font-size: 1.08rem; line-height: 1.6; color: {TINTA2}; max-width: 46rem; margin: 0 0 2.2rem; }}

.tiles {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); border-top: 1px solid {FIO2}; border-bottom: 1px solid {FIO}; margin: 0 0 2.6rem; }}
.tile {{ padding: 1.15rem 1.2rem 1.25rem 0; }}
.tile + .tile {{ padding-left: 1.2rem; border-left: 1px solid {FIO}; }}
.tile .v {{ font-stretch: 80%; font-weight: 650; font-size: clamp(1.9rem, 3vw, 2.7rem); line-height: 1; color: {TINTA}; font-variant-numeric: tabular-nums; }}
.tile .v small {{ font-size: .5em; color: {TINTA2}; font-weight: 500; margin-left: .15em; }}
.tile .r {{ margin-top: .55rem; font-size: .86rem; line-height: 1.4; color: {TINTA2}; }}
.tile .o {{ margin-top: .45rem; font-family: {MONO}; font-size: .68rem; color: {TINTA3}; letter-spacing: .04em; }}
@media (max-width: 820px) {{ .tiles {{ grid-template-columns: repeat(2, 1fr); }} .tile:nth-child(3) {{ padding-left: 0; border-left: 0; }} }}

.secao {{ margin: 2.8rem 0 .4rem; padding-top: 1.1rem; border-top: 1px solid {FIO}; }}
.secao h3 {{ font-stretch: 78%; font-weight: 650; font-size: 1.55rem; line-height: 1.15; color: {TINTA}; margin: 0 0 .35rem; }}
.secao p {{ color: {TINTA2}; font-size: .97rem; line-height: 1.55; margin: 0; max-width: 44rem; }}
.fonte {{ font-family: {MONO}; font-size: .7rem; color: {TINTA3}; margin: .2rem 0 0; letter-spacing: .03em; }}

.selo {{ display: inline-flex; align-items: center; gap: .45rem; font-family: {MONO}; font-size: .72rem; color: {TINTA2};
        border: 1px solid {FIO2}; border-radius: 999px; padding: .28rem .7rem; margin: 0 .4rem .4rem 0; }}
.selo i {{ width: 7px; height: 7px; border-radius: 50%; background: {AZUL}; display: inline-block; }}
.selo.alerta i {{ background: {AMBAR}; }}

.fluxo {{ display: grid; grid-template-columns: repeat(5, minmax(0,1fr)); gap: 0; margin: 1.2rem 0 1.8rem; }}
.etapa {{ border: 1px solid {FIO2}; border-radius: 6px; padding: .95rem 1rem; background: {PAPEL}; position: relative; }}
.etapa + .etapa {{ margin-left: 1.6rem; }}
.etapa + .etapa::before {{ content: ""; position: absolute; left: -1.6rem; top: 50%; width: 1.6rem; height: 1px; background: {AZUL}; }}
.etapa .n {{ font-family: {MONO}; font-size: .66rem; color: {AZUL}; letter-spacing: .12em; text-transform: uppercase; }}
.etapa .t {{ font-weight: 650; color: {TINTA}; margin: .3rem 0 .35rem; font-size: 1rem; }}
.etapa .d {{ font-size: .82rem; color: {TINTA2}; line-height: 1.45; }}
@media (max-width: 900px) {{ .fluxo {{ grid-template-columns: 1fr; gap: .8rem; }} .etapa + .etapa {{ margin-left: 0; }} .etapa + .etapa::before {{ display: none; }} }}

.rodape {{ margin-top: 3.4rem; padding-top: 1rem; border-top: 1px solid {FIO}; font-size: .82rem; color: {TINTA3}; }}
.rodape a {{ color: {TINTA2}; text-decoration: none; border-bottom: 1px solid {FIO2}; }}

[data-testid="stMetricValue"] {{ font-variant-numeric: tabular-nums; }}
div[data-baseweb="select"] > div, div[data-baseweb="input"] > div {{ background: {PAPEL}; border-color: {FIO2}; }}
[data-testid="stDataFrame"] {{ border: 1px solid {FIO}; border-radius: 6px; }}
footer {{ visibility: hidden; }}
</style>
"""
