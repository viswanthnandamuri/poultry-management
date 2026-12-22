-- This bounded case follows its invoices to settlement beyond the production window.
with totals as (
    select org_id, farm_id, sum(all_eggs) as all_eggs, sum(commercial_eggs) as commercial_eggs,
           sum(production_cost_inr) as production_cost_inr, sum(sales_inr) as sales_inr,
           sum(cost_of_eggs_sold_inr) as cost_of_eggs_sold_inr, sum(gross_profit_inr) as gross_profit_inr
    from {{ ref('mart_daily') }} group by org_id, farm_id
), payments as (
    select org_id, farm_id, sum(amount_paise) filter (where method='cash') / 100.0 as cash_sales_collected_inr,
           sum(amount_paise) filter (where method='bank') / 100.0 as bank_collections_inr
    from {{ source('ops','receipt') }} group by org_id, farm_id
)
select t.*, round(production_cost_inr / nullif(commercial_eggs,0),6) as cost_per_commercial_egg_inr_6dp,
       round(production_cost_inr / nullif(all_eggs,0),6) as cost_per_collected_egg_inr_6dp,
       case when all_eggs = 0 then 'No collections' when commercial_eggs = 0 then 'No eligible eggs' end as undefined_reason,
       coalesce(cash_sales_collected_inr,0) as cash_sales_collected_inr,
       coalesce(bank_collections_inr,0) as bank_collections_inr
from totals t left join payments using (org_id, farm_id)
