select org_id, farm_id, source_id from {{ ref('fct_feed_ledger') }} l
where closing_kg < 0 or closing_paise < 0 or (closing_kg = 0 and closing_paise <> 0)
   or (not exists(select from {{ source('ops','feed_move') }} m
          where (m.org_id,m.farm_id,m.step)=(l.org_id,l.farm_id,l.step) and m.event_id is not null)
       and kind in ('issue','mill_input','count_adjustment')
        and value_paise is distinct from round(kg * opening_paise / nullif(opening_kg,0)))
union all
select org_id, farm_id, source_id from {{ ref('fct_mill') }}
where input_kg is distinct from output_kg + loss_kg or received_kg is distinct from output_kg
   or received_paise is distinct from ingredient_paise + conversion_paise
union all
select org_id, farm_id, source_id from {{ source('ops','feed_purchase') }} p
left join {{ source('ops','feed_move') }} m using (org_id,farm_id,source_id,item)
where m.kg is distinct from p.quantity * (case p.unit when 't' then 1000 else 1 end)
   or m.value_paise is distinct from round(m.kg*p.landed_inr_per_kg*100)
