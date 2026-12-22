-- Fresh synthetic databases only. A tenant login never owns the ledger.
create schema ops;
create schema report;
revoke create on schema public from public;

create table ops.farm (
    org_id text, farm_id text, store_id text not null,
    timezone text not null check (timezone = 'Asia/Kolkata'),
    currency text not null check (currency = 'INR'),
    primary key (org_id, farm_id)
);

create table ops.grade (
    org_id text, farm_id text, grade text, commercial boolean not null,
    treatment text not null,
    primary key (org_id, farm_id, grade),
    foreign key (org_id, farm_id) references ops.farm
);

create table ops.collection (
    org_id text, farm_id text, source_id text, day date not null,
    shed text not null, flock text not null, slot time not null,
    collected_at timestamptz not null,
    primary key (org_id, farm_id, source_id),
    unique (org_id, farm_id, day, shed, flock, slot),
    check (day = (collected_at at time zone 'Asia/Kolkata')::date),
    foreign key (org_id, farm_id) references ops.farm
);

create table ops.collection_line (
    org_id text, farm_id text, source_id text, grade text,
    eggs integer not null check (eggs >= 0),
    primary key (org_id, farm_id, source_id, grade),
    foreign key (org_id, farm_id, source_id) references ops.collection,
    foreign key (org_id, farm_id, grade) references ops.grade
);

create table ops.cost_pool (
    org_id text, farm_id text, day date, source_id text not null,
    cost_paise bigint not null check (cost_paise >= 0),
    primary key (org_id, farm_id, day),
    foreign key (org_id, farm_id) references ops.farm
);

create table ops.disposition (
    org_id text, farm_id text, source_id text, day date not null,
    grade text not null, eggs integer not null check (eggs > 0),
    reason text not null check (reason in ('worker_gift','family_gift','reject')),
    primary key (org_id, farm_id, source_id),
    foreign key (org_id, farm_id, grade) references ops.grade
);

create table ops.quote (
    org_id text, farm_id text, source_id text, market text not null,
    provider text not null, day date not null, basis_eggs integer not null check (basis_eggs > 0),
    revision integer not null check (revision > 0),
    rate_inr numeric not null check (rate_inr > 0),
    per_egg_paise numeric generated always as (rate_inr * 100 / basis_eggs) stored,
    primary key (org_id, farm_id, source_id),
    unique (org_id, farm_id, market, provider, day, basis_eggs, revision),
    foreign key (org_id, farm_id) references ops.farm
);

create table ops.agreement (
    org_id text, farm_id text, source_id text, buyer text not null, grade text not null,
    effective_from date not null, effective_until date,
    discount_paise integer not null check (discount_paise >= 0),
    credit_days integer not null check (credit_days >= 0),
    primary key (org_id, farm_id, source_id),
    check (effective_until is null or effective_from < effective_until),
    foreign key (org_id, farm_id, grade) references ops.grade
);

-- Case B has one dispatch line and one invoice line per invoice.
create table ops.dispatch (
    org_id text, farm_id text, source_id text, day date not null,
    pickup_at timestamptz, buyer text not null, grade text not null,
    quantity integer not null check (quantity > 0),
    unit text not null check (unit in ('eggs','trays')),
    unit_eggs integer not null check (unit_eggs > 0 and (unit = 'trays' or unit_eggs = 1)),
    eggs integer generated always as (quantity * unit_eggs) stored,
    agreement_id text,
    primary key (org_id, farm_id, source_id),
    check (day = (pickup_at at time zone 'Asia/Kolkata')::date),
    foreign key (org_id, farm_id, grade) references ops.grade,
    foreign key (org_id, farm_id, agreement_id) references ops.agreement
);

create table ops.invoice (
    org_id text, farm_id text, invoice_id text, quote_id text not null,
    discount_paise integer not null check (discount_paise >= 0),
    price_paise integer not null check (price_paise > 0),
    total_paise bigint not null check (total_paise > 0), due_day date not null,
    primary key (org_id, farm_id, invoice_id),
    foreign key (org_id, farm_id, invoice_id) references ops.dispatch,
    foreign key (org_id, farm_id, quote_id) references ops.quote
);

create table ops.receipt (
    org_id text, farm_id text, source_id text, value_day date not null,
    method text not null check (method in ('bank','cash')),
    amount_paise bigint not null check (amount_paise > 0),
    primary key (org_id, farm_id, source_id),
    foreign key (org_id, farm_id) references ops.farm
);

create table ops.allocation (
    org_id text, farm_id text, source_id text, invoice_id text,
    applied_paise bigint not null check (applied_paise > 0),
    primary key (org_id, farm_id, source_id, invoice_id),
    foreign key (org_id, farm_id, source_id) references ops.receipt,
    foreign key (org_id, farm_id, invoice_id) references ops.invoice
);

-- Each synthetic tenant signs in as its organization. No client-set tenant variable.
do $$
declare t regclass;
begin
    for t in select oid from pg_class where relnamespace='ops'::regnamespace and relkind='r'
    loop
        execute format('alter table %s add recorded_at timestamptz not null default clock_timestamp(),
                         add actor text not null default current_user', t);
        execute format('alter table %s enable row level security', t);
        execute format('alter table %s force row level security', t);
        execute format('create policy tenant on %s using (org_id = current_user)
                         with check (org_id = current_user)', t);
    end loop;
end $$;

grant usage on schema ops, report to farm_writer;
grant select, insert on all tables in schema ops to farm_writer;

-- One common sequence for physical checks and costing. Missing times in this
-- fixture explicitly mean after both collections. Equal times receive first.
create view ops.movement with (security_invoker=true) as
select org_id, farm_id, day, collected_at as event_at, source_id, grade,
       'collection'::text as kind, eggs as delta
from ops.collection join ops.collection_line using (org_id, farm_id, source_id)
union all
select org_id, farm_id, day, pickup_at, source_id, grade, 'sale', -eggs from ops.dispatch
union all
select org_id, farm_id, day, null, source_id, grade, reason, -eggs from ops.disposition;

create view ops.stock_run with (security_invoker=true) as
select *, sum(delta) over (
    partition by org_id, farm_id, grade
    order by day, event_at nulls last, (kind <> 'collection'), kind, source_id
    rows unbounded preceding
) as on_hand
from ops.movement;
grant select on ops.movement, ops.stock_run to farm_writer;
