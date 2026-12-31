-- Movement deltas are additive. Balances are snapshots and count variances are at observation time.
with moves as materialized (
    select org_id,farm_id,day,store_id,item,cost_key as valuation_group,lot_code,kg,value_paise,kind
    from {{ ref('fct_feed_carry') }}
    union all
    select org_id,farm_id,day,store_id,item,'@legacy',null,kg,value_paise,kind
    from {{ source('ops','feed_move') }} where event_id is null
), dates as (
    select org_id,farm_id,day from {{ source('ops','cycle_day') }}
    union select org_id,farm_id,day from moves where day is not null
    union select org_id,farm_id,day from {{ source('ops','feed_event') }}
    union select org_id,farm_id,day from {{ source('ops','feed_count') }}
), calendar as (
    select org_id,farm_id,first_day+n as day
    from (select org_id,farm_id,min(day) as first_day,max(day) as last_day
          from dates group by org_id,farm_id) bounds
    cross join lateral generate_series(0,last_day-first_day) n
), accounts as (
    select org_id,farm_id,day,store_id,item,valuation_group,kg,value_paise,kind from moves
    union all
    -- A physical count may precede the first movement or refer to an idle, empty store.
    select org_id,farm_id,day,store_id,item,'@legacy',null,null,'count'
    from {{ source('ops','feed_count') }}
), groups as (
    select org_id,farm_id,store_id,item,valuation_group,
           case when count(*) filter(where day is null)=0 then min(day) end as starts,
           sum(kg) filter(where day is null) as prior_kg,
           sum(value_paise) filter(where day is null) as prior_paise,
           bool_or(kind='hopper_in') as equipment
    from accounts group by org_id,farm_id,store_id,item,valuation_group
), changes as (
    select org_id,farm_id,day,store_id,item,valuation_group,sum(kg) as change_kg,sum(value_paise) as change_paise,
           sum(kg) filter(where kg>0) as in_kg,sum(kg) filter(where kg<0) as out_kg,
           array_agg(distinct lot_code order by lot_code) filter(where lot_code is not null) as movement_lots
    from moves where day is not null group by org_id,farm_id,day,store_id,item,valuation_group
), readings as (
    -- Count source IDs are observations, never additional stock movements.
    -- No reliable intraday order is available. Surface conflicting readings for review.
    select org_id,farm_id,day,store_id,item,'@legacy' as valuation_group,
           case when min(observed_kg)=max(observed_kg) and min(book_kg)=max(book_kg)
                then min(observed_kg) end as observed_kg,
           case when min(observed_kg)=max(observed_kg) and min(book_kg)=max(book_kg)
                then min(observed_kg)-min(book_kg) end as difference,
           case when min(observed_kg)=max(observed_kg) and min(book_kg)=max(book_kg)
                then 'physical count' else 'conflicting counts' end as evidence,
           array_agg(source_id order by source_id collate "C") as count_ids
    from {{ source('ops','feed_count') }}
    group by org_id,farm_id,day,store_id,item
    union all
    select org_id,farm_id,day,'@equipment:'||shed,'equipment-mix','@average',equipment_close_kg,
           null,'equipment observation',null
    from {{ ref('fct_feed_daily') }} where equipment_close_kg is not null
    union all
    select org_id,farm_id,day,shed,item,case when policy='traced' then lot_code else '@average' end,
           sum(closing_kg),null,'bag count',null
    from {{ ref('fct_feed_lot_day') }} join {{ source('ops','feed_lot') }} using(org_id,farm_id,lot_code,item)
    where closing_kg is not null group by 1,2,3,4,5,6
), observations as materialized (
    select org_id,farm_id,day,store_id,item,valuation_group,
           case when count(*)=1 then max(observed_kg) end as observed_kg,
           case when count(*)=1 then max(difference) end as difference,
           case when count(*)=1 then max(evidence) else 'conflicting counts' end as evidence,
           max(count_ids) as count_ids
    from readings group by org_id,farm_id,day,store_id,item,valuation_group
), running as (
    select org_id,farm_id,day,store_id,item,valuation_group,equipment,movement_lots,
           coalesce(change_kg,0) as change_kg,coalesce(change_paise,0) as change_paise,
           coalesce(in_kg,0) as in_kg,coalesce(out_kg,0) as out_kg,
           coalesce(prior_kg,0)+sum(coalesce(change_kg,0)) over w as closing_kg,
           coalesce(prior_paise,0)+sum(coalesce(change_paise,0)) over w as closing_paise,
           max(day) filter(where change_kg is not null) over w as last_movement_day,
           max(day) filter(where evidence is not null) over w as observation_day,
           observed_kg,difference,evidence,count_ids
    from groups join calendar using(org_id,farm_id)
    left join changes using(org_id,farm_id,day,store_id,item,valuation_group)
    left join observations using(org_id,farm_id,day,store_id,item,valuation_group)
    where starts is null or day>=starts
    window w as (partition by org_id,farm_id,store_id,item,valuation_group order by day)
), snapshots as (
    select *, observed_kg-closing_kg as closing_difference from running
)
select org_id,farm_id,day,store_id,item,valuation_group,
       case when left(valuation_group,1)<>'@' then valuation_group end as lot_code,movement_lots,
       closing_kg-change_kg as opening_kg,in_kg,out_kg,change_kg,closing_kg,
       (closing_paise-change_paise)/100.0 as opening_inr,change_paise/100.0 as change_inr,closing_paise/100.0 as closing_inr,
       last_movement_day,observation_day,max(evidence) over w as observation_kind,
       max(observed_kg) over w as last_observed_kg,
       max(coalesce(difference,closing_difference)) over w as observed_variance_kg,
       case when observation_day=day then observed_kg end as observed_today_kg,
       equipment and (observation_day is null or observation_day<last_movement_day or
                      coalesce(max(closing_difference) over w,0)<>0) as unresolved_equipment,
       case when equipment and (observation_day is null or observation_day<last_movement_day or
                      coalesce(max(closing_difference) over w,0)<>0) then closing_kg end as unresolved_book_kg,
       max(count_ids) over w as count_ids,
       coalesce(max(evidence) over w='conflicting counts',false) as observation_conflict
from snapshots window w as (partition by org_id,farm_id,store_id,item,valuation_group,observation_day)
