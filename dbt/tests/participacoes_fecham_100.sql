-- Em cada mês as fatias de concorrente e de meio de acesso somam 100%.
select 'concorrentes' as mart, competencia, sum(participacao) as soma
from {{ ref('mart_concorrentes') }} group by competencia
having abs(sum(participacao) - 1) > 1e-9
union all
select 'meio_acesso', competencia, sum(participacao)
from {{ ref('mart_meio_acesso_mensal') }} group by competencia
having abs(sum(participacao) - 1) > 1e-9
