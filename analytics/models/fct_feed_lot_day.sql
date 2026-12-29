-- Only bag movements have lot evidence. Mixed equipment outflow has possible origins instead.
select org_id,farm_id,day,shed,flock,revision,line.*,
    case when facts->>'loaded_kg' is not null and facts->>'basis'<>'unknown_lot'
         then logged_kg+inferred_kg end as loaded_kg,
    case when facts->>'loaded_paise' is not null and facts->>'basis'<>'unknown_lot'
         then logged_paise+inferred_paise end as loaded_paise
from {{ ref('stg_feed_revision') }}
cross join lateral jsonb_to_recordset(lots) line(
    lot_code text,item text,opening_kg numeric,closing_kg numeric,closing_packs jsonb,
    delivered_kg numeric,delivered_paise bigint,incoming_kg numeric,incoming_paise bigint,
    returned_kg numeric,returned_paise bigint,outgoing_kg numeric,outgoing_paise bigint,
    spill_kg numeric,spill_paise bigint,logged_kg numeric,logged_paise bigint,
    inferred_kg numeric,inferred_paise bigint,interval_inferred_kg numeric,interval_inferred_paise bigint)
