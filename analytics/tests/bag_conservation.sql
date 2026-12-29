-- Transfers and loads each have a matched counter-entry. Dispensing is a separate boundary.
select org_id,farm_id,source_id from {{ ref('fct_feed_carry') }}
where stock_kg<0 or stock_paise<0 or (stock_kg=0 and stock_paise<>0)
   or (kg<0 and value_paise is distinct from round(kg*(stock_paise-value_paise)/nullif(stock_kg-kg,0)))
union all
select org_id,farm_id,event_id from {{ ref('fct_feed_carry') }}
where kind in ('transfer_in','transfer_out','load','hopper_in')
group by org_id,farm_id,event_id,(leg-1)/2
having sum(kg)<>0 or sum(value_paise)<>0 or count(*)<>2
union all
select org_id,farm_id,lot_code from {{ ref('fct_feed_lot_day') }}
where opening_kg+delivered_kg+incoming_kg-returned_kg-outgoing_kg-spill_kg-loaded_kg<>closing_kg
union all
select org_id,farm_id,shed from {{ ref('fct_feed_daily') }}
where (basis='delivery_proxy' and (used_kg is not null or loaded_kg is not null or not provisional))
   or (basis='equipment_balance' and
       equipment_open_kg+loaded_kg-equipment_loss_kg-removal_kg-equipment_close_kg<>used_kg)
   or (cost_paise is null)<>incomplete
   or (used_kg is null and used_paise is not null)
