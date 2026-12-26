-- O retrato dos municípios não pode sair de um mês que a ANATEL ainda está completando.
select m.competencia from {{ ref('mart_municipios') }} m join {{ ref('mart_brasil_mensal') }} b using (competencia)
where b.provisorio limit 1
