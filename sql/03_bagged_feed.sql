-- Poultry Farm DEV. Run each SELECT separately after ./run db bags.
-- 1. One shed, two days, two independent observation modes. Do not add across farms.
-- Both differences should be zero where there is enough evidence. NULL means unobserved.
with days as (
    select org_id,farm_id,day,shed,flock,opening_kg,delivered_kg,delivered_paise,
           incoming_kg,returned_kg,outgoing_kg,spill_kg,closing_kg,
           logged_kg,count_loaded_kg,loaded_kg,loaded_paise,
           equipment_open_kg,equipment_close_kg,equipment_loss_kg,removal_kg,
           used_kg,used_paise,basis,provisional,problem,cost_kg,cost_paise,
           lag(closing_kg) over w as previous_close,
           lag(equipment_close_kg) over w as previous_hopper
    from report.fct_feed_daily
    where org_id='ORG-DEMO' and farm_id in ('NTR-BAGS-HIDDEN','NTR-BAGS-VISIBLE')
      and shed='S2' and flock='SIM-01' and day between date '2028-04-28' and date '2028-04-29'
    window w as (partition by org_id,farm_id,shed,flock order by day)
)
select farm_id,day,shed,flock,opening_kg,delivered_kg,delivered_paise/100.0 as delivery_inr,
       closing_kg,logged_kg,count_loaded_kg,loaded_kg,loaded_paise/100.0 as loaded_inr,
       opening_kg+delivered_kg+incoming_kg-returned_kg-outgoing_kg-spill_kg-closing_kg-loaded_kg as bag_difference,
       opening_kg-previous_close as overnight_difference,
       equipment_open_kg,equipment_close_kg,equipment_open_kg-previous_hopper as hopper_overnight_difference,
       equipment_open_kg+loaded_kg-equipment_loss_kg-removal_kg-equipment_close_kg-used_kg as hopper_difference,
       used_kg,used_paise/100.0 as use_inr,basis,provisional,problem,cost_paise/100.0 as egg_feed_inr,
       sum(cost_paise) over w/100.0 as two_day_feed_inr,
       round((sum(cost_paise) over w)/100.0/nullif(sum(cost_kg) over w,0),6) as two_day_inr_per_kg
from days window w as (partition by org_id,farm_id,shed,flock)
order by farm_id,day;

-- 2. Trace one load-based production charge to the mill and the original receipt lots.
-- Aggregate each run before joining the shed. Expand receipt_draws in DBeaver.
-- No measured split is claimed for a mixed hopper. Here the cost boundary is the bag load.
with raw as (
    select m.org_id,m.farm_id,m.batch_id,sum(-m.kg) as inputs_kg,sum(-m.value_paise) as raw_paise,
           jsonb_agg(jsonb_build_object('item',m.item,'lot',l.lot_code,'invoice',l.invoice_ref,
                     'line',p.source_id,'supplier_lot',p.lot,'draw_kg',-m.kg,
                     'receipt_inr_per_kg',p.landed_inr_per_kg,'draw_inr',-m.value_paise/100.0)
                     order by m.leg) as receipt_draws
    from ops.feed_move m
    join ops.feed_lot l using(org_id,farm_id,lot_code,item)
    join ops.feed_purchase p on (p.org_id,p.farm_id,p.source_id)=(l.org_id,l.farm_id,l.purchase_id)
    where m.org_id='ORG-DEMO' and m.farm_id='NTR-BAGS-HIDDEN' and m.kind='mill_input'
    group by m.org_id,m.farm_id,m.batch_id
), loads as (
    select org_id,farm_id,day,shed,flock,lot_code,loaded_kg,loaded_paise,
           sum(loaded_paise) over (partition by org_id,farm_id,day,shed,flock) as all_lots_paise
    from report.fct_feed_lot_day
    where org_id='ORG-DEMO' and farm_id='NTR-BAGS-HIDDEN'
      and day=date '2028-04-28' and shed='S2' and flock='SIM-01'
)
select a.day,a.shed,c.feed_basis,a.lot_code,a.loaded_kg,a.loaded_paise/100.0 as mill_lot_charge_inr,
       (a.all_lots_paise-a.loaded_paise)/100.0 as other_feed_inr,c.feed_paise/100.0 as shed_feed_inr,
       c.feed_paise-a.all_lots_paise as shed_difference_paise,
       d.feed_cost_inr as farm_feed_inr,d.production_cost_inr,d.commercial_eggs,d.cost_per_commercial_egg_inr,
       b.source_id as run_id,b.formula_version,r.inputs_kg,b.loss_kg,b.output_kg,
       r.inputs_kg-b.loss_kg-b.output_kg as mill_difference_kg,
       r.raw_paise/100.0 as ingredients_inr,b.conversion_paise/100.0 as conversion_inr,
       o.value_paise/100.0 as batch_inr,o.value_paise-r.raw_paise-b.conversion_paise as mill_difference_paise,
       round(o.value_paise/100.0/b.output_kg,6) as run_inr_per_kg,r.receipt_draws
from loads a
join report.fct_shed_cost c using(org_id,farm_id,day,shed,flock)
join report.mart_daily d using(org_id,farm_id,day)
join ops.feed_lot l using(org_id,farm_id,lot_code)
join raw r using(org_id,farm_id,batch_id)
join ops.mill_batch b on (b.org_id,b.farm_id,b.source_id)=(l.org_id,l.farm_id,l.batch_id)
join ops.feed_move o on (o.org_id,o.farm_id,o.batch_id)=(b.org_id,b.farm_id,b.source_id) and o.kind='mill_output'
where a.lot_code='M-042' and c.feed_basis in ('logged_load','count_load');
