-- Complete calendar including rearing and post-exit settlement. Aggregate each ledger first.
with birds as materialized (
    select org_id,farm_id,day,sum(arrivals) as arrivals,sum(deaths) as deaths,
           sum(sold_hens) as sold_hens,sum(corrections) as corrections,sum(transfers) as transfers,
           sum(closing_birds) as closing_birds
    from {{ ref('fct_bird_daily') }} group by org_id,farm_id,day
), feed as materialized (
    select org_id,farm_id,day,sum(kg) as net_kg,sum(value_paise) as net_paise,
           sum(kg) filter (where kind='receipt') as purchased_kg,
           sum(value_paise) filter (where kind='receipt') as purchased_paise,
           sum(kg) filter (where kind='count_adjustment') as correction_kg,
           sum(value_paise) filter (where kind='count_adjustment') as correction_paise
    from {{ source('ops','feed_move') }} group by org_id,farm_id,day
), evidence as materialized (
    select org_id,farm_id,day, count(*) as coverage, bool_or(not observed or not expected or incomplete) as gap,
           case when count(used_kg)=count(*) and bool_and(expected and observed) then sum(used_kg) end as consumed_kg,
           case when count(use_inr)=count(*) and bool_and(expected and observed) then sum(use_inr)*100 end as consumed_paise
    from {{ ref('mart_feed_shed_daily') }} group by org_id,farm_id,day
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
        case when phase in ('exit','settlement') and coverage is null then 0 else consumed_kg end as consumed_kg,coalesce(correction_kg,0) as feed_adjustment_kg,
        coalesce(purchased_paise,0)/100.0 as purchased_inr,coalesce(conversion,0)/100.0 as conversion_inr,
        coalesce(correction_paise,0)/100.0 as feed_adjustment_inr,
        case when phase in ('exit','settlement') and coverage is null then 0 else consumed_paise end/100.0 as feed_used_inr, coalesce(expense,0)/100.0 as expense_inr,
        sum(coalesce(net_kg,0)) over w as closing_feed_kg,
        sum(coalesce(net_paise,0)) over w /100.0 as closing_feed_inr,
        (case when phase='rearing' then chick_paise+consumed_paise+expense else 0 end)/100.0 as rearing_inr,
        coalesce(release_inr,0) as release_inr,case when phase='lay' then production_cost_inr else 0 end as production_cost_inr,
        coalesce(all_eggs,0) as all_eggs,coalesce(commercial_eggs,0) as commercial_eggs,
        coalesce(ending_regular_eggs,0) as ending_regular_eggs,
        case when phase='lay' then ending_egg_value_inr else 0 end as ending_egg_value_inr,
        case when phase='lay' then unassigned_cost_inr else 0 end as unassigned_cost_inr,
        case when phase='lay' then stock_loss_inr else 0 end as stock_loss_inr,
        coalesce(sales_inr,0) as sales_inr,
        case when phase='lay' then cost_of_eggs_sold_inr else 0 end as cost_of_eggs_sold_inr,
        case when phase='lay' then gross_profit_inr else 0 end as gross_profit_inr,
        feed_provisional,
        case when phase in ('lay','rearing') then coalesce(gap,true) or coalesce(feed_incomplete,false)
             else feed_incomplete end as feed_incomplete,feed_cost_inr as selected_lay_feed_inr,
        coalesce(cash,0)/100.0 as cash_inr,coalesce(bank,0)/100.0 as bank_inr
    from {{ source('ops','cycle_day') }}
    left join birds using (org_id,farm_id,day)
    left join feed using (org_id,farm_id,day)
    left join evidence using (org_id,farm_id,day)
    left join mill using (org_id,farm_id,day)
    left join expenses using (org_id,farm_id,day)
    left join payments using (org_id,farm_id,day)
    left join {{ ref('mart_daily') }} using (org_id,farm_id,day)
    window w as (partition by org_id,farm_id order by day)
)
select *,sum(rearing_inr-release_inr) over w as remaining_pool_inr,
         sum(sales_inr-cash_inr-bank_inr) over w as receivable_inr
from daily window w as (partition by org_id,farm_id order by day)
