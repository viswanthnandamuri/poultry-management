-- Independent comparison to the earlier activity-day balance, including settlement.
with daily as materialized (
    select *,lag(closing_ar_inr,1,0) over w as prior_close,
           lag(day) over w as prior_day
    from {{ ref('mart_buyer_daily') }}
    window w as (partition by org_id,farm_id,buyer order by day)
), prior as (
    select * from {{ ref('fct_buyer_close') }}
)
select org_id,farm_id,buyer,day
from daily full join prior using(org_id,farm_id,buyer,day)
where closing_ar_inr is null or closing_ar_inr<0 or opening_ar_inr is distinct from prior_close
   or current_inr<0 or overdue_inr<0 or current_inr+overdue_inr is distinct from closing_ar_inr
   or (prior_day is not null and day<>prior_day+1)
   or opening_ar_inr+sales_inr-cash_applied_inr-bank_applied_inr is distinct from closing_ar_inr
   or (outstanding_inr is not null and outstanding_inr is distinct from closing_ar_inr)
   or (outstanding_inr is null and (invoice_count>0 or bank_applied_inr+cash_applied_inr>0))
