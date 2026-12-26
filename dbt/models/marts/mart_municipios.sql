-- Retrato de cada município na última competência: tamanho, fibra, quem
-- lidera e quão concentrado é o mercado (HHI, de 0 a 10.000).
--
-- Faixas do HHI no guia de concentração do CADE e do DoJ americano: abaixo de
-- 1.500 é competitivo, de 1.500 a 2.500 é moderado, acima de 2.500 é concentrado.
--
-- Sem M2M: em Urupês (SP) uma empresa de chip para máquina declarava 16 mil dos 19,7 mil
-- acessos e saía como dona da cidade. O total do país mantém M2M, para bater com o oficial.
{% set ultima %}(select competencia from {{ ref('int_mes_referencia') }}){% endset %}

with fato as (
    select * from {{ ref('int_acessos_municipio_mensal') }}
    where competencia in ({{ ultima }}, {{ ultima }} - interval 12 month) and not m2m
),

atual as (select * from fato where competencia = {{ ultima }}),

por_concorrente as (
    select cod_municipio, concorrente_id, sum(acessos) as acessos
    from atual
    group by all
),

shares as (
    select
        *,
        acessos / sum(acessos) over (partition by cod_municipio) as share,
        row_number() over (partition by cod_municipio order by acessos desc, concorrente_id) as posicao
    from por_concorrente
    where acessos > 0
),

concentracao as (
    select
        cod_municipio,
        round(sum(power(share * 100, 2)))::int                    as hhi,
        count(*)                                                  as concorrentes,
        max(share) filter (where posicao = 1)                     as share_lider,
        max(concorrente_id) filter (where posicao = 1)            as lider_id
    from shares
    group by cod_municipio
),

totais as (
    select
        cod_municipio,
        any_value(uf)                                                                        as uf,
        sum(acessos) filter (where competencia = {{ ultima }})                               as acessos,
        sum(acessos) filter (where competencia < {{ ultima }})                               as acessos_12m_atras,
        sum(acessos) filter (where competencia = {{ ultima }} and meio_acesso = 'Fibra')     as acessos_fibra,
        sum(acessos) filter (where competencia = {{ ultima }} and porte = 'Pequeno Porte')   as acessos_pequeno_porte
    from fato
    group by cod_municipio
),

nomes as (
    select cod_municipio, arg_max(municipio, competencia) as municipio
    from {{ ref('stg_anatel__acessos') }}
    where competencia >= {{ ultima }} - interval 12 month
    group by cod_municipio
),

-- Provedor que pula um mês de declaração quase não mexe no país, mas derruba a cidade
-- onde ele é grande: Mateus Leme (MG) caiu de 15,7 mil para 6,2 mil acessos em jul/2026 e
-- voltou a 16,8 mil no mês seguinte. O número não é corrigido por conta própria:
-- a cidade longe da própria mediana dos seis meses anteriores sai marcada.
meses_anteriores as (
    select cod_municipio, median(acessos)::double as mediana_6m from (
        select cod_municipio, competencia, sum(acessos) as acessos from {{ ref('int_acessos_municipio_mensal') }}
        where competencia >= {{ ultima }} - interval 6 month and competencia < {{ ultima }} and not m2m group by all
    ) group by 1
),

lideres as (
    select distinct concorrente_id, concorrente_nome from {{ ref('int_prestadoras') }}
)

select
    t.cod_municipio,
    n.municipio,
    t.uf,
    {{ ultima }}                                                  as competencia,
    t.acessos,
    t.acessos_12m_atras,
    t.acessos::double / nullif(t.acessos_12m_atras, 0) - 1        as crescimento_12m,
    coalesce(t.acessos_fibra, 0)::double / t.acessos              as pct_fibra,
    coalesce(t.acessos_pequeno_porte, 0)::double / t.acessos      as pct_pequeno_porte,
    c.concorrentes,
    c.hhi,
    case when c.hhi < 1500 then 'Competitivo'
         when c.hhi <= 2500 then 'Moderado'
         else 'Concentrado' end                                    as faixa_concentracao,
    l.concorrente_nome                                            as lider,
    c.share_lider,
    d.densidade,
    a.mediana_6m                                                  as acessos_mediana_6m,
    coalesce(abs(t.acessos / a.mediana_6m - 1) > {{ var('salto_instavel') }}, false) as instavel
from totais t
join concentracao c using (cod_municipio)
left join nomes n using (cod_municipio)
left join meses_anteriores a using (cod_municipio)
left join lideres l on l.concorrente_id = c.lider_id
left join {{ ref('stg_anatel__densidade') }} d
       on d.cod_municipio = t.cod_municipio and d.competencia = {{ ultima }}
where t.acessos > 0
