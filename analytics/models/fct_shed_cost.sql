-- Aggregate actual issues and allocated expense lines independently.
with feed as materialized (
    select org_id, farm_id, day, shed, flock, -sum(kg) as feed_kg, -sum(value_paise) as feed_paise
    from {{ source('ops','feed_move') }} where kind='issue'
    group by org_id, farm_id, day, shed, flock
), expenses as materialized (
    select org_id, farm_id, day, shed, flock,
           sum(s.amount_paise) filter (where e.kind <> 'adjustment') as original_expense,
           sum(s.amount_paise) filter (where e.kind = 'adjustment') as adjustment,
           sum(s.amount_paise) filter (where e.kind = 'estimate') as estimated
    from {{ source('ops','expense_split') }} s join {{ source('ops','expense') }} e
        using (org_id, farm_id, source_id)
    group by org_id, farm_id, day, shed, flock
)
select org_id, farm_id, day, shed, flock, live_birds, feed_kg, feed_paise,
       coalesce(original_expense,0) as original_expense_paise,
       coalesce(adjustment,0) as adjustment_paise, coalesce(estimated,0) as estimated_paise,
       feed_paise + coalesce(original_expense,0) + coalesce(adjustment,0) as operating_paise,
       released_paise
from {{ source('ops','flock_release') }}
left join feed using (org_id, farm_id, day, shed, flock)
left join expenses using (org_id, farm_id, day, shed, flock)
