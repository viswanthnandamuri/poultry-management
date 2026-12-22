-- The sole store is pooled at farm level. Use the same sequence as the posting guard.
select org_id, farm_id, store_id, grade, commercial, day, event_at, kind, source_id,
       delta, on_hand,
       sum(greatest(-delta, 0)) over (
           partition by org_id, farm_id, store_id, grade
           order by day, event_at nulls last, (kind <> 'collection'), kind, source_id
           rows unbounded preceding
       ) as issued_to_date
from {{ source('ops','stock_run') }}
join {{ ref('dim_grade') }} using (org_id, farm_id, grade)
