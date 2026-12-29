-- Legacy shape and item totals. Within bagged histories event time precedes insertion order.
with balances as (
    select org_id,farm_id,m.source_id,m.item,m.store_id,m.step,m.day,m.kind,m.shed,m.flock,
           m.purchase_id,m.batch_id,m.kg,m.value_paise,m.recorded_at,m.actor,
           sum(kg) over w as closing_kg, sum(value_paise) over w as closing_paise,
           lead(step) over w is null as is_last
    from {{ source('ops','feed_move') }} m left join {{ source('ops','feed_event') }} e
        using (org_id,farm_id,event_id)
    window w as (partition by org_id,farm_id,store_id,item order by
                 event_at nulls first,event_id collate "C",leg,step)
)
select *, closing_kg - kg as opening_kg, closing_paise - value_paise as opening_paise,
       closing_paise / (100.0 * nullif(closing_kg,0)) as average_inr_per_kg,
       closing_paise / 100.0 as closing_inr
from balances
