# Pipeline Banda Larga Brasil

![ci](https://github.com/HugoLeonardoNz/banda-larga-pipeline/actions/workflows/ci.yml/badge.svg)
![pipeline](https://github.com/HugoLeonardoNz/banda-larga-pipeline/actions/workflows/pipeline.yml/badge.svg)

Pipeline de dados de ponta a ponta sobre o dado aberto da ANATEL: **48,4 milhões de linhas** de acessos de banda larga fixa (jan/2019 a out/2026), por município, empresa e meio de acesso. Ingestão incremental, bronze em Parquet, modelos em camadas com dbt, 42 testes de dado, orquestração semanal no GitHub Actions e painel em React. Custo: zero.

Painel: **[hugonazario.com/banda-larga](https://hugonazario.com/banda-larga/)**

[![Painel](docs/painel.png)](https://hugonazario.com/banda-larga/)

> Peça do portfólio de **Hugo Nazário**. Os outros projetos estão em **[hugonazario.com](https://hugonazario.com/)**.

**A pergunta:** quem está ligando o Brasil em fibra, e onde o mercado ainda é de uma empresa só.

| O que o dado mostrou (ago/2026, último mês completo) | |
|---|---|
| Acessos de banda larga fixa | **58,9 mi** |
| Fatia da fibra | **19,3%** em jan/2019 → **81,2%** |
| Fatia dos provedores de pequeno porte | **36,2%** em jan/2019 → **57,6%** |
| Municípios com mercado concentrado (HHI > 2.500) | **85%** (4.763 de 5.571) |
| Diferença entre o gold e o total oficial da ANATEL | **0** em todos os 94 meses |

## Arquitetura

```
ANATEL (zip 1,07 GB, 27 arquivos, mensal)
   │  índice do zip por faixa de bytes (3 KB); só baixa o arquivo cujo CRC mudou
   ▼
bronze/  Parquet, todas as colunas em texto + rastreio (_arquivo, _crc, _versao_esquema)
   │  contrato de esquema por versão de layout; troca atômica; manifesto
   ▼
dbt (DuckDB)
   staging        tipos, vírgula decimal, CNPJ normalizado          (views)
   intermediate   prestadora conformada, fato mês × município       (tabelas)
   marts          5 tabelas com contrato de coluna                  (tabelas)
   │  42 testes: grão, faixas, valores aceitos, reconciliação com o total oficial,
   │  série sem buraco, participações fecham 100%, HHI na escala certa
   ▼
app/dados/  5 Parquet (~420 KB) versionados
saida/      banda-larga.json e malha.bin (1 MB) ─┐
observabilidade/run_log.json ───────────────────┴─► página estática em React
```

## Decisões de engenharia

**Baixar só o que mudou, sem baixar o zip.** O formato zip guarda no fim um índice com o CRC de cada arquivo, e o servidor da ANATEL aceita pedido por faixa de bytes. [`pipeline/zip_remoto.py`](pipeline/zip_remoto.py) é um arquivo "de mentira" (com `seek` e `read` sobre requisições `Range`) que o `zipfile` da biblioteca padrão usa sem saber que está na rede. Resultado: ler o índice custa 3 KB e 0,6 s; um mês novo baixa ~120 MB em vez de 1,07 GB. Se o servidor parar de responder 206, a leitura para com erro em vez de corromper o zip em silêncio.

**Bronze é a fonte em Parquet, nada mais.** Toda coluna entra como texto. Conversão, limpeza e regra ficam no dbt, onde cada uma tem teste. A bronze só faz uma checagem: o cabeçalho tem que ser um layout conhecido.

**Contrato de esquema.** A ANATEL já mudou o layout uma vez: 2021 ganhou Velocidade, Tipo de Pessoa e Tipo de Produto. Os dois layouts convivem na bronze (`_versao_esquema`) e a staging unifica. Um terceiro layout para a carga com `MudancaDeEsquema` antes de publicar coluna trocada, e a bronze anterior fica intacta (teste `test_layout_desconhecido_para_a_carga_e_preserva_a_bronze_anterior`).

**Reconciliação com uma fonte independente.** A ANATEL publica à parte o total de acessos do Brasil por mês. O teste [`reconciliacao_com_total_oficial`](dbt/tests/reconciliacao_com_total_oficial.sql) compara esse total com a staging e com o mart, depois de todos os joins. Join que perde ou duplica linha reprova o build.

**Mês provisório não vira retrato.** A ANATEL publica o mês novo antes de todas as prestadoras reportarem e completa depois: set/2026 saiu com 10.054 prestadoras e, um mês depois, tinha 10.653. Tirar o retrato do mês mais novo mostrava uma queda dos pequenos que era só atraso de entrega. [`int_mes_referencia`](dbt/models/intermediate/int_mes_referencia.sql) escolhe o último mês com pelo menos 98% das prestadoras; os mais novos entram na série marcados como provisórios, e um teste impede que o retrato saia deles.

**Unidade de concorrência.** Para o HHI, empresa com grupo econômico concorre pelo grupo (Claro, Vivo, Oi). Sem grupo, a ANATEL junta ~10 mil provedores sob "OUTROS"; tratar isso como uma empresa inventaria o maior concorrente do país. Cada provedor sem grupo concorre pela **raiz do CNPJ**, para matriz e filiais não contarem como concorrentes diferentes. A tabela de marcas é um seed do dbt.

## O que os testes pegaram na fonte

Achados da primeira carga, cada um virou regra documentada no código:

| Achado | Quem pegou | O que mudou |
|---|---|---|
| ~750 mil linhas de município totalmente vazias no arquivo de densidade | teste de grão | staging descarta e documenta |
| 2,6 mi de acessos com meio "Indeterminado", só de jan a mai/2021 | alerta de valores aceitos | virou valor conhecido, com data |
| 3 CNPJs da Oi (5,2 mi de acessos) reclassificados de pequeno para grande porte em jan/2022 | inspeção da série (queda de 12 pontos num mês) | a série usa a classificação atual para todos os meses |
| 23 CNPJs da mesma empresa contando como 23 concorrentes | conferência do HHI | agrupamento pela raiz do CNPJ |
| Provedor que pula um mês de declaração: Mateus Leme (MG) foi de 15,7 mil para 6,2 mil acessos e voltou | EDA dos saltos mensais por cidade | cidade a mais de 25% da mediana de 6 meses sai marcada como instável (786 em ago/2026) |
| Chip de máquina (M2M) contando como cliente: uma empresa era "dona" de Urupês (SP) com 16 mil deles | leitura da lista de cidades | M2M fora do retrato municipal; o total do país mantém, para bater com o oficial |
| Lagoa Mirim e Lagoa dos Patos como município em out/2026 | contagem de códigos | mês provisório, não entra no retrato |
| "Densidade" é por 100 habitantes, não por domicílio | conferência contra o valor do Brasil (27,2) | descrição corrigida no modelo |

## Auditoria

[`auditoria.py`](auditoria.py) refaz os números publicados a partir da bronze, sem dbt nem warehouse: total, fibra, porte, líder, HHI e leitura instável de cada um dos 5.571 municípios. São **16 conferências, todas batendo**. Roda no pipeline semanal, e se uma falhar nada é publicado. Resultado em [`observabilidade/auditoria.json`](observabilidade/auditoria.json).

## Observabilidade

Toda execução, boa ou ruim, grava uma linha em [`observabilidade/run_log.json`](observabilidade/run_log.json): duração por etapa, MB baixados, arquivos novos, linhas na bronze, testes, diferença para o total oficial e dias desde o dado mais novo. Execução que falha grava a linha com o erro antes de sair com código 1.

A página do projeto mostra a última execução. Para quem prefere Grafana, há um painel opcional que lê esse arquivo pelo plugin Infinity, sem banco. Ele é código ([`tools/gerar_painel_grafana.py`](tools/gerar_painel_grafana.py) gera o JSON). Para rodar local:

```bash
docker compose -f observabilidade/grafana/docker-compose.yml up -d
python -m http.server 8700 --directory observabilidade
# http://localhost:3300/d/banda-larga-pipeline?var-fonte=http://host.docker.internal:8700/run_log.json
```

## Como rodar

```bash
python -m venv .venv && .venv/Scripts/activate      # Linux/mac: source .venv/bin/activate
pip install -r requirements.txt

python -m pipeline            # ingestão incremental → dbt build → publicação (~1 min com a bronze pronta)
python -m pytest -q           # testes da ingestão e da malha
```

A primeira execução baixa os arquivos de 2019 em diante (~816 MB comprimidos) e leva alguns minutos. Para desenvolver sem rede, `BL_ZIP_LOCAL=caminho/do/zip` lê um zip já baixado.

## Estrutura

```
auditoria.py        segunda conta, independente do pipeline
pipeline/           ingestão (zip remoto, bronze, manifesto), orquestração, publicação
dbt/                staging, intermediate, marts, seeds, testes genéricos e singulares
app/                marts publicados + malha do IBGE
saida/              arquivos que o site lê
observabilidade/    run_log.json + Grafana (provisionamento, painel, docker compose)
tests/              testes da malha e da ingestão (carga incremental, CRC, esquema, arquivo removido)
.github/workflows/  pipeline semanal e CI (pytest, dbt parse, pip-audit, gitleaks)
```

## Limites

- A ANATEL publica com cerca de dois meses de atraso, e o mês só fecha um ou dois meses depois disso.
- O porte vem do cadastro da ANATEL. A série usa a classificação atual para todos os meses: um provedor que cresceu e virou grande porte aparece como grande desde 2019.
- O HHI é calculado por município sobre acessos, não sobre receita, e não separa mercados por velocidade.
- A malha municipal do IBGE tem 5.570 municípios e a ANATEL informa 5.571 códigos; o que fica sem polígono é Boa Esperança do Norte (MT), criado depois da malha: fora do mapa, dentro da tabela.

Fonte: ANATEL, [dados abertos](https://www.anatel.gov.br/dadosabertos/paineis_de_dados/acessos/), painel "Acessos — Banda Larga Fixa". Malha municipal: IBGE.
