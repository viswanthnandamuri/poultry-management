select org_id, farm_id, store_id, grade, commercial, treatment
from {{ source('ops', 'grade') }}
join {{ source('ops', 'farm') }} using (org_id, farm_id)
