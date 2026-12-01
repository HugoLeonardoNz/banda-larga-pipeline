select
    competencia,
    uf,
    sum(acessos)                                                         as acessos,
    sum(acessos) filter (where meio_acesso = 'Fibra') / sum(acessos)     as pct_fibra,
    sum(acessos) filter (where porte = 'Pequeno Porte') / sum(acessos)   as pct_pequeno_porte
from {{ ref('int_acessos_municipio_mensal') }}
group by competencia, uf
