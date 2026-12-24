-- The undated rearing history has no implied daily mortality series.
with changes as (
    select org_id, farm_id, flock, shed, day,
        sum(case when kind='opening' then birds else 0 end) as initial,
        sum(case when kind='arrival' then birds else 0 end) as arrivals,
        sum(case when kind='transfer' then birds else 0 end) as transfers,
        sum(case when kind='exit' then -birds else 0 end) as sold_hens,
        sum(case when kind='mortality' then -birds else 0 end) as deaths,
        sum(case when kind='correction' then birds else 0 end) as corrections,
        sum(birds) as delta
    from {{ source('ops','bird_event') }} join {{ source('ops','bird_line') }}
        using (org_id,farm_id,source_id)
    where day is not null group by org_id, farm_id, flock, shed, day
), dates as (
    select org_id, farm_id, flock, shed, day from {{ source('ops','flock_release') }}
    union select org_id, farm_id, flock, shed, day from changes
)
select org_id, farm_id, flock, shed, day,
       sum(coalesce(delta,0)) over w - coalesce(delta,0) + coalesce(initial,0) as opening_birds,
       coalesce(arrivals,0) as arrivals, coalesce(transfers,0) as transfers,
       coalesce(deaths,0) as deaths, coalesce(sold_hens,0) as sold_hens, coalesce(corrections,0) as corrections,
       sum(coalesce(delta,0)) over w as closing_birds
from dates left join changes using (org_id, farm_id, flock, shed, day)
window w as (partition by org_id, farm_id, flock, shed order by day)
