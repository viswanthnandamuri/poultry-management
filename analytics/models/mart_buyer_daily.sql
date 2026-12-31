-- Expand only buyer-days. An unpaid invoice first becomes overdue the day AFTER its due day.
with invoices as materialized (
    select d.org_id,d.farm_id,d.buyer,d.day,d.eggs,i.due_day,i.total_paise
    from {{ source('ops','invoice') }} i join {{ source('ops','dispatch') }} d
      on (i.org_id,i.farm_id,i.invoice_id)=(d.org_id,d.farm_id,d.source_id)
), billed as (
    select org_id,farm_id,buyer,day,sum(total_paise) as billed_paise,sum(eggs) as sold_eggs,count(*) as invoice_count
    from invoices group by org_id,farm_id,buyer,day
), paid as materialized (
    select * from {{ ref('fct_receipt_allocation') }}
), collected as (
    select org_id,farm_id,buyer,value_day as day,
           sum(applied_paise) filter(where method='bank') as bank_paise,
           sum(applied_paise) filter(where method='cash') as cash_paise
    from paid group by org_id,farm_id,buyer,value_day
), aging_events as (
    select org_id,farm_id,buyer,due_day+1 as day,total_paise as delta from invoices
    union all
    -- Early payments cancel the corresponding portion at aging. Late payments reduce it on value day.
    select org_id,farm_id,buyer,greatest(value_day,due_day+1),-applied_paise from paid
), aged as (
    select org_id,farm_id,buyer,day,sum(delta) as overdue_delta
    from aging_events group by org_id,farm_id,buyer,day
), starts as (
    select org_id,farm_id,buyer,min(day) as first_day from (
        select org_id,farm_id,buyer,day from billed
        union all select org_id,farm_id,buyer,day from collected
    ) a group by org_id,farm_id,buyer
), flows as (
    select org_id,farm_id,buyer,day,week_start,month_start,
           coalesce(invoice_count,0) as invoice_count,coalesce(sold_eggs,0) as sold_eggs,
           coalesce(billed_paise,0) as billed,coalesce(bank_paise,0) as bank,
           coalesce(cash_paise,0) as cash,coalesce(overdue_delta,0) as delta
    from starts join {{ ref('dim_farm_date') }} using(org_id,farm_id)
    left join billed using(org_id,farm_id,buyer,day)
    left join collected using(org_id,farm_id,buyer,day)
    left join aged using(org_id,farm_id,buyer,day)
    where day between first_day and last_observed_day
), balances as (
    select *,sum(billed-bank-cash) over w as closing,sum(delta) over w as overdue
    from flows window w as (partition by org_id,farm_id,buyer order by day rows unbounded preceding)
)
select org_id,farm_id,buyer,day,week_start,month_start,invoice_count,sold_eggs,
       (closing-billed+bank+cash)/100.0 as opening_ar_inr,
       billed/100.0 as sales_inr,cash/100.0 as cash_applied_inr,bank/100.0 as bank_applied_inr,
       closing/100.0 as closing_ar_inr,(closing-overdue)/100.0 as current_inr,overdue/100.0 as overdue_inr
from balances
