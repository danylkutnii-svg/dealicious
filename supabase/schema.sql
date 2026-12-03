-- Dealicious: общий «дом» на двоих
create table if not exists public.households(id text primary key, created_at timestamptz default now());
create table if not exists public.members(user_id uuid primary key references auth.users on delete cascade, household text not null references public.households(id) on delete cascade, joined_at timestamptz default now());
create table if not exists public.docs(household text not null references public.households(id) on delete cascade, path text not null, data jsonb, updated_at timestamptz default now(), primary key(household, path));
alter table public.docs replica identity full;
alter table public.households enable row level security;
alter table public.members enable row level security;
alter table public.docs enable row level security;

create or replace function public.my_household() returns text language sql stable security definer set search_path = public
as $$ select household from members where user_id = auth.uid() $$;

drop policy if exists docs_rw on public.docs;
create policy docs_rw on public.docs for all to authenticated using (household = public.my_household()) with check (household = public.my_household());
drop policy if exists members_r on public.members;
create policy members_r on public.members for select to authenticated using (user_id = auth.uid() or household = public.my_household());
drop policy if exists households_r on public.households;
create policy households_r on public.households for select to authenticated using (id = public.my_household());

create or replace function public.create_household() returns text language plpgsql security definer set search_path = public as $$
declare c text; abc text := 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
begin
  if auth.uid() is null then raise exception 'not signed in'; end if;
  loop
    c := ''; for i in 1..6 loop c := c || substr(abc, 1 + floor(random() * length(abc))::int, 1); end loop;
    exit when not exists (select 1 from households where id = c);
  end loop;
  insert into households(id) values (c);
  insert into members(user_id, household) values (auth.uid(), c) on conflict (user_id) do update set household = excluded.household;
  return c;
end $$;

create or replace function public.join_household(code text) returns boolean language plpgsql security definer set search_path = public as $$
begin
  if auth.uid() is null then return false; end if;
  if not exists (select 1 from households where id = upper(trim(code))) then return false; end if;
  insert into members(user_id, household) values (auth.uid(), upper(trim(code))) on conflict (user_id) do update set household = excluded.household;
  return true;
end $$;

revoke all on function public.create_household() from public, anon;
revoke all on function public.join_household(text) from public, anon;
grant execute on function public.create_household() to authenticated;
grant execute on function public.join_household(text) to authenticated;
grant select, insert, update, delete on public.docs to authenticated;
grant select on public.members, public.households to authenticated;

do $$ begin
  alter publication supabase_realtime add table public.docs;
exception when duplicate_object then null; end $$;
