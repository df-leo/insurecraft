{#
  One row per policy: rebuild clean_policyholders() from week 3 in SQL.
  Macros that already exist (see macros/): {{ tidy('product') }} and {{ normalise_postcode('postcode') }}.
  Put the name of the column you want to clean inside the brackets.
  raw_policyholders has a _source_row column: use it to keep the FIRST row for each policy_id.
  Output columns: policy_id, product, postcode. Names and dates of birth must not leave this model.

  This hint is a Jinja comment on purpose: dbt would run the macros inside an ordinary -- comment.
#}

select 1 as todo  -- TODO: replace this line
