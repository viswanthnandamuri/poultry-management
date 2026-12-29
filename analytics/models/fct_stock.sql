with flows as (
    select org_id, farm_id, store_id, grade, day, eggs, layer_paise as amount
    from {{ ref('fct_layer') }}
    union all
    select org_id, farm_id, store_id, grade, day, -eggs, -assigned_paise
    from {{ ref('fct_fifo') }}
), net as (
    select org_id, farm_id, store_id, grade, day, sum(eggs) as net_eggs, sum(amount) as net_paise,
           sum(eggs) filter(where amount is null) as unvalued_eggs
    from flows group by org_id, farm_id, store_id, grade, day
), dates as (
    select distinct org_id, farm_id, day from flows
)
select org_id, farm_id, store_id, grade, day,
       sum(coalesce(net_eggs,0)) over w as closing_eggs,
       case when sum(coalesce(unvalued_eggs,0)) over w=0 then sum(coalesce(net_paise,0)) over w end as closing_paise
from dates join {{ ref('dim_grade') }} using (org_id, farm_id)
left join net using (org_id, farm_id, store_id, grade, day)
window w as (partition by org_id, farm_id, store_id, grade order by day)
