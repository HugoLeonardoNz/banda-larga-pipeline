"""Onde as coisas ficam e o que entra no pipeline.

Tudo que muda de ambiente para ambiente (pasta de dados, ano inicial) pode vir
de variável de ambiente, para o CI rodar com uma amostra e a máquina local com
a base inteira sem mexer no código.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DADOS = Path(os.environ.get("BL_DADOS", RAIZ / "data"))

BRONZE = DADOS / "bronze"
ESTADO = DADOS / "estado"
TEMP = DADOS / "temp"
WAREHOUSE = DADOS / "warehouse.duckdb"

# Saídas versionadas no git: o que a página do projeto lê.
APP_DADOS = RAIZ / "app" / "dados"
RUN_LOG = RAIZ / "observabilidade" / "run_log.json"

URL_FONTE = os.environ.get(
    "BL_URL_FONTE",
    "https://www.anatel.gov.br/dadosabertos/paineis_de_dados/acessos/acessos_banda_larga_fixa.zip",
)

# A série começa em 2019: é quando a fibra ainda era minoria e dá para ver a
# virada. Antes disso o arquivo existe, mas a pergunta do projeto não precisa.
ANO_INICIAL = int(os.environ.get("BL_ANO_INICIAL", "2019"))

# Membros do zip que o pipeline lê. O formato "longo" (uma linha por mês) é o
# único usado; os arquivos "_Colunas" trazem o mesmo dado em largura e ficam de fora.
_LONGO = re.compile(r"^Acessos_Banda_Larga_Fixa_(\d{4})(?:-(\d{4}))?\.csv\Z")
MEMBRO_TOTAL = "Acessos_Banda_Larga_Fixa_Total.csv"
MEMBRO_DENSIDADE = "Densidade_Banda_Larga_Fixa.csv"


def anos_do_membro(nome: str) -> tuple[int, int] | None:
    """(ano inicial, ano final) de um arquivo de acessos, ou None se não for um."""
    m = _LONGO.match(nome)
    if not m:
        return None
    ini = int(m.group(1))
    fim = int(m.group(2) or ini)
    return ini, fim


def membro_no_escopo(nome: str) -> bool:
    if nome in (MEMBRO_TOTAL, MEMBRO_DENSIDADE):
        return True
    anos = anos_do_membro(nome)
    return anos is not None and anos[1] >= ANO_INICIAL
