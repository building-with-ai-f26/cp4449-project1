-- 0004: the class trip. The planner publishes one trip + its group vote; everyone sees it under the "Class trip" tab.
-- Run in the Supabase SQL Editor: dev first, prod only after review and a backup.
-- Only the Flask server touches this table, using the secret key (which bypasses RLS).

create table if not exists public.published_trips (
  slot             text primary key default 'class' check (slot = 'class'),  -- one published trip at a time
  poll_id          uuid not null references public.group_polls (id) on delete cascade,
  decided          jsonb not null,           -- read-only copy of the planner's trip, kept up to date by their calendar
  editor_key_hash  text not null,            -- sha256 of the key the planner's browser uses to update or unpublish
  updated_at       timestamptz not null default now(),
  constraint published_trips_decided_size check (pg_column_size(decided) < 40000)
);

-- Same lock-down as the other tables: RLS on with no policies, public roles revoked, only the secret key gets in.
alter table public.published_trips enable row level security;
revoke all on table public.published_trips from anon, authenticated;
grant select, insert, update, delete on table public.published_trips to service_role;
