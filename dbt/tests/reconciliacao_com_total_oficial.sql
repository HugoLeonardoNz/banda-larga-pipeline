-- O que entrou no pipeline tem que somar o que a ANATEL diz que existe.
-- Compara a staging (linha a linha da fonte) e o mart (depois de todos os
-- joins) com o total oficial publicado à parte. Join que perde ou duplica
-- linha aparece aqui antes de aparecer no painel.
with stg as (
    select competencia, sum(acessos) as acessos
    from {{ ref('stg_anatel__acessos') }}
    group by competencia
)

select
    o.competencia,
    o.acessos_oficial,
    s.acessos  as acessos_staging,
    m.acessos  as acessos_mart
from {{ ref('stg_anatel__total_oficial') }} o
join {{ ref('mart_brasil_mensal') }} m using (competencia)
left join stg s using (competencia)
where abs(coalesce(s.acessos, 0) - o.acessos_oficial) > o.acessos_oficial * {{ var('tolerancia_reconciliacao') }}
   or abs(m.acessos - o.acessos_oficial) > o.acessos_oficial * {{ var('tolerancia_reconciliacao') }}
