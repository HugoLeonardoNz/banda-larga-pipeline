select
    make_date(ano::int, mes::int, 1) as competencia,
    acessos::bigint                  as acessos_oficial
from {{ source('anatel', 'total_oficial') }}
