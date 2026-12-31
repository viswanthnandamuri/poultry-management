-- The stage is part of the key. Only laying rows receive a share of the rearing pool.
with feed as (
    {{ feed_periods(true) }}
), production as (
    select feed.*,
           covered_days<>period_end-period_start+1 as is_partial
    from feed
)
select *,not is_partial and affected_days=0
       and (stage<>'lay' or production_cost_inr is not null) as is_complete,
       {{ production_rates() }}
from production
