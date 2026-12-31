-- One calendar period for one simulated history. Preaggregate every independent fact.
with feed as materialized (
    {{ feed_periods(false) }}
), cycle as materialized (
    select * from {{ ref('mart_cycle_daily') }}
), stock as (
    select org_id,farm_id,day,sum(unresolved_book_kg) as unresolved_equipment_kg,
           count(*) filter(where unresolved_equipment) as unresolved_stores,
           bool_or(observation_conflict) as count_conflict
    from {{ ref('mart_feed_stock_daily') }} group by org_id,farm_id,day
), outflows as (
    select org_id,farm_id,day,sum(eggs) filter(where reason like '%gift') as gifts,
           sum(eggs) filter(where reason='reject') as rejects,
           sum(eggs) filter(where reason='stock_loss') as lost
    from {{ source('ops','disposition') }} group by org_id,farm_id,day
), sold as (
    select org_id,farm_id,day,sum(eggs) as sold_eggs
    from {{ source('ops','dispatch') }} group by org_id,farm_id,day
), days as materialized (
    select d.org_id,d.farm_id,d.day,c.day as observed_day,d.week_start,d.week_end,d.month_start,d.month_end,
           c.phase,c.feed_incomplete,c.arrivals,c.deaths,c.sold_hens,c.corrections,c.all_eggs,c.commercial_eggs,
           c.production_cost_inr,c.sales_inr,c.cost_of_eggs_sold_inr,c.gross_profit_inr,c.unassigned_cost_inr,
           c.stock_loss_inr,c.spent_hen_income_inr,c.cash_inr,c.bank_inr,c.purchased_kg,c.purchased_inr,
           c.conversion_inr,c.mill_loss_kg,c.feed_adjustment_kg,c.feed_adjustment_inr,c.expense_inr,c.rearing_inr,
           c.release_inr,c.closing_birds,c.closing_feed_kg,c.closing_feed_inr,c.ending_egg_value_inr,c.remaining_pool_inr,c.receivable_inr,
           coalesce(sold_eggs,0) as sold_eggs,coalesce(gifts,0) as gift_eggs,
           coalesce(rejects,0) as reject_eggs,coalesce(lost,0) as stock_loss_eggs,
           sum(all_eggs-coalesce(sold_eggs,0)-coalesce(gifts,0)-coalesce(rejects,0)-coalesce(lost,0)) over w as closing_eggs,
           lag(closing_birds,1,0) over w as previous_birds,
           lag(closing_feed_kg,1,0) over w as previous_kg,
           lag(closing_feed_inr,1,0) over w as previous_feed_inr,
           lag(ending_egg_value_inr,1,0) over w as previous_egg_inr,
           lag(receivable_inr,1,0) over w as previous_ar,
           coalesce(unresolved_equipment_kg,0) as unresolved_equipment_kg,
           coalesce(unresolved_stores,0) as unresolved_stores,coalesce(count_conflict,false) as count_conflict
    from {{ ref('dim_farm_date') }} d
    left join cycle c using(org_id,farm_id,day)
    left join sold using(org_id,farm_id,day)
    left join outflows using(org_id,farm_id,day)
    left join stock using(org_id,farm_id,day)
    where d.day between d.cycle_start and d.cycle_end
    window w as (partition by d.org_id,d.farm_id order by d.day)
), buckets as (
    select d.*,p.* from days d {{ period_keys() }}
), flows as (
    select org_id,farm_id,period_type,period_start,period_end,
           min(observed_day) as first_day,max(observed_day) as cutoff_day,count(observed_day) as covered_days,
           count(observed_day)<>period_end-period_start+1 as is_partial,
           count(*)-count(observed_day) as missing_calendar_days,
           count(*) filter(where phase='lay') as laying_days,
           count(*) filter(where phase='settlement') as settlement_days,
           count(*) filter(where feed_incomplete) as feed_gap_days,
           count(*) filter(where count_conflict) as conflict_days,
           {% for col in ['arrivals','deaths','sold_hens','corrections','all_eggs','commercial_eggs','sold_eggs',
                          'gift_eggs','reject_eggs','stock_loss_eggs','production_cost_inr','sales_inr',
                          'cost_of_eggs_sold_inr','gross_profit_inr','unassigned_cost_inr','stock_loss_inr',
                          'spent_hen_income_inr','cash_inr','bank_inr','purchased_kg','purchased_inr','conversion_inr',
                          'mill_loss_kg','feed_adjustment_kg','feed_adjustment_inr','expense_inr','rearing_inr','release_inr'] %}
           case when count({{ col }})=count(*) then sum({{ col }}) end as {{ col }},
           {% endfor %}
           {% for col in ['closing_birds','closing_feed_kg','closing_feed_inr','closing_eggs','ending_egg_value_inr',
                          'remaining_pool_inr','receivable_inr','unresolved_equipment_kg','unresolved_stores'] %}
           (array_agg({{ col }} order by day desc) filter(where observed_day is not null))[1] as {{ col }},
           {% endfor %}
           (array_agg(previous_birds order by day))[1] as opening_birds,
           (array_agg(previous_kg order by day))[1] as opening_feed_kg,
           (array_agg(previous_feed_inr order by day))[1] as opening_feed_inr,
           (array_agg(previous_egg_inr order by day))[1] as opening_egg_value_inr,
           (array_agg(previous_ar order by day))[1] as opening_ar_inr
    from buckets group by org_id,farm_id,period_type,period_start,period_end
), combined as (
    select f.*,
           {% for col in ['expected_shed_days','observed_shed_days','absent_shed_days','unpriced_shed_days',
                          'unexpected_shed_days','unknown_use_shed_days','provisional_shed_days','missing_collection_shed_days',
                          'absent_days','unpriced_days','unexpected_days','unknown_use_days','provisional_days',
                          'missing_collection_days','affected_days','provisional_inr','delivery_proxy_inr'] %}
           coalesce(s.{{ col }},0) as {{ col }},
           {% endfor %}
           s.bird_days,s.delivered_kg,s.loaded_kg,s.covered_kg,s.covered_feed_inr,s.supported_kg,s.supported_bird_days,
           s.matched_lay_kg,s.supported_commercial_eggs,s.identified_kg,s.purchased_feed_kg,s.milled_feed_kg,
           s.selected_feed_inr,s.selected_kg,s.laying_feed_inr,s.original_lay_expense_inr,s.expense_adjustment_inr,
           s.feed_revision_inr,s.selected_inr_per_kg,s.covered_inr_per_kg,s.supported_g_per_bird,s.supported_kg_per_dozen,
           s.purchased_share,s.milled_share
    from flows f left join feed s using(org_id,farm_id,period_type,period_start,period_end)
)
select *,closing_birds-opening_birds as bird_change,closing_feed_kg-opening_feed_kg as feed_change_kg,
       closing_feed_inr-opening_feed_inr as feed_change_inr,
       all_eggs-sold_eggs-gift_eggs-reject_eggs-stock_loss_eggs as egg_change,
       ending_egg_value_inr-opening_egg_value_inr as egg_value_change_inr,
       cash_inr+bank_inr as receipts_inr,receivable_inr-opening_ar_inr as ar_change_inr,
       not is_partial and affected_days=0 and feed_gap_days=0 and conflict_days=0
           and unresolved_stores=0 and production_cost_inr is not null and gross_profit_inr is not null as is_complete,
       {{ production_rates() }}
from combined
