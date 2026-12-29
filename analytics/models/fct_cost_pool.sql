-- Use the current cost components for valuation. Keep the original close for comparison.
with totals as (
    select org_id, farm_id, day, case when not bool_or(incomplete) then sum(feed_paise) end as feed_paise,
           sum(feed_revision_paise) as feed_revision_paise,bool_or(incomplete) as incomplete,
           bool_or(provisional) as provisional,
           sum(original_expense_paise) as original_expense_paise,
           sum(adjustment_paise) as adjustment_paise, sum(estimated_paise) as estimated_paise,
           case when not bool_or(incomplete) then sum(operating_paise) end as operating_paise, sum(released_paise) as released_paise
    from {{ ref('fct_shed_cost') }} group by org_id, farm_id, day
)
select t.*, c.source_id, c.cost_paise as original_paise,
       operating_paise + released_paise as cost_paise
from totals t join {{ source('ops','cost_pool') }} c using (org_id, farm_id, day)
