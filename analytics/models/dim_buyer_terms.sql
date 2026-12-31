-- Preserve agreements even if another version overlaps. Dispatch uses the posted ID.
select a.org_id,a.farm_id,a.source_id as agreement_id,a.buyer,a.grade,
       a.effective_from as valid_from,a.effective_until as valid_to,a.discount_paise,a.credit_days,
       exists (
           select 1 from {{ source('ops','agreement') }} b
           where (a.org_id,a.farm_id,a.buyer,a.grade)=(b.org_id,b.farm_id,b.buyer,b.grade)
             and a.source_id<>b.source_id
             and daterange(a.effective_from,a.effective_until,'[)') &&
                 daterange(b.effective_from,b.effective_until,'[)')
       ) as has_overlap
from {{ source('ops','agreement') }} a
