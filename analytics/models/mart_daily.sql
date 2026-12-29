-- Aggregate independently BEFORE joining grades, invoices and the daily cost.
with production as materialized (
    select org_id, farm_id, day, sum(eggs) as all_eggs,
           sum(eggs) filter (where commercial) as commercial_eggs
    from {{ ref('fct_layer') }} group by org_id, farm_id, day
), stock as materialized (
    select org_id, farm_id, day, sum(closing_eggs) filter (where grade='regular') as ending_regular_eggs,
           case when count(closing_paise)=count(*) then sum(closing_paise)/100 end as ending_egg_value_inr
    from {{ ref('fct_stock') }} group by org_id, farm_id, day
), loss as materialized (
    select org_id, farm_id, day, sum(eggs) as lost,
           case when count(assigned_paise)=count(*) then sum(assigned_paise)/100.0 end as loss_inr
    from {{ ref('fct_fifo') }} where kind='stock_loss' group by org_id, farm_id, day
), sales as materialized (
    select org_id, farm_id, day, sum(invoice_inr) as sales_inr,
           case when count(cost_of_eggs_sold_inr)=count(*) then sum(cost_of_eggs_sold_inr) end as cost_of_eggs_sold_inr
    from {{ ref('fct_invoice') }} group by org_id, farm_id, day
)
select org_id, farm_id, day, all_eggs, commercial_eggs,
       source_id as cost_source, feed_paise / 100.0 as feed_cost_inr,
       original_expense_paise / 100.0 as original_expense_inr,
       estimated_paise / 100.0 as original_estimate_inr,
       adjustment_paise / 100.0 as adjustment_inr, operating_paise / 100.0 as operating_cost_inr,
       released_paise / 100.0 as release_inr, original_paise / 100.0 as original_close_inr,
       cost_paise / 100.0 as production_cost_inr,
       case when commercial_eggs = 0 then cost_paise / 100.0 else 0 end as unassigned_cost_inr,
       round(cost_paise / (100.0 * nullif(commercial_eggs,0)),6) as cost_per_commercial_egg_inr,
       round(cost_paise / (100.0 * nullif(all_eggs,0)),6) as cost_per_collected_egg_inr,
       case when incomplete then 'Incomplete feed cost' when all_eggs = 0 then 'No collections' when commercial_eggs = 0 then 'No eligible eggs' end as undefined_reason,
       ending_regular_eggs, ending_egg_value_inr,
       coalesce(lost,0) as stock_loss_eggs, case when lost is null then 0 else loss_inr end as stock_loss_inr,
       coalesce(sales_inr,0) as sales_inr,
       case when sales_inr is null then 0 else cost_of_eggs_sold_inr end as cost_of_eggs_sold_inr,
       case when sales_inr is null then 0 else sales_inr-cost_of_eggs_sold_inr end as gross_profit_inr,
       provisional as feed_provisional,incomplete as feed_incomplete,
       feed_revision_paise/100.0 as feed_revision_inr
from production join {{ ref('fct_cost_pool') }} using (org_id, farm_id, day)
join stock using (org_id, farm_id, day)
left join loss using (org_id, farm_id, day)
left join sales using (org_id, farm_id, day)
