-- Coverage is counted separately for estimated use and the selected management cost.
select org_id,farm_id,shed,flock,min(day) as first_day,max(day) as last_day,count(*) as observed_days,
    count(*) filter(where incomplete) as missing_cost_days,
    count(*) filter(where used_kg is null or used_paise is null) as missing_use_days,
    count(*) filter(where provisional) as provisional_days,
    sum(cost_paise)/100.0 as covered_cost_inr,sum(cost_kg) filter(where cost_paise is not null) as covered_kg,
    sum(cost_paise)/100.0/nullif(sum(cost_kg) filter(where cost_paise is not null),0) as covered_inr_per_kg,
    case when bool_or(incomplete) then 'Missing cost coverage'
         when sum(cost_kg)=0 then 'Zero kg' end as undefined_reason,
    case when not bool_or(incomplete) then sum(cost_paise)/100.0/nullif(sum(cost_kg),0) end as period_inr_per_kg,
    sum(used_paise)/100.0/nullif(sum(used_kg) filter(where used_paise is not null),0) as valued_use_inr_per_kg
from {{ ref('fct_feed_daily') }} group by org_id,farm_id,shed,flock
