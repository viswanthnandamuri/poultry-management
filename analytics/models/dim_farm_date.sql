-- Stored business dates are local. Due dates and quotes extend the calendar, never the collection cutoff.
with dates as (
    {% for name, col in [('cycle_day','day'),('collection','day'),('dispatch','day'),('disposition','day'),
        ('egg_count','day'),('receipt','value_day'),('bird_event','day'),('feed_move','day'),
        ('feed_event','day'),('feed_revision','day'),('feed_count','day'),('mill_batch','day'),
        ('flock_release','day'),('cost_pool','day'),('expense_split','day'),('expense','posted_day')] %}
    select org_id,farm_id,{{ col }} as day,true as observed from {{ source('ops', name) }}
    union all
    {% endfor %}
    select org_id,farm_id,due_day,false from {{ source('ops','invoice') }}
    union all select org_id,farm_id,day,false from {{ source('ops','quote') }}
    union all select org_id,farm_id,service_from,false from {{ source('ops','expense') }}
    union all select org_id,farm_id,service_to,false from {{ source('ops','expense') }}
), bounds as (
    select org_id,farm_id,min(day) as first_day,max(day) as last_day,
           min(day) filter(where observed) as first_observed_day,
           max(day) filter(where observed) as last_observed_day
    from dates where day is not null group by org_id,farm_id
), calendar as (
    select org_id,farm_id,first_day+n as day,first_observed_day,last_observed_day,
           date_trunc('week',(first_day+n)::timestamp)::date as week_start,
           date_trunc('month',(first_day+n)::timestamp)::date as month_start
    from bounds cross join lateral generate_series(0,last_day-first_day) as span(n)
), marked as (
    select c.*,d.phase, d.day is not null as is_cycle_day,
           min(d.day) over w as cycle_start,max(d.day) over w as cycle_end,
           week_start+6 as week_end,(month_start+interval '1 month')::date-1 as month_end,
           extract(isoyear from c.day)::integer as iso_year,extract(week from c.day)::integer as iso_week
    from calendar c left join {{ source('ops','cycle_day') }} d using(org_id,farm_id,day)
    window w as (partition by org_id,farm_id)
), coverage as (
    select *,case when cycle_start is null then coalesce(day between first_observed_day and last_observed_day,false)
                  else is_cycle_day end as covered
    from marked
)
select *,count(*) filter(where covered) over (partition by org_id,farm_id,week_start)<7 as partial_week,
       count(*) filter(where covered) over (partition by org_id,farm_id,month_start)<month_end-month_start+1 as partial_month
from coverage
