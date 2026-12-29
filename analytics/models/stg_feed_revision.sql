-- Latest approved calculation only. Older versions remain available in ops.feed_revision.
select distinct on (org_id,farm_id,day,shed,flock)
    org_id,farm_id,day,shed,flock,revision,reason,reviewer,facts,lots,
    first_value((facts->>'cost_paise')::bigint) over (
        partition by org_id,farm_id,day,shed,flock order by revision
    ) as first_paise
from {{ source('ops','feed_revision') }}
order by org_id,farm_id,day,shed,flock,revision desc
