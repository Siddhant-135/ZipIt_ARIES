-- Zip competition schema for Supabase (Postgres).
-- Run once in the Supabase SQL editor (Dashboard → SQL → New query).
--
-- RLS is ON with no policies: only the service-role key (server / Mac mini
-- worker) can read or write. Browsers never talk to these tables directly.

create extension if not exists pgcrypto;

-- One row = one grading job.
create table if not exists public.submissions (
  id              uuid primary key default gen_random_uuid(),
  user_id         text not null,
  source          text not null,                 -- full search.py text
  status          text not null default 'queued'
                  check (status in ('queued', 'running', 'done', 'rejected', 'error')),
  created_at      timestamptz not null default now(),
  claimed_at      timestamptz,
  finished_at     timestamptz,
  worker_id       text,
  heuristic_name  text,
  rejection_reasons text[] not null default '{}',
  error_message   text,
  -- Stage 1: sum(suite_weight * boards_solved)
  points          double precision,
  boards_solved   integer,
  boards_total    integer,
  -- Stage 2: during-event timing protocol on suite_8_8
  stage2_raw_s    double precision,
  stage2_norm_s   double precision,
  stage2_unstable boolean,
  stage2_detail   jsonb
);

create index if not exists submissions_status_created_idx
  on public.submissions (status, created_at);

create index if not exists submissions_user_idx
  on public.submissions (user_id);

-- Per-board outcomes from stage 1 (analytics / admin).
create table if not exists public.results (
  id              uuid primary key default gen_random_uuid(),
  submission_id   uuid not null references public.submissions(id) on delete cascade,
  suite           text not null,
  board           text not null,
  solved          boolean not null,
  status          text,
  time_ms         double precision,
  expansions      bigint,
  backtracks      bigint,
  backtrack_cells bigint,
  unique (submission_id, suite, board)
);

create index if not exists results_submission_idx
  on public.results (submission_id);

-- Mac mini liveness.
create table if not exists public.grader_heartbeat (
  worker_id           text primary key,
  last_seen           timestamptz not null default now(),
  status              text,
  current_submission  uuid references public.submissions(id) on delete set null
);

-- Best finished submission per user (points desc, then faster normalised time).
create or replace view public.leaderboard as
select distinct on (user_id)
  user_id,
  id as submission_id,
  heuristic_name,
  points,
  boards_solved,
  boards_total,
  stage2_raw_s,
  stage2_norm_s,
  stage2_unstable,
  finished_at
from public.submissions
where status = 'done'
order by
  user_id,
  points desc nulls last,
  stage2_norm_s asc nulls last,
  finished_at asc;

-- Atomic claim: one queued row → running, for this worker. Safe under concurrency.
create or replace function public.claim_next_submission(p_worker text)
returns setof public.submissions
language plpgsql
as $$
begin
  return query
  with cte as (
    select id
    from public.submissions
    where status = 'queued'
    order by created_at
    for update skip locked
    limit 1
  )
  update public.submissions s
  set status = 'running',
      claimed_at = now(),
      worker_id = p_worker
  from cte
  where s.id = cte.id
  returning s.*;
end;
$$;

alter table public.submissions enable row level security;
alter table public.results enable row level security;
alter table public.grader_heartbeat enable row level security;
-- Intentionally no policies: anon/authenticated get nothing; service_role bypasses RLS.
