with assigned as (
    select org_id, farm_id, kind, source_id, grade, sum(eggs) as issued
    from {{ ref('fct_fifo') }} group by org_id, farm_id, kind, source_id, grade
)
select * from {{ ref('stg_movement') }} left join assigned using (org_id, farm_id, kind, source_id, grade)
where delta < 0 and (-delta is distinct from issued)
