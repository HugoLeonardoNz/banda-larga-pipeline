-- Todo mês entre o primeiro e o último tem que existir. Um mês faltando faz a
-- linha do gráfico ligar dois pontos e esconder o buraco.
with meses as (
    select unnest(generate_series(min(competencia), max(competencia), interval 1 month))::date as competencia
    from {{ ref('mart_brasil_mensal') }}
)
select m.competencia
from meses m
left join {{ ref('mart_brasil_mensal') }} b using (competencia)
where b.competencia is null
