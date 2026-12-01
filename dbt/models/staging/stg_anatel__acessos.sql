-- Uma linha da ANATEL, tipada. Nada é agregado ou descartado aqui: a soma
-- desta view por mês tem que bater com o total oficial (teste
-- reconciliacao_com_total_oficial).
with fonte as (
    select * from {{ source('anatel', 'acessos') }}
)

select
    make_date(ano::int, mes::int, 1)                         as competencia,
    upper(trim(uf))                                           as uf,
    lpad(trim(codigo_ibge_municipio), 7, '0')                 as cod_municipio,
    trim(municipio)                                           as municipio,
    lpad(regexp_replace(cnpj, '[^0-9]', '', 'g'), 14, '0')    as cnpj,
    trim(empresa)                                             as empresa,
    upper(trim(grupo_economico))                              as grupo_economico,
    trim(porte_da_prestadora)                                 as porte,
    trim(meio_de_acesso)                                      as meio_acesso,
    upper(trim(tecnologia))                                   as tecnologia,
    trim(faixa_de_velocidade)                                 as faixa_velocidade,
    -- Velocidade só existe a partir de 2021 (layout v2) e vem com vírgula decimal.
    try_cast(replace(velocidade, ',', '.') as double)         as velocidade_mbps,
    trim(tipo_de_pessoa)                                      as tipo_pessoa,
    trim(tipo_de_produto)                                     as tipo_produto,
    acessos::bigint                                           as acessos,
    _arquivo,
    _versao_esquema
from fonte
