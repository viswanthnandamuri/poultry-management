-- One feeding opportunity per occupied shed. The last rearing issue precedes the transfer.
with positions as materialized (
    select org_id,farm_id,shed,flock,day,kind,step,live_birds
    from {{ source('ops','bird_position') }} where day is not null
), at_feed as (
    select distinct on (d.org_id,d.farm_id,d.day,p.shed,d.flock)
           d.org_id,d.farm_id,d.day,p.shed,d.flock,p.live_birds
    from {{ source('ops','cycle_day') }} d join positions p using(org_id,farm_id,flock)
    where d.phase='rearing' and (p.day<d.day or (p.day=d.day and p.kind<>'transfer'))
    order by d.org_id,d.farm_id,d.day,p.shed,d.flock,p.step desc
), expected as (
    select org_id,farm_id,day,shed,flock,live_birds,'rearing'::text as stage
    from at_feed where live_birds>0
    union all
    select org_id,farm_id,day,shed,flock,live_birds,'lay'
    from {{ source('ops','flock_release') }}
), eggs as (
    select org_id,farm_id,day,shed,flock,count(distinct slot) as sessions,
           sum(eggs) as collected_eggs,sum(eggs) filter(where commercial) as commercial_eggs
    from {{ source('ops','collection') }} join {{ source('ops','collection_line') }} using(org_id,farm_id,source_id)
    join {{ source('ops','grade') }} using(org_id,farm_id,grade)
    group by org_id,farm_id,day,shed,flock
), sources as (
    select org_id,farm_id,day,shed,flock,
           sum(-kg) as direct_kg,bool_and(item in ('ready','milled')) as known_mix,
           -sum(kg) filter(where item='ready') as purchased_kg,
           -sum(kg) filter(where item='milled') as milled_kg
    from {{ source('ops','feed_move') }} where kind='issue'
    group by org_id,farm_id,day,shed,flock
), lots as (
    select org_id,farm_id,day,shed,flock,revision,array_agg(lot_code order by lot_code collate "C") as lot_codes,
           sum(loaded_kg) filter(where purchase_id is not null) as purchased_kg,
           sum(loaded_kg) filter(where batch_id is not null) as milled_kg
    from {{ ref('fct_feed_lot_day') }} join {{ source('ops','feed_lot') }} using (org_id,farm_id,lot_code,item)
    group by org_id,farm_id,day,shed,flock,revision
), combined as (
    select org_id,farm_id,day,shed,flock,stage,live_birds,stage is not null as expected,
           basis is not null as observed,basis,revision,lot_codes,opening_kg,delivered_kg,delivered_paise/100.0 as delivered_inr,
           closing_kg,loaded_kg,loaded_paise/100.0 as loaded_inr,equipment_open_kg,equipment_close_kg,
           used_kg,used_paise/100.0 as use_inr,cost_kg,cost_paise/100.0 as selected_inr,
           coalesce(provisional,false) as provisional,
           coalesce(incomplete,true) or cost_paise is null or cost_kg is null as incomplete,
           case when stage='lay' and sessions=2 then collected_eggs end as collected_eggs,
           case when stage='lay' and sessions=2 then commercial_eggs end as commercial_eggs,
           s.direct_kg,
           case when s.known_mix then coalesce(s.purchased_kg,0)
                when basis in ('count_load','logged_load') and problem is null then coalesce(l.purchased_kg,0) end as purchased_kg,
           case when s.known_mix then coalesce(s.milled_kg,0)
                when basis in ('count_load','logged_load') and problem is null then coalesce(l.milled_kg,0) end as milled_kg,
           nullif(concat_ws(' | ',
             case when stage is null then 'Unexpected feed row' when basis is null then 'Missing occupied shed-day' end,
             problem,case when basis='delivery_proxy' then 'Delivery only'
                          when provisional then 'Provisional charge' end,
             case when cost_kg is null then 'Missing cost quantity' when cost_paise is null then 'Missing cost'
                  when cost_kg=0 then 'Zero cost kg' end,
             case when used_kg is null then 'Use unknown' when used_paise is null then 'Use unpriced' end,
             case when live_birds=0 then 'Zero live birds' end,
             case when stage='lay' and sessions is distinct from 2 then 'Missing collection'
                  when stage='lay' and commercial_eggs is null then 'Missing commercial eggs'
                  when stage='lay' and commercial_eggs=0 then 'Zero commercial eggs' end),'') as review_reason
    from expected full join {{ ref('fct_feed_daily') }} using(org_id,farm_id,day,shed,flock)
    left join eggs using(org_id,farm_id,day,shed,flock)
    left join sources s using(org_id,farm_id,day,shed,flock)
    left join lots l using(org_id,farm_id,day,shed,flock,revision)
)
select *, selected_inr/nullif(cost_kg,0) as selected_inr_per_kg,
          used_kg*1000.0/nullif(live_birds,0) as use_g_per_bird,
          selected_inr/nullif(commercial_eggs,0) as feed_inr_per_commercial_egg,
          used_kg*12.0/nullif(commercial_eggs,0) as use_kg_per_dozen
from combined
