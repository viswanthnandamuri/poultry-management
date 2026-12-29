-- New source evidence and attributes of the existing signed ledger.
create table ops.feed_event (
    org_id text, farm_id text, event_id text check (btrim(event_id) <> ''),
    event_at timestamptz not null, day date not null,
    kind text not null check (kind in ('receive','mill','transfer','spill','load','close','equipment','exception')),
    origin text, destination text, responsible text not null check (btrim(responsible) <> ''),
    payload jsonb not null check (jsonb_typeof(payload)='object'),
    primary key (org_id,farm_id,event_id),
    foreign key (org_id,farm_id) references ops.farm,
    check (day = (event_at at time zone 'Asia/Kolkata')::date),
    check (kind <> 'transfer' or (origin is not null and destination is not null and origin <> destination))
);

create table ops.feed_recipe (
    org_id text, farm_id text, formula_version text check (btrim(formula_version) <> ''),
    targets_kg jsonb not null check (jsonb_typeof(targets_kg)='object'),
    primary key (org_id,farm_id,formula_version),
    foreign key (org_id,farm_id) references ops.farm
);

create table ops.feed_lot (
    org_id text, farm_id text, lot_code text check (btrim(lot_code) <> ''),
    item text not null, event_id text not null, invoice_ref text, purchase_id text, batch_id text,
    formula_version text, policy text not null check (policy in ('traced','pooled')),
    mixed boolean not null, packs jsonb not null, loose_kg numeric not null check (loose_kg>=0),
    primary key (org_id,farm_id,lot_code),
    unique (org_id,farm_id,purchase_id), unique (org_id,farm_id,batch_id),
    foreign key (org_id,farm_id,event_id) references ops.feed_event,
    foreign key (org_id,farm_id,purchase_id) references ops.feed_purchase,
    foreign key (org_id,farm_id,batch_id) references ops.mill_batch,
    foreign key (org_id,farm_id,formula_version) references ops.feed_recipe,
    check (num_nonnulls(purchase_id,batch_id)=1 and (batch_id is null)=(formula_version is null)),
    check (not mixed or policy='pooled')
);

-- Only replace the kind guard. Preserve the sign check, keys and legacy rows.
alter table ops.feed_move drop constraint feed_move_check1,
    add column event_id text, add column lot_code text, add column cost_key text,
    add column leg integer, add column pack_delta jsonb,
    add foreign key (org_id,farm_id,event_id) references ops.feed_event,
    add foreign key (org_id,farm_id,lot_code) references ops.feed_lot,
    add unique (org_id,farm_id,event_id,leg),
    add check ((event_id is null and leg is null and cost_key is null and lot_code is null)
            or (event_id is not null and leg is not null and leg>0 and cost_key is not null and day is not null)),
    add constraint feed_move_boundary check (
        (kind='receipt' and kg>0 and purchase_id is not null)
        or (kind='mill_input' and kg<0 and batch_id is not null)
        or (kind='mill_output' and kg>0 and batch_id is not null)
        or (kind='issue' and kg<0 and day is not null and shed is not null and flock is not null and event_id is null)
        or (kind='count_adjustment' and day is not null)
        or (event_id is not null and
            ((kind in ('transfer_in','hopper_in') and kg>0)
             or (kind in ('transfer_out','load','spill','dispense','equipment_loss','removal') and kg<0)))
    );

create table ops.feed_origin (
    org_id text, farm_id text, source_id text, item text, lot_code text,
    primary key (org_id,farm_id,source_id,item,lot_code),
    foreign key (org_id,farm_id,source_id,item) references ops.feed_move,
    foreign key (org_id,farm_id,lot_code) references ops.feed_lot
);
create table ops.issue_evidence (
    org_id text, farm_id text, source_id text, item text,
    basis text not null check (basis in ('simulated_direct','measured_direct')),
    primary key (org_id,farm_id,source_id,item),
    foreign key (org_id,farm_id,source_id,item) references ops.feed_move
);
-- One immutable calculation per changed shed close. Facts include nullable observations.
create table ops.feed_revision (
    org_id text, farm_id text, day date, shed text, flock text, revision integer check (revision>0),
    reason text not null check (btrim(reason)<>''), reviewer text not null check (btrim(reviewer)<>''),
    facts jsonb not null, lots jsonb not null,
    primary key (org_id,farm_id,day,shed,flock,revision),
    foreign key (org_id,farm_id,shed) references ops.shed,
    foreign key (org_id,farm_id,flock) references ops.flock,
    check (jsonb_typeof(facts)='object' and jsonb_typeof(lots)='array')
);
do $$
declare t regclass;
begin
    foreach t in array array['ops.feed_event'::regclass,'ops.feed_recipe'::regclass,
        'ops.feed_lot'::regclass,'ops.feed_origin'::regclass,'ops.issue_evidence'::regclass,
        'ops.feed_revision'::regclass] loop
        execute format('alter table %s add recorded_at timestamptz not null default clock_timestamp(),
                         add actor text not null default current_user',t);
        execute format('alter table %s enable row level security',t);
        execute format('alter table %s force row level security',t);
        execute format('create policy tenant on %s using (org_id=current_user) with check (org_id=current_user)',t);
        execute format('grant select, insert on %s to farm_writer',t);
    end loop;
end $$;

-- Physical and valuation balances must survive even a backdated submission. Scope by store
-- and item. A traced withdrawal cannot be financed by another lot in the same warehouse.
alter table ops.feed_lot add unique (org_id,farm_id,lot_code,item);
alter table ops.feed_move add foreign key (org_id,farm_id,lot_code,item)
    references ops.feed_lot(org_id,farm_id,lot_code,item);

create function ops.guard_bag_leg() returns trigger language plpgsql as $$
begin
    perform pg_advisory_xact_lock(hashtext(new.org_id),hashtext(new.farm_id));
    if exists (
        select 1 from (
            select sum(kg) over w as qty, sum(value_paise) over w as carrying,
                   m.day<>e.day as wrong_day
            from ops.feed_move m join ops.feed_event e using(org_id,farm_id,event_id)
            where (m.org_id,m.farm_id,m.store_id,m.item,m.cost_key)=
                (new.org_id,new.farm_id,new.store_id,new.item,new.cost_key)
            window w as (order by event_at,event_id collate "C",leg)
        ) b where qty<0 or carrying<0 or (qty=0 and carrying<>0) or wrong_day
    ) then raise exception 'Invalid bag movement or negative balance'; end if;
    if new.kind in ('transfer_in','transfer_out','load','hopper_in') and not exists (
        select 1 from ops.feed_move p
        where (p.org_id,p.farm_id,p.event_id)=(new.org_id,new.farm_id,new.event_id)
          and p.leg=case when new.leg%2=1 then new.leg+1 else new.leg-1 end
          and p.kg=-new.kg and p.value_paise=-new.value_paise and p.store_id<>new.store_id
          and ((p.kind,new.kind) in (('load','hopper_in'),('hopper_in','load'))
            or ((p.kind,new.kind) in (('transfer_in','transfer_out'),('transfer_out','transfer_in'))
                and p.lot_code=new.lot_code and p.item=new.item))
    ) then raise exception 'Unbalanced bag transfer'; end if;
    return new;
end $$;
create constraint trigger balance_bag_leg after insert on ops.feed_move
deferrable initially deferred for each row when (new.event_id is not null)
execute function ops.guard_bag_leg();
