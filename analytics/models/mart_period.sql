-- This bounded case follows its invoices to settlement beyond the production window.
with totals as (
    select org_id, farm_id, sum(all_eggs) as all_eggs, sum(commercial_eggs) as commercial_eggs,
           sum(feed_cost_inr) as feed_cost_inr, sum(operating_cost_inr) as operating_cost_inr,
           sum(stock_loss_inr) as stock_loss_inr, sum(release_inr) as release_inr, sum(unassigned_cost_inr) as unassigned_cost_inr,
           sum(production_cost_inr) as production_cost_inr, sum(sales_inr) as sales_inr,
           sum(cost_of_eggs_sold_inr) as cost_of_eggs_sold_inr, sum(gross_profit_inr) as gross_profit_inr
    from {{ ref('mart_daily') }} group by org_id, farm_id
), pools as (
    select org_id, farm_id, sum(original_paise - already_released_paise) / 100.0 as opening_pool
    from {{ source('ops','flock') }} group by org_id, farm_id
), payments as (
    select org_id, farm_id, sum(amount_paise) filter (where method='cash') / 100.0 as cash_sales_collected_inr,
           sum(amount_paise) filter (where method='bank') / 100.0 as bank_collections_inr
    from {{ source('ops','receipt') }} group by org_id, farm_id
)
select t.*, opening_pool - release_inr as flock_pool_remaining_inr,
       round(production_cost_inr / nullif(commercial_eggs,0),6) as cost_per_commercial_egg_inr_6dp,
       round(production_cost_inr / nullif(all_eggs,0),6) as cost_per_collected_egg_inr_6dp,
       case when all_eggs = 0 then 'No collections' when commercial_eggs = 0 then 'No eligible eggs' end as undefined_reason,
       coalesce(cash_sales_collected_inr,0) as cash_sales_collected_inr,
       coalesce(bank_collections_inr,0) as bank_collections_inr
from totals t join pools using (org_id, farm_id) left join payments using (org_id, farm_id)
