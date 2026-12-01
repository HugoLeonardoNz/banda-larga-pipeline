-- Município com um único concorrente tem HHI 10.000 e líder com 100%; a
-- recíproca também vale. Prova de que o HHI está sendo calculado na escala certa.
select cod_municipio, concorrentes, hhi, share_lider
from {{ ref('mart_municipios') }}
where (concorrentes = 1) <> (hhi = 10000)
   or (concorrentes = 1 and abs(share_lider - 1) > 1e-9)
