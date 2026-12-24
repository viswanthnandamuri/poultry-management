-- One pooled cost layer per production day and grade. Number eggs within grade
-- for FIFO and within the day's eligible output for paise allocation.
with pools as materialized (
    select org_id,farm_id,day,cost_paise from {{ ref('fct_cost_pool') }}
), produced as (
    select org_id, farm_id, store_id, grade, commercial, day, sum(delta) as eggs
    from {{ ref('stg_movement') }} where kind = 'collection'
    group by org_id, farm_id, store_id, grade, commercial, day
), numbered as (
    select *,
        sum(eggs) over (partition by org_id, farm_id, store_id, grade order by day) - eggs as start_egg,
        sum(eggs) filter (where commercial) over (partition by org_id, farm_id, day) as eligible,
        coalesce(sum(eggs) filter (where commercial) over (
            partition by org_id, farm_id, day order by grade collate "C"
            rows between unbounded preceding and 1 preceding
        ), 0) as prior
    from produced
)
select n.*, case when commercial then cost_paise else 0 end as basis_paise,
    case when commercial and eligible > 0 then
        round(cost_paise * (prior + eggs) / eligible) - round(cost_paise * prior / eligible)
    else 0 end as layer_paise
from numbered n join pools using (org_id, farm_id, day)
