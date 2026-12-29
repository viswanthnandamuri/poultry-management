with balances as (
    select *, lag(ending_egg_value_inr,1,0) over (partition by org_id, farm_id order by day) as opening
    from {{ ref('mart_daily') }}
)
select * from balances full join {{ ref('fct_cost_pool') }} using (org_id, farm_id, day)
where original_paise + adjustment_paise + feed_revision_paise <> cost_paise or opening is null or cost_paise is null
   or opening + cost_paise / 100.0 <> cost_of_eggs_sold_inr + ending_egg_value_inr + unassigned_cost_inr + stock_loss_inr
   or sales_inr - cost_of_eggs_sold_inr <> gross_profit_inr
