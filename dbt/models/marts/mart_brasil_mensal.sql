-- Série nacional: quanto do Brasil já está em fibra e quanto está com os
-- provedores pequenos. Leva junto o total oficial e a diferença, para o painel
-- mostrar a reconciliação na tela.
with base as (
    select
        competencia,
        sum(acessos)                                              as acessos,
        sum(acessos) filter (where meio_acesso = 'Fibra')         as acessos_fibra,
        sum(acessos) filter (where porte = 'Pequeno Porte')       as acessos_pequeno_porte,
        sum(acessos_100mbps_mais)                                 as acessos_100mbps_mais,
        count(distinct cnpj)                                      as prestadoras,
        count(distinct cod_municipio)                             as municipios
    from {{ ref('int_acessos_municipio_mensal') }}
    group by competencia
)

select
    b.competencia,
    b.acessos,
    b.acessos_fibra,
    b.acessos_fibra / b.acessos                                    as pct_fibra,
    b.acessos_pequeno_porte,
    b.acessos_pequeno_porte / b.acessos                            as pct_pequeno_porte,
    -- velocidade só é informada a partir de 2021; antes disso fica nulo, não zero
    case when b.competencia >= date '2021-01-01'
         then b.acessos_100mbps_mais / b.acessos end              as pct_100mbps_mais,
    b.prestadoras,
    b.municipios,
    o.acessos_oficial,
    b.acessos - o.acessos_oficial                                  as diferenca_oficial,
    b.competencia > (select competencia from {{ ref('int_mes_referencia') }}) as provisorio
from base b
left join {{ ref('stg_anatel__total_oficial') }} o using (competencia)
