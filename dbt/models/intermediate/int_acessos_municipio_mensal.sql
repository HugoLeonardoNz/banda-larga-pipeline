-- Fato no grão que os marts usam: mês × município × prestadora × meio de acesso.
-- Some a faixa de velocidade, a tecnologia, o tipo de pessoa e o de produto.
select
    a.competencia,
    a.uf,
    a.cod_municipio,
    a.cnpj,
    p.concorrente_id,
    -- Porte ATUAL da prestadora, aplicado à série inteira. A primeira versão
    -- usava o porte da época e a série de provedores pequenos caía 12 pontos
    -- de dez/2021 para jan/2022. Não era mercado: a ANATEL reclassificou três
    -- CNPJs da Oi (5,2 mi de acessos) de Pequeno para Grande Porte naquele mês.
    -- Uma classificação só, para todos os meses, faz a série medir mercado.
    p.porte,
    a.meio_acesso,
    -- Chip em máquina (rastreador, medidor, maquininha), não cliente de internet.
    coalesce(a.tipo_produto = 'M2M', false)              as m2m,
    sum(a.acessos)                                       as acessos,
    sum(a.acessos) filter (where a.velocidade_mbps >= 100) as acessos_100mbps_mais
from {{ ref('stg_anatel__acessos') }} a
join {{ ref('int_prestadoras') }} p using (cnpj)
group by all
