-- Complete calendar including rearing and post-exit settlement. Aggregate each ledger first.
with birds as materialized (
    select org_id,farm_id,day,sum(arrivals) as arrivals,sum(deaths) as deaths,
           sum(sold_hens) as sold_hens,sum(corrections) as corrections,sum(transfers) as transfers,
           sum(closing_birds) as closing_birds
    from {{ ref('fct_bird_daily') }} group by org_id,farm_id,day
), feed as materialized (
    select org_id,farm_id,day,sum(kg) as net_kg,sum(value_paise) as net_paise,
           -sum(kg) filter (where kind='issue') as consumed_kg,
           -sum(value_paise) filter (where kind='issue') as consumed_paise,
           sum(kg) filter (where kind='receipt') as purchased_kg,
           sum(value_paise) filter (where kind='receipt') as purchased_paise,
           sum(kg) filter (where kind='count_adjustment') as correction_kg,
           sum(value_paise) filter (where kind='count_adjustment') as correction_paise
    from {{ source('ops','feed_move') }} group by org_id,farm_id,day
), mill as materialized (
    select org_id,farm_id,day,sum(loss_kg) as loss_kg,sum(conversion_paise) as conversion
    from {{ source('ops','mill_batch') }} group by org_id,farm_id,day
), expenses as materialized (
    select org_id,farm_id,day,sum(amount_paise) as expense
    from {{ source('ops','expense_split') }} group by org_id,farm_id,day
), payments as materialized (
    select org_id,farm_id,value_day as day,
           sum(amount_paise) filter (where method='cash') as cash,
           sum(amount_paise) filter (where method='bank') as bank
    from {{ source('ops','receipt') }} group by org_id,farm_id,value_day
), daily as (
    select org_id,farm_id,day,phase,age_days,flock,
        coalesce(arrivals,0) as arrivals, coalesce(deaths,0) as deaths,coalesce(transfers,0) as net_transfer,
        coalesce(corrections,0) as corrections, coalesce(sold_hens,0) as sold_hens,
        coalesce(closing_birds,0) as closing_birds, spent_hen_paise/100.0 as spent_hen_income_inr,
        coalesce(purchased_kg,0) as purchased_kg,coalesce(loss_kg,0) as mill_loss_kg,
        coalesce(consumed_kg,0) as consumed_kg,coalesce(correction_kg,0) as feed_adjustment_kg,
        coalesce(purchased_paise,0)/100.0 as purchased_inr,coalesce(conversion,0)/100.0 as conversion_inr,
        coalesce(correction_paise,0)/100.0 as feed_adjustment_inr,
        coalesce(consumed_paise,0)/100.0 as feed_used_inr, coalesce(expense,0)/100.0 as expense_inr,
        sum(coalesce(net_kg,0)) over w as closing_feed_kg,
        sum(coalesce(net_paise,0)) over w /100.0 as closing_feed_inr,
        (case when phase='rearing' then chick_paise+consumed_paise+expense else 0 end)/100.0 as rearing_inr,
        coalesce(release_inr,0) as release_inr,coalesce(production_cost_inr,0) as production_cost_inr,
        coalesce(all_eggs,0) as all_eggs,coalesce(commercial_eggs,0) as commercial_eggs,
        coalesce(ending_regular_eggs,0) as ending_regular_eggs,coalesce(ending_egg_value_inr,0) as ending_egg_value_inr,
        coalesce(unassigned_cost_inr,0) as unassigned_cost_inr,coalesce(stock_loss_inr,0) as stock_loss_inr,
        coalesce(sales_inr,0) as sales_inr,coalesce(cost_of_eggs_sold_inr,0) as cost_of_eggs_sold_inr,
        coalesce(gross_profit_inr,0) as gross_profit_inr,
        coalesce(cash,0)/100.0 as cash_inr,coalesce(bank,0)/100.0 as bank_inr
    from {{ source('ops','cycle_day') }}
    left join birds using (org_id,farm_id,day)
    left join feed using (org_id,farm_id,day)
    left join mill using (org_id,farm_id,day)
    left join expenses using (org_id,farm_id,day)
    left join payments using (org_id,farm_id,day)
    left join {{ ref('mart_daily') }} using (org_id,farm_id,day)
    window w as (partition by org_id,farm_id order by day)
)
select *,sum(rearing_inr-release_inr) over w as remaining_pool_inr,
         sum(sales_inr-cash_inr-bank_inr) over w as receivable_inr
from daily window w as (partition by org_id,farm_id order by day)
