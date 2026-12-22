-- One row per shed after the last event. Retain empty and never-occupied sheds.
select org_id, farm_id, shed, p.flock, coalesce(p.live_birds,0) as closing_birds,
       coalesce(p.placement_paise,0) / 100.0 as placement_cost_inr
from {{ source('ops','shed') }} s
left join (
    select * from {{ source('ops','bird_position') }}
    where until_step is null and live_birds > 0
) p using (org_id, farm_id, shed)
