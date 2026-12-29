-- Valuation grain is independent of physical label. Pool receipts change the rate on arrival.
select m.*, e.event_at,
       sum(kg) over w as stock_kg,sum(value_paise) over w as stock_paise,
       lead(m.leg) over w is null as is_last
from {{ source('ops','feed_move') }} m join {{ source('ops','feed_event') }} e using(org_id,farm_id,event_id)
window w as (partition by m.org_id,m.farm_id,m.store_id,m.item,m.cost_key
             order by e.event_at,m.event_id collate "C",m.leg)
