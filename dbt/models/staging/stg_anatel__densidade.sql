-- Acessos por 100 habitantes, como a ANATEL calcula (Brasil, set/2026 = 27,2). Fica só o nível município;
-- UF e Brasil se recalculam a partir dele quando preciso.
select
    make_date(ano::int, mes::int, 1)                       as competencia,
    lpad(trim(codigo_ibge), 7, '0')                        as cod_municipio,
    try_cast(replace(densidade, ',', '.') as double)       as densidade
from {{ source('anatel', 'densidade') }}
where nivel_geografico_densidade = 'Municipio'
  -- A fonte traz ~750 mil linhas de município totalmente vazias (só ano, mês e
  -- nível; achado pelo teste de grão na primeira carga). Sem código não há o
  -- que ligar: saem aqui.
  and codigo_ibge is not null
