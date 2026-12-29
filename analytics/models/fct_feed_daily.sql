-- Direct issues retain their original posting. Untagged legacy issues require review.
with direct as (
    select org_id,farm_id,day,shed,flock,-sum(kg) as kg,-sum(value_paise) as amount,
           case when count(basis)<count(*) then 'legacy_unverified'
                when count(distinct basis)=1 then min(basis) else 'direct' end as direct_basis
    from {{ source('ops','feed_move') }}
    left join {{ source('ops','issue_evidence') }} using(org_id,farm_id,source_id,item)
    where kind='issue' group by org_id,farm_id,day,shed,flock
), bag as (
    select org_id,farm_id,day,shed,flock,revision,first_paise,f.*
    from {{ ref('stg_feed_revision') }}
    cross join lateral jsonb_to_record(facts) f(
        opening_kg numeric, delivered_kg numeric, delivered_paise bigint, incoming_kg numeric,
        incoming_paise bigint,returned_kg numeric,returned_paise bigint,outgoing_kg numeric,outgoing_paise bigint,
        closing_kg numeric,confirmed boolean,spill_kg numeric,spill_paise bigint,logged_kg numeric,
        count_loaded_kg numeric,load_variance_kg numeric,loaded_kg numeric,loaded_paise bigint,
        equipment_open_kg numeric,equipment_open_paise bigint,equipment_close_kg numeric,equipment_close_paise bigint,
        visual text,equipment_loss_kg numeric,equipment_loss_paise bigint,removal_kg numeric,removal_paise bigint,
        dispensed_kg numeric,disappearance_kg numeric,equipment_variance_kg numeric,used_kg numeric,used_paise bigint,
        basis text,cost_kg numeric,cost_paise bigint,provisional boolean,incomplete boolean,problem text,
        interval_start date,interval_kg numeric,interval_paise bigint)
)
select org_id,farm_id,day,shed,flock,revision,
    opening_kg, delivered_kg, delivered_paise, incoming_kg,incoming_paise,returned_kg,returned_paise,
    outgoing_kg,outgoing_paise,closing_kg,confirmed,spill_kg,spill_paise,logged_kg,count_loaded_kg,
    load_variance_kg,loaded_kg,loaded_paise,equipment_open_kg,equipment_open_paise,equipment_close_kg,
    equipment_close_paise,visual,equipment_loss_kg,equipment_loss_paise,removal_kg,removal_paise,
    dispensed_kg,disappearance_kg,equipment_variance_kg,interval_start,interval_kg,interval_paise,
    case when direct_basis='legacy_unverified' then null else coalesce(used_kg,kg) end as used_kg,
    case when direct_basis='legacy_unverified' then null else coalesce(used_paise,amount) end as used_paise,
    coalesce(basis,direct_basis) as basis,coalesce(cost_kg,kg) as cost_kg,
    coalesce(cost_paise,amount) as cost_paise, coalesce(first_paise,amount) as first_paise,
    coalesce(provisional,direct_basis='legacy_unverified') as provisional,
    coalesce(incomplete,false) as incomplete,
    case when direct_basis='legacy_unverified' then 'Unverified legacy issue boundary' else problem end as problem
from bag full join direct using(org_id,farm_id,day,shed,flock)
