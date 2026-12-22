with actual as (
    select org_id, farm_id, batch_id as source_id,
        -sum(kg) filter (where kind='mill_input') as input_kg,
        -sum(value_paise) filter (where kind='mill_input') as ingredient_paise,
        sum(kg) filter (where kind='mill_output') as received_kg,
        sum(value_paise) filter (where kind='mill_output') as received_paise
    from {{ source('ops','feed_move') }} where batch_id is not null
    group by org_id, farm_id, batch_id
)
select *, received_paise / 100.0 as mill_output_value_inr,
       received_paise / (100.0 * output_kg) as mill_output_inr_per_kg
from {{ source('ops','mill_batch') }} left join actual using (org_id, farm_id, source_id)
