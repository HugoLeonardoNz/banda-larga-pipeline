-- Os maiores concorrentes do país mês a mês. Fica o top 10 da última
-- competência com a série inteira; o resto entra somado em duas linhas
-- (demais grandes e demais pequenos), e a soma do mês continua fechando
-- com o total.
{% set ultima %}(select max(competencia) from {{ ref('int_acessos_municipio_mensal') }}){% endset %}

with por_concorrente as (
    select
        competencia,
        concorrente_id,
        sum(acessos)                                  as acessos,
        arg_max(porte, acessos)                       as porte
    from {{ ref('int_acessos_municipio_mensal') }}
    group by all
),

top as (
    select concorrente_id
    from por_concorrente
    where competencia = {{ ultima }}
    order by acessos desc
    limit 10
),

nomes as (select distinct concorrente_id, concorrente_nome from {{ ref('int_prestadoras') }})

select
    m.competencia,
    case when t.concorrente_id is not null then n.concorrente_nome
         when m.porte = 'Pequeno Porte' then 'Demais provedores pequenos'
         else 'Demais grandes' end                                as concorrente,
    bool_or(t.concorrente_id is not null)                         as top10,
    sum(m.acessos)                                                as acessos,
    sum(sum(m.acessos)) over (partition by m.competencia)         as acessos_mes,
    sum(m.acessos) / sum(sum(m.acessos)) over (partition by m.competencia) as participacao
from por_concorrente m
left join top t using (concorrente_id)
left join nomes n using (concorrente_id)
group by 1, 2
