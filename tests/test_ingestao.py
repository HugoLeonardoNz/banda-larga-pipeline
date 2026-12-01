"""Garantias da ingestão, cada uma com o teste que falha se ela quebrar.

Usa um zip pequeno montado na hora com o mesmo layout da ANATEL, para rodar
em segundos e sem rede.
"""
from __future__ import annotations

import json
import zipfile

import duckdb
import pytest

from pipeline import config, ingestao

CAB_V1 = "Ano;Mês;Grupo Econômico;Empresa;CNPJ;Porte da Prestadora;UF;Município;Código IBGE Município;Faixa de Velocidade;Tecnologia;Meio de Acesso;Acessos"
CAB_V2 = "Ano;Mês;Grupo Econômico;Empresa;CNPJ;Porte da Prestadora;UF;Município;Código IBGE Município;Faixa de Velocidade;Velocidade;Tecnologia;Meio de Acesso;Tipo de Pessoa;Tipo de Produto;Acessos"


def linha_v1(ano, mes, acessos):
    return f"{ano};{mes};OUTROS;PROVEDOR X;12345678000199;Pequeno Porte;MG;Santa Luzia;3157807;> 34Mbps;FTTH;Fibra;{acessos}"


def linha_v2(ano, mes, acessos):
    return f"{ano};{mes};OUTROS;PROVEDOR X;12345678000199;Pequeno Porte;MG;Santa Luzia;3157807;> 34Mbps;300,000000;FTTH;Fibra;Pessoa Física;INTERNET;{acessos}"


def montar_zip(caminho, membros: dict[str, str]):
    with zipfile.ZipFile(caminho, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, texto in membros.items():
            z.writestr(nome, "﻿" + texto + "\r\n")


def membros_base(acessos_2021=10):
    return {
        "Acessos_Banda_Larga_Fixa_2019-2020.csv": "\r\n".join([CAB_V1, linha_v1(2020, 12, 5)]),
        "Acessos_Banda_Larga_Fixa_2021.csv": "\r\n".join([CAB_V2, linha_v2(2021, 1, acessos_2021)]),
        "Acessos_Banda_Larga_Fixa_2021_Colunas.csv": "ignorado;pelo;pipeline",
        "Acessos_Banda_Larga_Fixa_2013-2014.csv": "\r\n".join([CAB_V1, linha_v1(2014, 1, 1)]),
        "Acessos_Banda_Larga_Fixa_Total.csv": "Ano;Mês;Acessos\r\n2021;1;10",
        "Densidade_Banda_Larga_Fixa.csv": "Ano;Mês;UF;Município;Código IBGE;Densidade;Nível Geográfico Densidade\r\n2021;1;MG;Santa Luzia;3157807;10,5;Municipio",
    }


@pytest.fixture
def ambiente(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "BRONZE", tmp_path / "bronze")
    monkeypatch.setattr(config, "ESTADO", tmp_path / "estado")
    monkeypatch.setattr(config, "TEMP", tmp_path / "temp")
    monkeypatch.setattr(config, "ANO_INICIAL", 2019)
    zip_ = tmp_path / "fonte.zip"
    monkeypatch.setenv("BL_ZIP_LOCAL", str(zip_))
    return tmp_path, zip_


def soma_bronze(tmp_path):
    return duckdb.connect().execute(
        f"select sum(acessos::int) from read_parquet('{(tmp_path / 'bronze' / 'acessos').as_posix()}/*.parquet', union_by_name=true)"
    ).fetchone()[0]


def test_primeira_carga_traz_so_o_escopo_e_os_dois_layouts(ambiente):
    tmp, zip_ = ambiente
    montar_zip(zip_, membros_base())
    r = ingestao.ingerir()
    # 2013-2014 está fora do escopo e o "_Colunas" não é formato longo.
    assert sorted(r.membros_carregados) == sorted([
        "Acessos_Banda_Larga_Fixa_2019-2020.csv", "Acessos_Banda_Larga_Fixa_2021.csv",
        "Acessos_Banda_Larga_Fixa_Total.csv", "Densidade_Banda_Larga_Fixa.csv",
    ])
    assert soma_bronze(tmp) == 15
    versoes = duckdb.connect().execute(
        f"select distinct _versao_esquema from read_parquet('{(tmp / 'bronze' / 'acessos').as_posix()}/*.parquet', union_by_name=true) order by 1"
    ).fetchall()
    assert versoes == [("v1_2007_2020",), ("v2_2021_em_diante",)]


def test_rodar_de_novo_sem_mudanca_nao_recarrega_nada(ambiente):
    _, zip_ = ambiente
    montar_zip(zip_, membros_base())
    ingestao.ingerir()
    r = ingestao.ingerir()
    assert r.membros_carregados == []
    assert len(r.membros_pulados) == 4


def test_arquivo_que_mudou_e_o_unico_recarregado(ambiente):
    tmp, zip_ = ambiente
    montar_zip(zip_, membros_base())
    ingestao.ingerir()
    montar_zip(zip_, membros_base(acessos_2021=99))
    r = ingestao.ingerir()
    assert r.membros_carregados == ["Acessos_Banda_Larga_Fixa_2021.csv"]
    assert soma_bronze(tmp) == 5 + 99


def test_layout_desconhecido_para_a_carga_e_preserva_a_bronze_anterior(ambiente):
    tmp, zip_ = ambiente
    montar_zip(zip_, membros_base())
    ingestao.ingerir()
    manifesto_antes = (tmp / "estado" / "manifesto.json").read_text(encoding="utf-8")

    membros = membros_base()
    membros["Acessos_Banda_Larga_Fixa_2021.csv"] = "\r\n".join(
        [CAB_V2.replace("Velocidade;Tecnologia", "Velocidade Contratada;Tecnologia"), linha_v2(2021, 1, 77)]
    )
    montar_zip(zip_, membros)
    with pytest.raises(ingestao.MudancaDeEsquema):
        ingestao.ingerir()
    assert soma_bronze(tmp) == 15
    crc_antes = json.loads(manifesto_antes)["membros"]["Acessos_Banda_Larga_Fixa_2021.csv"]["crc"]
    crc_depois = json.loads((tmp / "estado" / "manifesto.json").read_text(encoding="utf-8"))["membros"]["Acessos_Banda_Larga_Fixa_2021.csv"]["crc"]
    assert crc_antes == crc_depois


def test_arquivo_que_saiu_da_fonte_sai_da_bronze(ambiente):
    tmp, zip_ = ambiente
    montar_zip(zip_, membros_base())
    ingestao.ingerir()
    membros = membros_base()
    del membros["Acessos_Banda_Larga_Fixa_2019-2020.csv"]
    montar_zip(zip_, membros)
    ingestao.ingerir()
    assert soma_bronze(tmp) == 10
    manifesto = json.loads((tmp / "estado" / "manifesto.json").read_text(encoding="utf-8"))
    assert "Acessos_Banda_Larga_Fixa_2019-2020.csv" not in manifesto["membros"]


def test_cabecalho_vira_snake_case_sem_acento_e_sem_bom():
    assert ingestao.snake("﻿Código IBGE Município") == "codigo_ibge_municipio"
    assert ingestao.snake("Nível Geográfico Densidade") == "nivel_geografico_densidade"


@pytest.mark.parametrize("nome,esperado", [
    ("Acessos_Banda_Larga_Fixa_2026.csv", True),
    ("Acessos_Banda_Larga_Fixa_2017-2018.csv", False),
    ("Acessos_Banda_Larga_Fixa_2019-2020.csv", True),
    ("Acessos_Banda_Larga_Fixa_2026_Colunas.csv", False),
    ("Densidades.pdf", False),
])
def test_escopo_dos_arquivos(nome, esperado, monkeypatch):
    monkeypatch.setattr(config, "ANO_INICIAL", 2019)
    assert config.membro_no_escopo(nome) is esperado
