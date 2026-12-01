-- Dimensão de prestadora conformada: uma linha por CNPJ, com o nome, o grupo
-- e o porte da competência mais recente em que ela aparece. A mesma empresa
-- troca de nome e de porte ao longo dos anos; o fato guarda o CNPJ e o nome
-- vem daqui, sempre o atual.
--
-- `concorrente_id` é a unidade de concorrência usada no HHI:
--   1. Com grupo econômico, o grupo (Claro, Vivo, Oi...).
--   2. Sem grupo, a RAIZ do CNPJ (8 primeiros dígitos). A ANATEL junta os
--      ~10 mil provedores sem grupo sob "OUTROS"; tratar "OUTROS" como uma
--      empresa inventaria o maior concorrente do país. E tratar cada CNPJ
--      como empresa separaria matriz e filiais do mesmo provedor (achado na
--      primeira carga: 23 CNPJs de uma mesma empresa contando como 23
--      concorrentes no mesmo mercado).
with por_cnpj as (
    select
        cnpj,
        competencia,
        arg_max(empresa, acessos)          as empresa,
        arg_max(grupo_economico, acessos)  as grupo_economico,
        arg_max(porte, acessos)            as porte,
        sum(acessos)                       as acessos
    from {{ ref('stg_anatel__acessos') }}
    group by cnpj, competencia
),

ultima as (
    select * from por_cnpj
    qualify row_number() over (partition by cnpj order by competencia desc) = 1
),

com_concorrente as (
    select
        *,
        case when grupo_economico in ('OUTROS', '') or grupo_economico is null
             then 'RAIZ:' || left(cnpj, 8)
             else 'GRUPO:' || grupo_economico end    as concorrente_id
    from ultima
),

nome_concorrente as (
    -- Sem grupo, o concorrente leva o nome do CNPJ maior da raiz.
    select
        concorrente_id,
        case when concorrente_id like 'GRUPO:%' then any_value(grupo_economico)
             else upper(arg_max(empresa, acessos)) end   as nome_fonte
    from com_concorrente
    group by concorrente_id
)

select
    c.cnpj,
    c.empresa,
    c.grupo_economico,
    c.porte,
    c.concorrente_id,
    coalesce(m.marca, n.nome_fonte)                      as concorrente_nome,
    c.competencia                                        as ultima_competencia
from com_concorrente c
join nome_concorrente n using (concorrente_id)
left join {{ ref('marcas') }} m on m.nome_fonte = n.nome_fonte
