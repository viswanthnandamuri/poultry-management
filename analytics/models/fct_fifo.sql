-- Intersect cumulative issue and receipt intervals [start, end) within grade.
-- Difference two rounded cumulative values to leave every last paise accounted for.
-- Evaluate the expensive layer and movement windows only once per query.
with issues as materialized (
    select * from {{ ref('stg_movement') }} where delta < 0
), layers as materialized (
    select * from {{ ref('fct_layer') }} where eggs > 0
), slices as (
    select org_id, farm_id, store_id, grade, m.kind, m.source_id, m.day, l.day as laid_day,
           l.basis_paise, l.eligible, l.prior,
           greatest(0, m.issued_to_date + m.delta - l.start_egg) as lo,
           least(l.eggs, m.issued_to_date - l.start_egg) as hi
    from issues m
    join layers l using (org_id, farm_id, store_id, grade)
    where m.delta < 0 and l.day <= m.day
      and l.start_egg < m.issued_to_date
      and l.start_egg + l.eggs > m.issued_to_date + m.delta
)
select org_id, farm_id, store_id, grade, kind, source_id, day, laid_day, hi - lo as eggs,
       case when basis_paise = 0 then 0 else
           round(basis_paise * (prior + hi) / nullif(eligible,0))
         - round(basis_paise * (prior + lo) / nullif(eligible,0))
       end as assigned_paise
from slices where hi > lo
