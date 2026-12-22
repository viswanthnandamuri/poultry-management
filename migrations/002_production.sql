-- Case A supplies an event order but no calendar dates. Case B supplies a dated opening.
create table ops.shed (
    org_id text, farm_id text, shed text,
    primary key (org_id, farm_id, shed),
    foreign key (org_id, farm_id) references ops.farm
);

create table ops.flock (
    org_id text, farm_id text, flock text,
    arrival_age_days integer check (arrival_age_days >= 0),
    original_paise bigint not null check (original_paise >= 0),
    already_released_paise bigint not null check (already_released_paise between 0 and original_paise),
    release_days integer check (release_days > 0),
    primary key (org_id, farm_id, flock),
    foreign key (org_id, farm_id) references ops.farm
);

create table ops.bird_event (
    org_id text, farm_id text, source_id text, flock text not null,
    step integer not null check (step > 0), day date, reason text,
    kind text not null check (kind in ('arrival','opening','mortality','rearing_cost','transfer','correction')),
    revenue_paise bigint not null default 0 check (revenue_paise = 0),
    expense_paise bigint not null default 0 check (expense_paise = 0),
    primary key (org_id, farm_id, source_id),
    unique (org_id, farm_id, step),
    foreign key (org_id, farm_id, flock) references ops.flock,
    check (kind <> 'correction' or nullif(trim(reason),'') is not null)
);

create table ops.bird_line (
    org_id text, farm_id text, source_id text, shed text,
    birds integer not null, pool_paise bigint not null,
    primary key (org_id, farm_id, source_id, shed),
    foreign key (org_id, farm_id, source_id) references ops.bird_event,
    foreign key (org_id, farm_id, shed) references ops.shed
);

create view ops.bird_position with (security_invoker=true) as
select org_id, farm_id, shed, flock, source_id, kind, day, step,
       lead(step) over w as until_step,
       sum(birds) over w as live_birds, sum(pool_paise) over w as placement_paise
from ops.bird_event join ops.bird_line using (org_id, farm_id, source_id)
window w as (partition by org_id, farm_id, shed, flock order by step);

-- A flock is the age cohort in this pilot. Check the entire interval, including backfills.
create function ops.guard_placement() returns trigger language plpgsql as $$
begin
    perform pg_advisory_xact_lock(hashtext(new.org_id), hashtext(new.farm_id));
    if exists (
        select 1 from ops.bird_position p
        where (p.org_id,p.farm_id,p.shed) = (new.org_id,new.farm_id,new.shed)
        and (p.live_birds < 0 or p.placement_paise < 0 or
          (p.live_birds > 0 and exists (
              select 1 from ops.bird_position q
              where (q.org_id,q.farm_id,q.shed) = (p.org_id,p.farm_id,p.shed)
                and q.flock <> p.flock and q.live_birds > 0
                and int4range(q.step,q.until_step) && int4range(p.step,p.until_step)
          )))
    ) then raise exception 'Negative balance or mixed age groups in shed %', new.shed;
    end if;
    return new;
end $$;
create trigger guard_placement after insert on ops.bird_line
for each row execute function ops.guard_placement();

create function ops.guard_transfer() returns trigger language plpgsql as $$
begin
    if exists (
        select 1 from ops.bird_event e left join ops.bird_line l using (org_id,farm_id,source_id)
        where (e.org_id,e.farm_id,e.source_id) = (new.org_id,new.farm_id,new.source_id)
          and e.kind='transfer'
        group by e.org_id,e.farm_id,e.source_id
        having count(*) filter (where birds < 0) <> 1 or sum(birds) <> 0 or sum(pool_paise) <> 0
    ) then raise exception 'Unbalanced internal transfer %', new.source_id;
    end if;
    return null;
end $$;
create constraint trigger balance_transfer after insert on ops.bird_event
deferrable initially deferred for each row execute function ops.guard_transfer();
create constraint trigger balance_transfer_lines after insert on ops.bird_line
deferrable initially deferred for each row execute function ops.guard_transfer();

create table ops.bird_count (
    org_id text, farm_id text, source_id text, shed text not null, flock text not null,
    after_event text not null, observed integer not null check (observed >= 0),
    book integer not null check (book >= 0), correction_id text, reason text,
    primary key (org_id, farm_id, source_id),
    unique (org_id, farm_id, correction_id),
    foreign key (org_id, farm_id, after_event) references ops.bird_event,
    foreign key (org_id, farm_id, shed) references ops.shed,
    foreign key (org_id, farm_id, flock) references ops.flock,
    foreign key (org_id, farm_id, correction_id) references ops.bird_event
);

create table ops.feed_purchase (
    org_id text, farm_id text, source_id text, item text not null,
    supplier text, lot text, quantity numeric not null check (quantity > 0),
    unit text not null check (unit in ('kg','t')),
    landed_inr_per_kg numeric not null check (landed_inr_per_kg >= 0),
    primary key (org_id, farm_id, source_id),
    foreign key (org_id, farm_id) references ops.farm
);

create table ops.mill_batch (
    org_id text, farm_id text, source_id text, day date not null,
    formula_version text not null, output_item text not null,
    output_kg numeric not null check (output_kg > 0),
    loss_kg numeric not null check (loss_kg >= 0),
    conversion_paise bigint not null check (conversion_paise >= 0),
    primary key (org_id, farm_id, source_id),
    foreign key (org_id, farm_id) references ops.farm
);

create table ops.feed_move (
    org_id text, farm_id text, source_id text, item text, store_id text not null,
    step integer not null, day date, kind text not null, shed text, flock text,
    purchase_id text, batch_id text,
    kg numeric not null, value_paise bigint not null,
    primary key (org_id, farm_id, source_id, item),
    unique (org_id, farm_id, step),
    foreign key (org_id, farm_id) references ops.farm,
    foreign key (org_id, farm_id, purchase_id) references ops.feed_purchase,
    foreign key (org_id, farm_id, batch_id) references ops.mill_batch,
    foreign key (org_id, farm_id, shed) references ops.shed,
    foreign key (org_id, farm_id, flock) references ops.flock,
    check (kg * value_paise >= 0 and kg <> 0),
    check ((kind='receipt' and kg > 0 and purchase_id is not null)
        or (kind='mill_input' and kg < 0 and batch_id is not null)
        or (kind='mill_output' and kg > 0 and batch_id is not null)
        or (kind='issue' and kg < 0 and day is not null and shed is not null and flock is not null)
        or (kind='count_adjustment' and day is not null))
);

create table ops.feed_count (
    org_id text, farm_id text, source_id text, day date not null, item text not null,
    store_id text not null, observed_kg numeric not null check (observed_kg >= 0),
    book_kg numeric not null check (book_kg >= 0), correction_id text, reason text,
    primary key (org_id, farm_id, source_id),
    foreign key (org_id, farm_id) references ops.farm,
    foreign key (org_id, farm_id, correction_id, item) references ops.feed_move (org_id,farm_id,source_id,item),
    check (correction_id is null or nullif(trim(reason),'') is not null)
);

create table ops.expense (
    org_id text, farm_id text, source_id text, category text not null, payee text,
    service_from date not null, service_to date not null, posted_day date,
    kind text not null check (kind in ('actual','estimate','adjustment')),
    amount_paise bigint not null, adjusts text, reason text,
    primary key (org_id, farm_id, source_id),
    unique (org_id, farm_id, adjusts),
    foreign key (org_id, farm_id) references ops.farm,
    foreign key (org_id, farm_id, adjusts) references ops.expense,
    check (service_to >= service_from),
    check ((kind='adjustment' and adjusts is not null and posted_day is not null
            and nullif(trim(reason),'') is not null)
        or (kind <> 'adjustment' and adjusts is null and amount_paise >= 0))
);

create table ops.expense_split (
    org_id text, farm_id text, source_id text, day date, shed text, flock text,
    rule_version text, amount_paise bigint not null,
    primary key (org_id, farm_id, source_id, day, shed, flock, rule_version),
    foreign key (org_id, farm_id, source_id) references ops.expense,
    foreign key (org_id, farm_id, shed) references ops.shed,
    foreign key (org_id, farm_id, flock) references ops.flock
);

create table ops.flock_release (
    org_id text, farm_id text, flock text, day date, shed text,
    live_birds integer not null check (live_birds > 0),
    released_paise bigint not null check (released_paise >= 0),
    primary key (org_id, farm_id, flock, day, shed),
    foreign key (org_id, farm_id, shed) references ops.shed,
    foreign key (org_id, farm_id, flock) references ops.flock
);

-- Apply the same audit and isolation contract to all new operational tables.
do $$
declare t regclass;
begin
    for t in select oid from pg_class where relnamespace='ops'::regnamespace
          and relkind='r' and not relrowsecurity
    loop
        execute format('alter table %s add recorded_at timestamptz not null default clock_timestamp(),
                         add actor text not null default current_user', t);
        execute format('alter table %s enable row level security', t);
        execute format('alter table %s force row level security', t);
        execute format('create policy tenant on %s using (org_id = current_user)
                         with check (org_id = current_user)', t);
        execute format('grant select, insert on %s to farm_writer', t);
    end loop;
end $$;
grant select on ops.bird_position to farm_writer;
