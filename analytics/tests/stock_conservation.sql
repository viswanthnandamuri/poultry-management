with physical as (
    select org_id, farm_id, store_id, grade, day, min(on_hand) as lowest,
           sum(sum(delta)) over (partition by org_id, farm_id, store_id, grade order by day) as quantity
    from {{ ref('stg_movement') }} group by org_id, farm_id, store_id, grade, day
)
select * from physical full join {{ ref('fct_stock') }} using (org_id, farm_id, store_id, grade, day)
where lowest < 0 or closing_eggs is distinct from quantity
   or closing_paise < 0 or (closing_eggs = 0 and closing_paise <> 0)
