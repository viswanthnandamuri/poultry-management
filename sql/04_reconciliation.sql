-- Phase 4 | Run one statement at a time in Poultry Farm DEV. All dates are local business dates.
-- 1. Choose one farm, one date and 'day', 'week' (Monday start) or 'month'.
-- Includes laying only. Count the available dates before comparing a partial period.
with choice(org_id,farm_id,focus,grain) as (
    values ('ORG-DEMO','NTR-BAGS-VISIBLE',date '2028-04-29','month')
), selected as (
    select s.*,date_trunc(grain,focus::timestamp)::date as period_start,
           expected and observed and not incomplete and selected_inr is not null and cost_kg is not null as priced
    from report.mart_feed_shed_daily s join choice using(org_id,farm_id)
    where stage='lay' and date_trunc(grain,day::timestamp)=date_trunc(grain,focus::timestamp)
), inputs as (
    select org_id,farm_id,period_start,coalesce(shed,'All laying sheds') as scope,
           count(distinct day) as days,count(*) as expected_shed_days,count(*) filter(where observed) as observed,
           count(*) filter(where not observed) as absent,count(*) filter(where observed and not priced) as unpriced,
           count(*) filter(where provisional) as provisional_days,count(*) filter(where used_kg is null) as unknown_use,
           sum(selected_inr) filter(where priced) as covered_inr,sum(cost_kg) filter(where priced) as covered_kg,
           sum(selected_inr) filter(where priced and provisional) as provisional_inr,
           sum(selected_inr) filter(where priced and not provisional) as confirmed_inr,
           sum(cost_kg) filter(where priced and not provisional) as confirmed_kg,
           sum(used_kg) filter(where used_kg is not null and live_birds>0) as supported_kg,
           sum(live_birds) filter(where used_kg is not null and live_birds>0) as supported_bird_days,
           sum(used_kg) filter(where commercial_eggs is not null) as eligible_use_kg,
           sum(commercial_eggs) filter(where used_kg is not null) as supported_eggs,
           sum(selected_inr) filter(where priced and commercial_eggs is not null) as matched_inr,
           sum(commercial_eggs) filter(where priced) as matched_eggs,
           sum(direct_kg) filter(where priced) as direct_kg,
           sum(purchased_kg) filter(where priced and purchased_kg+milled_kg=cost_kg) as purchased_kg,
           sum(milled_kg) filter(where priced and purchased_kg+milled_kg=cost_kg) as milled_kg,
           sum(cost_kg) filter(where priced and purchased_kg+milled_kg=cost_kg) as identified_kg
    from selected group by org_id,farm_id,period_start,rollup(shed)
)
select *,covered_inr/nullif(covered_kg,0) as covered_inr_per_kg,
       case when absent+unpriced+provisional_days=0 then covered_inr/nullif(covered_kg,0) end as complete_inr_per_kg,
       confirmed_inr/nullif(confirmed_kg,0) as confirmed_only_inr_per_kg,
       matched_inr/nullif(matched_eggs,0) as covered_feed_inr_per_commercial_egg,
       1000*supported_kg/nullif(supported_bird_days,0) as supported_g_per_bird,
       12*eligible_use_kg/nullif(supported_eggs,0) as supported_kg_per_dozen,
       direct_kg/nullif(covered_kg,0) as direct_share_of_selected,
       purchased_kg/nullif(identified_kg,0) as purchased_share_of_identified,
       milled_kg/nullif(identified_kg,0) as milled_share_of_identified
from inputs order by scope;

-- 2. Keep the histories separate. Compare two S2 charges, then inspect April 30.
select org_id,farm_id,day,shed,flock,live_birds,delivered_kg,closing_kg,loaded_kg,equipment_open_kg,
       equipment_close_kg,used_kg,use_inr,basis,cost_kg,selected_inr,provisional,review_reason,lot_codes,
       sum(selected_inr) filter(where day<date '2028-04-30') over w as two_day_inr
from report.mart_feed_shed_daily
where org_id='ORG-DEMO' and farm_id in ('NTR-BAGS-HIDDEN','NTR-BAGS-VISIBLE')
  and day between date '2028-04-28' and date '2028-04-30' and shed='S2' and flock='SIM-01'
window w as (partition by org_id,farm_id,shed,flock)
order by farm_id,day;

-- 3. Laying feed is one component of production. Compare farm days without joining lots.
select org_id,farm_id,day,commercial_eggs,feed_provisional,feed_cost_inr,original_expense_inr,
       adjustment_inr,release_inr,production_cost_inr,feed_cost_inr/nullif(commercial_eggs,0) as feed_inr_per_egg,
       production_cost_inr/nullif(commercial_eggs,0) as full_inr_per_egg,
       production_cost_inr-feed_cost_inr-original_expense_inr-adjustment_inr-release_inr as difference_inr
from report.mart_daily
where org_id='ORG-DEMO' and farm_id in ('NTR-BAGS-HIDDEN','NTR-BAGS-VISIBLE')
  and day between date '2028-04-28' and date '2028-04-30'
order by day,farm_id;

-- 4. One row per loaded lot. Expand receipt_draws for the ingredients. Direct purchase has its own receipt.
with raw as (
    select m.org_id,m.farm_id,m.batch_id,
           jsonb_agg(jsonb_build_object('receipt',p.source_id,'invoice',l.invoice_ref,'lot',m.lot_code,
                      'kg',-m.kg,'value_inr',-m.value_paise/100.0,'item',m.item) order by m.leg) as receipt_draws
    from ops.feed_move m join ops.feed_lot l using(org_id,farm_id,lot_code,item)
    join ops.feed_purchase p on (p.org_id,p.farm_id,p.source_id)=(l.org_id,l.farm_id,l.purchase_id)
    where m.kind='mill_input' group by m.org_id,m.farm_id,m.batch_id
)
select f.org_id,f.farm_id,f.day,f.shed,f.lot_code,f.loaded_kg,f.loaded_paise/100.0 as loaded_inr,
       l.purchase_id,l.batch_id,b.input_kg,b.loss_kg,b.output_kg,b.conversion_paise/100.0 as conversion_inr,
       b.mill_output_value_inr,r.receipt_draws
from report.fct_feed_lot_day f join ops.feed_lot l using(org_id,farm_id,lot_code,item)
left join raw r using(org_id,farm_id,batch_id)
left join report.fct_mill b on (b.org_id,b.farm_id,b.source_id)=(l.org_id,l.farm_id,l.batch_id)
where f.org_id='ORG-DEMO' and f.farm_id='NTR-BAGS-HIDDEN' and f.day=date '2028-04-28'
  and f.shed='S2' and f.flock='SIM-01' and f.loaded_kg>0 order by f.lot_code;

-- 5. Pick one closing date. Never sum snapshots across days or alternative farms.
select org_id,farm_id,day,store_id,item,valuation_group,lot_code,opening_kg,change_kg,closing_kg,
       opening_inr,change_inr,closing_inr,observation_day,observation_kind,last_observed_kg,observed_variance_kg,
       last_movement_day,unresolved_equipment,unresolved_book_kg
from report.mart_feed_stock_daily
where org_id='ORG-DEMO' and farm_id in ('NTR-CYCLE','NTR-BAGS-HIDDEN','NTR-BAGS-VISIBLE')
  and day=date '2028-05-14' and (closing_kg<>0 or unresolved_equipment)
order by farm_id,store_id,item,valuation_group;

-- 6. Exceptions. Check evidence before treating a cost as measured use.
select org_id,farm_id,day,shed,flock,basis,provisional,incomplete,review_reason,selected_inr,used_kg
from report.mart_feed_shed_daily
where org_id='ORG-DEMO' and farm_id in ('NTR-CYCLE','NTR-BAGS-HIDDEN','NTR-BAGS-VISIBLE')
  and (not expected or not observed or provisional or incomplete or review_reason is not null)
order by farm_id,day,shed,flock;

-- 7. Follow unpaid invoices through settlement. Receipts settle earlier sales.
select org_id,farm_id,day,phase,sold_hens,spent_hen_income_inr,sales_inr,cash_inr,bank_inr,receivable_inr
from report.mart_cycle_daily
where org_id='ORG-DEMO' and farm_id='NTR-CYCLE' and phase in ('exit','settlement') order by day;

-- 8. Review coverage over the whole history of each shed.
select org_id,farm_id,shed,flock,expected_days,observed_days,absent_days,unpriced_days,provisional_days,
       unknown_use_days,unexpected_days,covered_cost_inr,covered_kg,covered_inr_per_kg,period_inr_per_kg,undefined_reason
from report.mart_feed_period
where org_id='ORG-DEMO' and farm_id in ('NTR-CYCLE','NTR-BAGS-HIDDEN','NTR-BAGS-VISIBLE')
order by farm_id,shed,flock;
