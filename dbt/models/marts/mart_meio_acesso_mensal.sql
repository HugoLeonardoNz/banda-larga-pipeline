select
    competencia,
    meio_acesso,
    sum(acessos)                                                     as acessos,
    sum(acessos) / sum(sum(acessos)) over (partition by competencia) as participacao
from {{ ref('int_acessos_municipio_mensal') }}
group by competencia, meio_acesso
