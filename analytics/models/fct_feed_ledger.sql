with balances as (
    select *, sum(kg) over w as closing_kg, sum(value_paise) over w as closing_paise,
           lead(step) over w is null as is_last
    from {{ source('ops','feed_move') }}
    window w as (partition by org_id, farm_id, store_id, item order by step)
)
select *, closing_kg - kg as opening_kg, closing_paise - value_paise as opening_paise,
       closing_paise / (100.0 * nullif(closing_kg,0)) as average_inr_per_kg,
       closing_paise / 100.0 as closing_inr
from balances
