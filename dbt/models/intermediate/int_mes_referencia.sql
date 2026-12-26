-- Último mês em que dá para confiar no retrato.
-- A ANATEL publica o mês novo antes de todas as prestadoras reportarem e completa
-- depois: set/2026 saiu com 10.054 prestadoras e 58,2 mi de acessos em novembro, e em
-- dezembro já tinha 10.653 e 58,8 mi. Mês com menos de {{ var('cobertura_minima') }} do
-- pico de prestadoras dos 12 meses anteriores é provisório: aparece na série, marcado,
-- mas nenhum retrato (município, estado, empresa) é tirado dele.
with meses as (
    select competencia, count(distinct cnpj) as prestadoras
    from {{ ref('int_acessos_municipio_mensal') }} group by 1
),
cobertura as (
    select *, prestadoras / max(prestadoras) over (order by competencia rows between 12 preceding and current row) as cobertura
    from meses
)
select max(competencia) as competencia from cobertura where cobertura >= {{ var('cobertura_minima') }}
