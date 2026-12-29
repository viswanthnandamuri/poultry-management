with cost as materialized (
    select org_id, farm_id, source_id as invoice_id,
           case when count(assigned_paise)=count(*) then sum(assigned_paise) end as sold_paise,
           sum(case when laid_day < day then eggs else 0 end) as prior_day_eggs,
           case when not bool_or(laid_day<day and assigned_paise is null)
                then sum(case when laid_day < day then assigned_paise else 0 end) end as prior_paise
    from {{ ref('fct_fifo') }} where kind = 'sale'
    group by org_id, farm_id, source_id
)
select i.org_id, i.farm_id, i.invoice_id, d.day, d.buyer, d.grade, d.eggs,
       i.quote_id, i.discount_paise, i.price_paise as price_paise_per_egg,
       i.total_paise / 100.0 as invoice_inr, i.due_day,
       c.sold_paise / 100.0 as cost_of_eggs_sold_inr,
       c.prior_day_eggs, c.prior_paise / 100.0 as prior_day_cost_inr,
       c.prior_day_eggs * i.price_paise / 100.0 as prior_day_sales_inr
from {{ source('ops','invoice') }} i
join {{ source('ops','dispatch') }} d
  on (d.org_id, d.farm_id, d.source_id) = (i.org_id, i.farm_id, i.invoice_id)
left join cost c on (c.org_id, c.farm_id, c.invoice_id) = (i.org_id, i.farm_id, i.invoice_id)
