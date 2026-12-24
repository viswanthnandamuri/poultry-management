-- A shortage cannot be hidden in normal consumption or charged twice.
select c.org_id,c.farm_id,c.source_id from {{ source('ops','bird_count') }} c
left join {{ source('ops','bird_line') }} l
  on (c.org_id,c.farm_id,c.correction_id,c.shed)=(l.org_id,l.farm_id,l.source_id,l.shed)
where c.observed-c.book is distinct from coalesce(l.birds,0) or coalesce(l.pool_paise,0) <> 0
union all
select c.org_id,c.farm_id,c.source_id from {{ source('ops','feed_count') }} c
left join {{ ref('fct_feed_ledger') }} m
  on (c.org_id,c.farm_id,c.correction_id,c.item)=(m.org_id,m.farm_id,m.source_id,m.item)
where c.observed_kg-c.book_kg is distinct from coalesce(m.kg,0)
   or m.kind <> 'count_adjustment' or c.book_kg <> m.opening_kg or c.day <> m.day
union all
select c.org_id,c.farm_id,c.source_id from {{ source('ops','egg_count') }} c
left join {{ ref('stg_movement') }} m
  on (c.org_id,c.farm_id,c.correction_id,c.grade)=(m.org_id,m.farm_id,m.source_id,m.grade)
where c.observed-c.book is distinct from coalesce(m.delta,0)
   or m.kind <> 'stock_loss' or c.observed <> m.on_hand or c.day <> m.day
