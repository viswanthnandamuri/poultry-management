-- A complete synthetic cycle has a date spine, including non-laying days and settlement.
create table ops.cycle_day (
    org_id text, farm_id text, day date, flock text not null, age_days integer,
    phase text not null check (phase in ('rearing','lay','exit','settlement')),
    chick_paise bigint not null check (chick_paise >= 0),
    spent_hen_paise bigint not null check (spent_hen_paise >= 0),
    primary key (org_id, farm_id, day),
    foreign key (org_id, farm_id, flock) references ops.flock
);

alter table ops.bird_event drop constraint bird_event_kind_check;
alter table ops.bird_event add check (kind in
    ('arrival','opening','mortality','rearing_cost','transfer','correction','exit'));
alter table ops.disposition drop constraint disposition_reason_check;
alter table ops.disposition add check (reason in ('worker_gift','family_gift','reject','stock_loss'));

create table ops.egg_count (
    org_id text, farm_id text, source_id text, day date not null, grade text not null,
    book integer not null check (book >= 0), observed integer not null check (observed >= 0),
    reason text not null check (length(trim(reason)) > 0), correction_id text,
    primary key (org_id, farm_id, source_id),
    unique (org_id, farm_id, correction_id),
    foreign key (org_id, farm_id, grade) references ops.grade,
    foreign key (org_id, farm_id, correction_id) references ops.disposition
);

do $$
declare t regclass;
begin
    foreach t in array array['ops.cycle_day'::regclass, 'ops.egg_count'::regclass] loop
        execute format('alter table %s add recorded_at timestamptz not null default clock_timestamp(),
                         add actor text not null default current_user', t);
        execute format('alter table %s enable row level security', t);
        execute format('alter table %s force row level security', t);
        execute format('create policy tenant on %s using (org_id = current_user)
                         with check (org_id = current_user)', t);
        execute format('grant select, insert on %s to farm_writer', t);
    end loop;
end $$;

-- A chronological window avoids comparing every pair of placement intervals on each insert.
-- After any movement all live birds in that shed must belong to the arriving/remaining cohort.
create or replace function ops.guard_placement() returns trigger language plpgsql as $$
begin
    perform pg_advisory_xact_lock(hashtext(new.org_id),hashtext(new.farm_id));
    if exists (
        select 1 from (
            select sum(birds) over (order by step) as in_shed,
                   sum(birds) over w as in_flock, sum(pool_paise) over w as cost
            from ops.bird_line join ops.bird_event using (org_id,farm_id,source_id)
            where (org_id,farm_id,shed)=(new.org_id,new.farm_id,new.shed)
            window w as (partition by flock order by step)
        ) b where in_flock < 0 or cost < 0 or in_shed <> in_flock
    ) then raise exception 'Negative balance or mixed age groups in shed %', new.shed;
    end if;
    return new;
end $$;
