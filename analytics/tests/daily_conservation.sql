with balances as (
    select *, lag(closing_birds,1,0) over w as prior_birds,
              lag(closing_feed_kg,1,0) over w as prior_kg,
              lag(closing_feed_inr,1,0) over w as prior_value,
              lead(day) over w as next_day,
              lead(phase) over w as next_phase
    from {{ ref('mart_cycle_daily') }}
    window w as (partition by org_id,farm_id order by day)
)
, physical as (
    select org_id,farm_id,day,
           -sum(kg) as withdrawn,-sum(value_paise)/100.0 as withdrawn_inr
    from {{ source('ops','feed_move') }}
    where kind in ('issue','dispense','spill','equipment_loss','removal') group by org_id,farm_id,day
), selected as (
    select org_id,farm_id,day,sum(cost_paise)/100.0 as charge
    from {{ ref('fct_feed_daily') }} group by org_id,farm_id,day
)
select * from balances left join physical using(org_id,farm_id,day)
left join selected using(org_id,farm_id,day)
where next_day <> day + 1 or net_transfer <> 0 or closing_birds < 0
   or closing_birds <> prior_birds + arrivals - deaths + corrections - sold_hens
   or closing_feed_kg <> prior_kg + purchased_kg - mill_loss_kg - coalesce(withdrawn,0) + feed_adjustment_kg
   or closing_feed_inr <> prior_value + purchased_inr + conversion_inr - coalesce(withdrawn_inr,0) + feed_adjustment_inr
   or phase='lay' and production_cost_inr is distinct from charge + expense_inr + release_inr
   or phase in ('rearing','lay') and (charge is null or consumed_kg <= 0)
   or rearing_inr is null or remaining_pool_inr < 0 or receivable_inr < 0
   or next_day is null and (remaining_pool_inr <> 0 or closing_birds <> 0 or receivable_inr <> 0)
   or phase='exit' and (closing_birds <> 0 or remaining_pool_inr <> 0)
   or phase='lay' and next_phase='exit' and (ending_egg_value_inr <> 0 or ending_regular_eggs <> 0)
