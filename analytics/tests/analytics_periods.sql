-- Check only the cycle, excluding the independent two-day fixtures.
with farm as materialized (
    select *,count(*) over (partition by org_id,farm_id,period_type,period_start) as copies
    from {{ ref('mart_farm_period') }}
), shed as materialized (
    select *,count(*) over (partition by org_id,farm_id,period_type,period_start,shed,flock,stage) as copies
    from {{ ref('mart_shed_period') }}
)
select org_id,farm_id,period_type,period_start,'farm' as grain from farm
where copies<>1 or missing_calendar_days>0 or feed_gap_days>0 or covered_days<1
   or (is_complete and (is_partial or affected_days>0 or unresolved_stores>0))
   or production_cost_inr is distinct from coalesce(laying_feed_inr,0)+coalesce(original_lay_expense_inr,0)
        +coalesce(expense_adjustment_inr,0)+release_inr
   or ar_change_inr is distinct from sales_inr-receipts_inr
   or gross_profit_inr is distinct from sales_inr-cost_of_eggs_sold_inr
   or bird_change is distinct from arrivals-deaths+corrections-sold_hens
   or expected_shed_days<>observed_shed_days+absent_shed_days
union all
select org_id,farm_id,period_type,period_start,'shed' from shed
where copies<>1 or (is_complete and (is_partial or affected_days>0))
   or expected_shed_days<>observed_shed_days+absent_shed_days
   or (stage='lay' and production_cost_inr is distinct from
       laying_feed_inr+original_lay_expense_inr+expense_adjustment_inr+rearing_release_inr)
union all
select org_id,farm_id,'day',day,'missing farm date'
from {{ source('ops','cycle_day') }} c
where not exists (select 1 from farm f where (f.org_id,f.farm_id,f.period_start)=(c.org_id,c.farm_id,c.day)
                  and f.period_type='day')
