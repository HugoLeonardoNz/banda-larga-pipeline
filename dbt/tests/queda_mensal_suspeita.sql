{{ config(severity = 'warn') }}
-- Base de banda larga não cai 5% de um mês para o outro. Se cair, ou a fonte
-- publicou o mês pela metade ou alguma carga perdeu arquivo: alerta, sem
-- derrubar a carga (a decisão de publicar é de quem olha o alerta).
select competencia, acessos, anterior, acessos::double / anterior - 1 as variacao
from (
    select competencia, acessos, lag(acessos) over (order by competencia) as anterior
    from {{ ref('mart_brasil_mensal') }}
)
where anterior is not null
  and acessos::double / anterior - 1 < -{{ var('queda_maxima_mensal') }}
