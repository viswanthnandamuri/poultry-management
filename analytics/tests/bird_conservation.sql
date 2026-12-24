select org_id, farm_id, source_id from {{ source('ops','bird_event') }}
join {{ source('ops','bird_line') }} using (org_id,farm_id,source_id)
where kind='transfer' group by org_id,farm_id,source_id
having sum(birds) <> 0 or sum(pool_paise) <> 0 or sum(expense_paise + revenue_paise) <> 0
union all
select org_id, farm_id, shed from {{ ref('fct_shed_cost') }} c
left join {{ ref('fct_bird_daily') }} b using (org_id,farm_id,shed,flock,day)
where live_birds is distinct from closing_birds or feed_kg is null
