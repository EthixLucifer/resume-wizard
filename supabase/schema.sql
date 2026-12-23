begin;
create table if not exists public.projects (
 id uuid primary key default gen_random_uuid(), project_name text not null, description text not null,
 impact text, tech_stack text[] not null, project_type text not null check(project_type in ('professional','personal')),
 repo_url text check(repo_url is null or (project_type='personal' and repo_url ~ '^https?://[^[:space:]]+$')),
 company_name text, role_title text, start_date text, end_date text, created_at timestamptz default now()
);
create table if not exists public.resume_template (
 id uuid primary key default gen_random_uuid(), profile_name text unique not null default 'default',
 personal_info jsonb not null, base_summary text not null, base_skills jsonb not null,
 education jsonb not null, certifications jsonb not null, other_sections jsonb, updated_at timestamptz default now()
);
create table if not exists public.tailoring_sessions (
 id uuid primary key default gen_random_uuid(), thread_id text unique not null, raw_jd_text text not null,
 optional_skills_input text, optional_projects_input text, uq_agent_output jsonb, hitl1_approved jsonb,
 extraction_agent_output jsonb, hitl2_approved jsonb, draft_resume_json jsonb, gap_report jsonb,
 excluded_project_ids uuid[] default '{}', page_count integer default 1,
 status text check(status in ('analyzing','hitl_1','extracting','hitl_2','drafting','hitl_3','exported')),
 created_at timestamptz default now(), updated_at timestamptz default now()
);
create table if not exists public.usage_events (
 id uuid primary key default gen_random_uuid(), thread_id text not null references public.tailoring_sessions(thread_id) on delete cascade,
 stage text not null, model text not null, input_tokens int, cached_tokens int, output_tokens int, thinking_tokens int,
 cost_usd numeric(16,10), created_at timestamptz default now()
);
alter table public.resume_template add column if not exists password_hash text;
alter table public.resume_template add column if not exists employment jsonb not null default '{}'::jsonb;
alter table public.tailoring_sessions add column if not exists profile_id uuid;
create index if not exists session_profile_idx on public.tailoring_sessions(profile_id, updated_at desc);
create index if not exists usage_thread_idx on public.usage_events(thread_id);
create schema if not exists wizard_graph;
revoke all on schema wizard_graph from public, anon, authenticated;
alter table public.projects enable row level security;
alter table public.resume_template enable row level security;
alter table public.tailoring_sessions enable row level security;
alter table public.usage_events enable row level security;
revoke all on public.projects, public.resume_template, public.tailoring_sessions, public.usage_events from anon, authenticated;
grant all on public.projects, public.resume_template, public.tailoring_sessions, public.usage_events to service_role;
commit;
