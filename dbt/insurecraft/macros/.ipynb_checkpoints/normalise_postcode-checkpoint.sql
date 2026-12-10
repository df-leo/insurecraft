{# Upper-case, remove whitespace, re-insert the space before the last three characters, validate.
   The SQL twin of normalise_postcode() in week 3's transform.py. Invalid or blank becomes null. #}
{% macro normalise_postcode(column) -%}
    case
        when length(upper(regexp_replace(coalesce({{ column }}, ''), '\s', '', 'g'))) between 5 and 7
         and left(upper(regexp_replace({{ column }}, '\s', '', 'g')), length(upper(regexp_replace({{ column }}, '\s', '', 'g'))) - 3)
             || ' ' || right(upper(regexp_replace({{ column }}, '\s', '', 'g')), 3)
             ~ '^[A-Z]{1,2}[0-9][A-Z0-9]? [0-9][A-Z]{2}$'
        then left(upper(regexp_replace({{ column }}, '\s', '', 'g')), length(upper(regexp_replace({{ column }}, '\s', '', 'g'))) - 3)
             || ' ' || right(upper(regexp_replace({{ column }}, '\s', '', 'g')), 3)
    end
{%- endmacro %}
