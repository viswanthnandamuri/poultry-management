{% macro period_keys() %}
cross join lateral (values
    ('day',d.day,d.day), ('week',d.week_start,d.week_end), ('month',d.month_start,d.month_end)
) p(period_type,period_start,period_end)
{% endmacro %}

{% macro rate(numerator, denominator) -%}
round(({{ numerator }})::numeric/nullif({{ denominator }},0),6)
{%- endmacro %}

-- Use identical coverage and ratio inputs for both grains. Distinct dates must be
-- counted at the requested grain, never added across sheds.
{% macro feed_periods(by_shed) %}
with base as materialized (
    select s.*, d.week_start,d.week_end,d.month_start,d.month_end,
           s.expected and s.observed and not s.incomplete as priced,
           s.expected and s.used_kg is not null and s.live_birds>0 as supported,
           s.expected and s.stage='lay' and (s.commercial_eggs is null or s.collected_eggs is null) as missing_eggs,
           c.original_expense_paise,c.adjustment_paise,c.released_paise,c.feed_revision_paise,c.operating_paise
    from {{ ref('mart_feed_shed_daily') }} s
    join {{ ref('dim_farm_date') }} d using(org_id,farm_id,day)
    left join {{ ref('fct_shed_cost') }} c using(org_id,farm_id,day,shed,flock)
), totals as (
    select org_id,farm_id,period_type,period_start,period_end,
        {% if by_shed %} shed,flock,coalesce(stage,'unexpected') as stage,
        min(day) as first_day,max(day) as cutoff_day,count(distinct day) as covered_days,
        (array_agg(live_birds order by day desc))[1] as closing_feeding_birds,
        {% endif %}
        count(*) filter(where expected) as expected_shed_days,
        count(*) filter(where expected and observed) as observed_shed_days,
        {% for name, condition in [
            ('absent','expected and not observed'),
            ('unpriced','expected and observed and incomplete'),
            ('unexpected','not expected'),
            ('provisional','expected and provisional'),
            ('unknown_use','expected and observed and used_kg is null'),
            ('missing_collection','missing_eggs')] %}
        count(*) filter(where {{ condition }}) as {{ name }}_shed_days,
        count(distinct day) filter(where {{ condition }}) as {{ name }}_days,
        {% endfor %}
        count(distinct day) filter(where not priced or provisional or not supported or missing_eggs) as affected_days,
        sum(live_birds) filter(where expected) as bird_days,
        sum(delivered_kg) as delivered_kg,sum(loaded_kg) as loaded_kg,
        sum(cost_kg) filter(where priced) as covered_kg,
        sum(selected_inr) filter(where priced) as covered_feed_inr,
        coalesce(sum(selected_inr) filter(where priced and provisional),0) as provisional_inr,
        coalesce(sum(selected_inr) filter(where priced and basis='delivery_proxy'),0) as delivery_proxy_inr,
        sum(used_kg) filter(where supported) as supported_kg,
        sum(live_birds) filter(where supported) as supported_bird_days,
        sum(used_kg) filter(where supported and stage='lay' and commercial_eggs is not null) as matched_lay_kg,
        sum(commercial_eggs) filter(where supported and stage='lay') as supported_commercial_eggs,
        sum(cost_kg) filter(where priced and purchased_kg+milled_kg=cost_kg) as identified_kg,
        sum(purchased_kg) filter(where priced and purchased_kg+milled_kg=cost_kg) as purchased_feed_kg,
        sum(milled_kg) filter(where priced and purchased_kg+milled_kg=cost_kg) as milled_feed_kg,
        case when bool_and(priced) then sum(selected_inr) end as selected_feed_inr,
        case when bool_and(priced) then sum(cost_kg) end as selected_kg,
        case when bool_and(priced) filter(where stage='lay') then sum(selected_inr) filter(where stage='lay') end as laying_feed_inr,
        sum(original_expense_paise)/100.0 as original_lay_expense_inr,
        sum(adjustment_paise)/100.0 as expense_adjustment_inr,
        sum(feed_revision_paise)/100.0 as feed_revision_inr,
        sum(released_paise)/100.0 as rearing_release_inr,
        case when bool_and(not missing_eggs) then sum(collected_eggs) end as all_eggs,
        case when bool_and(not missing_eggs) then sum(commercial_eggs) end as commercial_eggs,
        case when bool_and(priced and operating_paise is not null) filter(where stage='lay')
             then sum(operating_paise+released_paise)/100.0 end as production_cost_inr
    from base d {{ period_keys() }}
    group by org_id,farm_id,period_type,period_start,period_end
             {% if by_shed %},shed,flock,stage{% endif %}
)
select *,
       {{ rate('selected_feed_inr','selected_kg') }} as selected_inr_per_kg,
       {{ rate('covered_feed_inr','covered_kg') }} as covered_inr_per_kg,
       {{ rate('1000*supported_kg','supported_bird_days') }} as supported_g_per_bird,
       {{ rate('12*matched_lay_kg','supported_commercial_eggs') }} as supported_kg_per_dozen,
       {{ rate('purchased_feed_kg','identified_kg') }} as purchased_share,
       {{ rate('milled_feed_kg','identified_kg') }} as milled_share
from totals
{% endmacro %}

{% macro production_rates() %}
case when missing_collection_shed_days+absent_shed_days+unpriced_shed_days+unexpected_shed_days=0
            then {{ rate('laying_feed_inr','commercial_eggs') }} end as feed_inr_per_commercial_egg,
       case when missing_collection_shed_days+absent_shed_days+unpriced_shed_days+unexpected_shed_days=0
            then {{ rate('production_cost_inr','commercial_eggs') }} end as cost_per_commercial_egg_inr,
       case when missing_collection_shed_days+absent_shed_days+unpriced_shed_days+unexpected_shed_days=0
            then {{ rate('production_cost_inr','all_eggs') }} end as cost_per_collected_egg_inr,
       case when missing_collection_shed_days>0 then 'Missing collection'
            when absent_shed_days+unpriced_shed_days+unexpected_shed_days>0 then 'Incomplete feed'
            when commercial_eggs is null or commercial_eggs=0 then 'No commercial eggs'
            when production_cost_inr is null then 'Incomplete production cost' end as undefined_reason
{% endmacro %}
