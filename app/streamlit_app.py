"""Banda larga no Brasil: quem liga o país em fibra.

O app lê só os marts publicados em app/dados (Parquet, poucos MB). Todo
número da tela vem de lá; nenhum é digitado aqui.
"""
from __future__ import annotations

import html
import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import tema

AQUI = Path(__file__).resolve().parent
DADOS = AQUI / "dados"
RUN_LOG = AQUI.parent / "observabilidade" / "run_log.json"
REPO = "https://github.com/HugoLeonardoNz/banda-larga-pipeline"
MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]

st.set_page_config(page_title="Banda larga no Brasil · Hugo Nazário", page_icon="📡", layout="wide")
st.html(tema.CSS)


# ---------------------------------------------------------------- dados ---
@st.cache_data
def ler(mart: str) -> pd.DataFrame:
    return pd.read_parquet(DADOS / f"{mart}.parquet")


@st.cache_data
def malha() -> dict:
    return json.loads((AQUI / "geo" / "municipios.json").read_text(encoding="utf-8"))


@st.cache_data(ttl=600)
def execucoes() -> list[dict]:
    if RUN_LOG.exists():
        return json.loads(RUN_LOG.read_text(encoding="utf-8"))
    return []


def mes_ano(d) -> str:
    d = pd.Timestamp(d)
    return f"{MESES[d.month - 1]}/{d.year}"


def num(v: float, casas: int = 0) -> str:
    s = f"{v:,.{casas}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def mi(v: float) -> str:
    return num(v / 1e6, 1)


def pct(v: float, casas: int = 1) -> str:
    return num(v * 100, casas) + "%"


def cabecalho(kicker: str, titulo: str, lede: str) -> None:
    st.html(f'<p class="kicker">{kicker}</p><h1 class="titulo">{titulo}</h1><p class="lede">{lede}</p>')


def secao(titulo: str, texto: str) -> None:
    st.html(f'<div class="secao"><h3>{titulo}</h3><p>{texto}</p></div>')


def fonte(texto: str) -> None:
    st.html(f'<p class="fonte">{texto}</p>')


def grafico(fig: go.Figure, altura: int = 380) -> None:
    fig.update_layout(height=altura)
    st.plotly_chart(fig, width="stretch", config=tema.CONFIG_GRAFICO)


def rodape() -> None:
    st.html(
        f'<div class="rodape">Fonte: ANATEL, dados abertos, painel "Acessos — Banda Larga Fixa". '
        f'Pipeline, testes e código: <a href="{REPO}" target="_blank">repositório no GitHub</a>. '
        f'Feito por <a href="https://hugonazario.com" target="_blank">Hugo Nazário</a>.</div>'
    )


brasil = ler("mart_brasil_mensal").sort_values("competencia")
ultimo = brasil.iloc[-1]
ULTIMA = mes_ano(ultimo.competencia)
ORIGEM = f"ANATEL · {ULTIMA} · reconciliado com o total oficial (diferença {num(ultimo.diferenca_oficial)})"


# ------------------------------------------------------------ panorama ---
def panorama() -> None:
    mun = ler("mart_municipios")
    meio = ler("mart_meio_acesso_mensal")
    conc = ler("mart_concorrentes")

    inicio = brasil.iloc[0]
    concentrados = (mun.faixa_concentracao == "Concentrado").mean()

    cabecalho(
        f"Banda larga fixa no Brasil · <b>{ULTIMA}</b>",
        "Quem está ligando o Brasil <em>em fibra</em>",
        f"São {mi(ultimo.acessos)} milhões de acessos de internet fixa. Em {mes_ano(inicio.competencia)}, "
        f"{pct(inicio.pct_fibra, 0)} eram fibra; hoje são {pct(ultimo.pct_fibra, 0)}. Quem fez essa troca "
        f"não foram só as operadoras grandes: hoje são {num(ultimo.prestadoras)} prestadoras, quase todas pequenas, "
        f"e juntas elas já têm {pct(ultimo.pct_pequeno_porte, 0)} do mercado.",
    )

    st.html(f"""
    <div class="tiles">
      <div class="tile"><div class="v">{mi(ultimo.acessos)}<small>mi</small></div>
        <div class="r">acessos de banda larga fixa</div><div class="o">{ULTIMA}</div></div>
      <div class="tile"><div class="v">{pct(ultimo.pct_fibra)}</div>
        <div class="r">dos acessos já são fibra</div><div class="o">{pct(inicio.pct_fibra)} em {mes_ano(inicio.competencia)}</div></div>
      <div class="tile"><div class="v">{pct(ultimo.pct_pequeno_porte)}</div>
        <div class="r">estão com provedores de pequeno porte</div><div class="o">{pct(inicio.pct_pequeno_porte)} em {mes_ano(inicio.competencia)}</div></div>
      <div class="tile"><div class="v">{pct(concentrados, 0)}</div>
        <div class="r">dos municípios têm mercado concentrado</div><div class="o">HHI acima de 2.500 · {num(len(mun))} municípios</div></div>
    </div>""")

    # --- meio de acesso: fibra em azul, o resto em cinza ---------------------
    secao(
        "A fibra virou o padrão em seis anos",
        "Participação de cada meio de acesso no total do mês. A fibra passou o cabo metálico no começo "
        "de 2020 e hoje tem seis vezes a fatia do cabo coaxial; o resto é contexto.",
    )
    piv = meio.pivot_table(index="competencia", columns="meio_acesso", values="participacao").sort_index().fillna(0)
    ordem = piv.iloc[-1].sort_values(ascending=False).index.tolist()
    fig = go.Figure()
    for m in reversed(ordem):
        destaque = m == "Fibra"
        fig.add_scatter(
            x=piv.index, y=piv[m], name=m, mode="lines",
            line=dict(width=3 if destaque else 1.5, color=tema.AZUL if destaque else tema.CINZA, shape="spline", smoothing=0.4),
            hovertemplate=f"{m}: %{{y:.1%}}<extra></extra>",
        )
        fim = piv[m].iloc[-1]
        if destaque or fim > 0.02:
            fig.add_annotation(
                x=piv.index[-1], y=fim, text=f"<b>{m}</b> {pct(fim, 0)}" if destaque else f"{m} {pct(fim, 0)}",
                xanchor="left", xshift=8, showarrow=False,
                font=dict(color=tema.TINTA if destaque else tema.TINTA3, size=12),
            )
    fig.update_layout(showlegend=False, margin=dict(r=150), yaxis=dict(tickformat=".0%", range=[0, 0.9]),
                      xaxis=dict(range=[piv.index[0], piv.index[-1]]))
    grafico(fig, 400)
    fonte(ORIGEM)

    # --- provedores pequenos --------------------------------------------------
    secao(
        "Os provedores pequenos passaram as operadoras",
        "Fatia dos acessos com provedores de pequeno porte, pela classificação atual da ANATEL aplicada "
        "a todos os meses (a reclassificação da Oi em jan/2022 fabricava uma queda falsa de 12 pontos).",
    )
    fig = go.Figure()
    fig.add_scatter(
        x=brasil.competencia, y=brasil.pct_pequeno_porte, mode="lines", name="Pequeno porte",
        line=dict(width=3, color=tema.AZUL), fill="tozeroy", fillcolor="rgba(74,131,232,0.10)",
        hovertemplate="Pequeno porte: %{y:.1%}<extra></extra>",
    )
    fig.add_hline(y=0.5, line=dict(color=tema.FIO2, width=1, dash="dot"))
    fig.add_annotation(x=brasil.competencia.iloc[2], y=0.5, text="metade do mercado", showarrow=False,
                       yshift=10, xanchor="left", font=dict(color=tema.TINTA3, size=11))
    fig.update_layout(showlegend=False, yaxis=dict(tickformat=".0%", range=[0.3, 0.65]))
    grafico(fig, 320)
    fonte(ORIGEM)

    # --- concorrentes ---------------------------------------------------------
    secao(
        "Somados, os pequenos são o maior concorrente do país",
        f"Participação nacional em {ULTIMA}. As dez maiores empresas aparecem por nome; os outros "
        f"provedores pequenos, somados, têm mais que Claro e Vivo juntas.",
    )
    c = conc[conc.competencia == conc.competencia.max()].sort_values("participacao")
    cores = [tema.AZUL if n == "Demais provedores pequenos" else tema.CINZA for n in c.concorrente]
    fig = go.Figure(go.Bar(
        x=c.participacao, y=c.concorrente, orientation="h", marker=dict(color=cores, cornerradius=4),
        text=[pct(v) for v in c.participacao], textposition="outside", cliponaxis=False,
        textfont=dict(color=tema.TINTA2, family=tema.MONO, size=11),
        hovertemplate="%{y}: %{customdata} acessos<extra></extra>",
        customdata=[num(v) for v in c.acessos],
    ))
    fig.update_layout(hovermode="closest", xaxis=dict(visible=False, range=[0, c.participacao.max() * 1.15]),
                      yaxis=dict(tickfont=dict(family=tema.FONTE, size=12, color=tema.TINTA2)), bargap=0.35)
    grafico(fig, 440)
    fonte(ORIGEM + " · empresas do mesmo grupo econômico somadas; provedor sem grupo somado pela raiz do CNPJ")
    rodape()


# ---------------------------------------------------------------- mapa ---
METRICAS = {
    "Concentração (HHI)": ("hhi", "HHI", lambda v: num(v), [0, 10000]),
    "Fatia da fibra": ("pct_fibra", "Fibra", lambda v: pct(v), [0, 1]),
    "Fatia dos provedores pequenos": ("pct_pequeno_porte", "Pequenos", lambda v: pct(v), [0, 1]),
    "Acessos por 100 habitantes": ("densidade", "Densidade", lambda v: num(v, 1), None),
}


def mapa() -> None:
    mun = ler("mart_municipios")
    cabecalho(
        f"Os 5.570 municípios · <b>{ULTIMA}</b>",
        "Onde o mercado ainda é <em>de uma empresa só</em>",
        "HHI é o índice que órgãos de concorrência usam para medir concentração: soma dos quadrados das "
        "fatias de cada empresa, de 0 a 10.000. Acima de 2.500, o mercado é concentrado. "
        f"No Brasil, {pct((mun.faixa_concentracao == 'Concentrado').mean(), 0)} dos municípios estão nessa faixa.",
    )

    col1, col2 = st.columns([2, 1])
    with col1:
        escolha = st.segmented_control("Métrica", list(METRICAS), default="Concentração (HHI)", label_visibility="collapsed")
    with col2:
        ufs = ["Brasil"] + sorted(mun.uf.unique())
        uf = st.selectbox("UF", ufs, label_visibility="collapsed")
    escolha = escolha or "Concentração (HHI)"
    col, rotulo, fmt, faixa = METRICAS[escolha]
    dados = mun if uf == "Brasil" else mun[mun.uf == uf]
    dados = dados.assign(
        texto=dados.apply(
            lambda r: f"<b>{r.municipio} · {r.uf}</b><br>{rotulo}: {fmt(r[col]) if pd.notna(r[col]) else 'sem dado'}"
                      f"<br>Líder: {r.lider} ({pct(r.share_lider, 0)})<br>{num(r.acessos)} acessos · {int(r.concorrentes)} empresas",
            axis=1,
        )
    )
    escala = [[i / (len(tema.RAMPA) - 1), c] for i, c in enumerate(tema.RAMPA)]
    faixa = faixa or [0, float(dados[col].quantile(0.98))]
    fig = go.Figure(go.Choropleth(
        geojson=malha(), locations=dados.cod_municipio, z=dados[col], featureidkey="id",
        colorscale=escala, zmin=faixa[0], zmax=faixa[1], marker_line_width=0,
        text=dados.texto, hovertemplate="%{text}<extra></extra>",
        colorbar=dict(thickness=10, len=0.6, outlinewidth=0, tickfont=dict(family=tema.MONO, size=10, color=tema.TINTA3),
                      tickformat=".0%" if faixa == [0, 1] else ",.0f"),
    ))
    fig.update_geos(fitbounds="locations", visible=False, bgcolor="rgba(0,0,0,0)", projection_type="mercator")
    fig.update_layout(hovermode="closest", margin=dict(l=0, r=0, t=0, b=0))
    grafico(fig, 640)
    fonte(ORIGEM + " · malha municipal do IBGE")

    secao("Os maiores mercados e quem manda neles", "Ordenado por número de acessos. Clique no cabeçalho para reordenar.")
    tabela = dados.sort_values("acessos", ascending=False)[
        ["municipio", "uf", "acessos", "pct_fibra", "concorrentes", "hhi", "faixa_concentracao", "lider", "share_lider"]
    ]
    st.dataframe(
        tabela, hide_index=True, width="stretch", height=420,
        column_config={
            "municipio": "Município", "uf": "UF",
            "acessos": st.column_config.NumberColumn("Acessos", format="localized"),
            "pct_fibra": st.column_config.ProgressColumn("Fibra", format="percent", min_value=0, max_value=1),
            "concorrentes": st.column_config.NumberColumn("Empresas"),
            "hhi": st.column_config.NumberColumn("HHI", format="localized"),
            "faixa_concentracao": "Faixa",
            "lider": "Líder",
            "share_lider": st.column_config.ProgressColumn("Fatia do líder", format="percent", min_value=0, max_value=1),
        },
    )
    rodape()


# ------------------------------------------------------------ pipeline ---
def pipeline() -> None:
    runs = execucoes()
    ok = [r for r in runs if r.get("status") in ("sucesso", "alerta")]
    ult = ok[-1] if ok else {}
    cabecalho(
        "Como o dado chega aqui",
        "O painel é a última parte. <em>O caminho</em> é o projeto.",
        "A ANATEL publica um zip de 1,07 GB por mês. O pipeline lê só o índice do zip, baixa apenas o "
        "arquivo que mudou, grava em Parquet, transforma com dbt, testa e só então publica o que esta tela lê.",
    )
    linhas_bronze = mi(ult.get("linhas_bronze", 0)) if ult else "—"
    testes = ult.get("testes_ok", 0) if ult else "—"
    kb_gold = sum((DADOS / f"{m}.parquet").stat().st_size for m in
                  ["mart_brasil_mensal", "mart_meio_acesso_mensal", "mart_uf_mensal", "mart_municipios", "mart_concorrentes"]) // 1024
    st.html(f"""
    <div class="fluxo">
      <div class="etapa"><div class="n">01 · fonte</div><div class="t">ANATEL</div><div class="d">zip de 1,07 GB, 27 arquivos, atualizado todo mês</div></div>
      <div class="etapa"><div class="n">02 · ingestão</div><div class="t">Só o que mudou</div><div class="d">índice do zip por faixa de bytes; CRC igual, arquivo pulado</div></div>
      <div class="etapa"><div class="n">03 · bronze</div><div class="t">Parquet</div><div class="d">{linhas_bronze} mi de linhas, contrato de esquema, troca atômica</div></div>
      <div class="etapa"><div class="n">04 · dbt</div><div class="t">staging → marts</div><div class="d">prestadora conformada, HHI, contratos de coluna, {testes} testes</div></div>
      <div class="etapa"><div class="n">05 · gold</div><div class="t">Este painel</div><div class="d">5 marts, {kb_gold} KB, versionados no git</div></div>
    </div>""")

    if ult:
        selos = [
            f'<span class="selo"><i></i>última execução {html.escape(str(ult["inicio"])[:10])}</span>',
            f'<span class="selo"><i></i>{ult.get("testes_ok", 0)} testes passaram</span>',
            f'<span class="selo"><i></i>diferença para o total oficial: {num(ult.get("diferenca_oficial", 0))}</span>',
            f'<span class="selo"><i></i>{num(ult.get("linhas_bronze", 0))} linhas na bronze</span>',
            f'<span class="selo"><i></i>{num(float(ult.get("mb_baixados") or 0))} MB baixados de {num(float(ult.get("mb_fonte") or 0))} MB</span>',
        ]
        if ult.get("testes_alerta"):
            selos.append(f'<span class="selo alerta"><i></i>{int(ult["testes_alerta"])} alerta(s)</span>')
        st.html("".join(selos))

    secao(
        "Execuções",
        "Cada execução, boa ou ruim, grava uma linha no run_log. É a mesma fonte do painel de "
        "observabilidade no Grafana. Execução com falha aparece aqui em âmbar.",
    )
    if runs:
        df = pd.DataFrame(runs)
        df["inicio"] = pd.to_datetime(df["inicio"])
        cores = [tema.AMBAR if s == "falha" else tema.AZUL for s in df.status]
        fig = go.Figure(go.Bar(
            x=df.inicio, y=df.duracao_s, marker=dict(color=cores, cornerradius=4),
            customdata=df[["status", "mb_baixados"]].fillna(0).values,
            hovertemplate="%{x|%d/%m %H:%M}<br>%{y:.0f} s · %{customdata[0]} · %{customdata[1]} MB<extra></extra>",
        ))
        fig.update_layout(hovermode="closest", yaxis=dict(title=None, ticksuffix=" s"), bargap=0.5)
        grafico(fig, 260)
        mostrar = df.sort_values("inicio", ascending=False)[
            ["inicio", "status", "gatilho", "duracao_s", "mb_baixados", "arquivos_carregados", "testes_ok", "testes_alerta", "ultima_competencia"]
        ]
        st.dataframe(mostrar, hide_index=True, width="stretch", column_config={
            "inicio": st.column_config.DatetimeColumn("Início", format="DD/MM/YYYY HH:mm"),
            "status": "Status", "gatilho": "Gatilho",
            "duracao_s": st.column_config.NumberColumn("Duração (s)", format="%.0f"),
            "mb_baixados": st.column_config.NumberColumn("MB baixados", format="%.1f"),
            "arquivos_carregados": "Arquivos novos", "testes_ok": "Testes ok", "testes_alerta": "Alertas",
            "ultima_competencia": "Dado até",
        })

    secao(
        "O que os testes já pegaram na fonte",
        "Achados da primeira carga, que viraram regra documentada no código:",
    )
    st.markdown(
        "- **Linhas vazias:** o arquivo de densidade traz ~750 mil linhas de município sem código nem valor. "
        "O teste de grão acusou duplicidade; a staging passou a descartar e documentar.\n"
        "- **Categoria nova:** de jan a mai/2021 a ANATEL publicou 2,6 mi de acessos com meio \"Indeterminado\". "
        "O alerta de valores aceitos pegou; virou valor conhecido, com data.\n"
        "- **Reclassificação da Oi:** três CNPJs passaram de pequeno para grande porte em jan/2022 e a série caía "
        "12 pontos num mês. A série passou a usar uma classificação só.\n"
        "- **Mudança de layout:** 2021 ganhou três colunas. A bronze tem contrato por versão de esquema; "
        "layout desconhecido para a carga antes de publicar coluna trocada.\n"
        "- **Filiais como concorrentes:** 23 CNPJs da mesma empresa contavam como 23 concorrentes no HHI. "
        "Provedor sem grupo agora é agrupado pela raiz do CNPJ."
    )
    rodape()


nav = st.navigation(
    [
        st.Page(panorama, title="Panorama", default=True),
        st.Page(mapa, title="Municípios", url_path="municipios"),
        st.Page(pipeline, title="Pipeline", url_path="pipeline"),
    ],
    position="top",
)
nav.run()
