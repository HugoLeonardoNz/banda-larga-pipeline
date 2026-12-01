{# Valor fora de [minimo, maximo] reprova. Nulo passa (quem cobra nulo é not_null). #}
{% test entre(model, column_name, minimo, maximo) %}
select {{ column_name }}
from {{ model }}
where {{ column_name }} < {{ minimo }} or {{ column_name }} > {{ maximo }}
{% endtest %}

{# Combinação de colunas que tem que ser única (o grão declarado do modelo). #}
{% test grao(model, colunas) %}
select {{ colunas | join(', ') }}, count(*) as repeticoes
from {{ model }}
group by {{ colunas | join(', ') }}
having count(*) > 1
{% endtest %}

{# Texto que não casa com a expressão regular reprova. #}
{% test formato(model, column_name, regex) %}
select {{ column_name }}
from {{ model }}
where not regexp_full_match({{ column_name }}, '{{ regex }}')
{% endtest %}
