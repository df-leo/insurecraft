{# Trim and collapse internal whitespace: the SQL twin of tidy() in week 3's transform.py #}
{% macro tidy(column) -%}
    nullif(trim(regexp_replace({{ column }}, '\s+', ' ', 'g')), '')
{%- endmacro %}
