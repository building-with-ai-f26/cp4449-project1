-- 0003: group trip votes. Run in the Supabase SQL Editor: dev first, prod only after review.
-- A planner makes a poll (an AI-made deck of the trip so far + the choices still open); friends vote on it.
-- Only the Flask server touches these tables, using the secret key (which bypasses RLS).

create table if not exists public.group_polls (
  id                uuid primary key default gen_random_uuid(),  -- random, unguessable: the friends' voting link
  planner_key_hash  text not null,                                -- sha256 of the planner's private key (status page)
  deck              jsonb not null,                               -- what friends see: decided parts + options
  created_at        timestamptz not null default now(),
  constraint group_polls_deck_size check (pg_column_size(deck) < 40000)
);

create table if not exists public.group_votes (
  id          uuid primary key default gen_random_uuid(),
  poll_id     uuid not null references public.group_polls (id) on delete cascade,
  name        text not null check (char_length(name) between 1 and 40),
  answers     jsonb not null,
  created_at  timestamptz not null default now(),
  constraint group_votes_answers_size check (pg_column_size(answers) < 4000)
);
create index if not exists group_votes_poll_id on public.group_votes (poll_id, created_at);

-- Same lock-down as trips: RLS on with no policies, public roles revoked, only the server's secret key gets in.
alter table public.group_polls enable row level security;
alter table public.group_votes enable row level security;
revoke all on table public.group_polls, public.group_votes from anon, authenticated;
grant select, insert, update, delete on table public.group_polls, public.group_votes to service_role;
