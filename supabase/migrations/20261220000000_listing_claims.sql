create table public.listing_claims(
 id uuid primary key default gen_random_uuid(),
 target text not null,
 applicant uuid not null references auth.users on delete cascade,
 email text not null,
 evidence text not null check(length(trim(evidence)) between 12 and 700),
 status text not null default 'pending' check(status in ('pending','approved','rejected')),
 created_at timestamptz not null default now(),
 reviewer uuid, checked_via text, reviewed_at timestamptz,
 notified text
);
alter table public.listing_claims enable row level security;
revoke all on public.listing_claims from public, anon, authenticated;
grant select,update(notified) on public.listing_claims to service_role;
create unique index claim_owner on public.listing_claims(target) where status='approved';
create unique index claim_pending on public.listing_claims(applicant,target) where status='pending';

create function public.claim_badges() returns jsonb language sql stable security definer set search_path='' as $$
 select coalesce(jsonb_agg(c.target),'[]') from public.listing_claims c
 join auth.users u on u.id=c.applicant and u.email=c.email and u.email_confirmed_at is not null
 where c.status='approved' and not exists(select from public.member_suspensions where user_id=c.applicant)
 and (jsonb_array_length(c.target::jsonb) in (3,5) or exists(select from public.business_shops s where c.target::jsonb->>0='shop' and s.id::text=c.target::jsonb->>3 and s.owner_id=c.applicant and s.published) or exists(select from public.hobby_clubs h where c.target::jsonb->>0='club' and h.id::text=c.target::jsonb->>3 and h.owner_id=c.applicant))
$$;
grant execute on function public.claim_badges() to anon,authenticated;

create function public.process_listing_claim(actor uuid, payload jsonb) returns jsonb
language plpgsql security definer set search_path='' as $$
declare
 op text:=payload->>'action';
 k text:=payload->>'target';
 r public.listing_claims;
 mail text;
 parts jsonb;
begin
 select email into mail from auth.users where id=actor and email_confirmed_at is not null;
 if mail is null or exists(select from public.member_suspensions where user_id=actor)
 then raise exception 'Confirm your account first'; end if;
 if op='submit' then
   perform pg_advisory_xact_lock(hashtext(actor::text));
   if (select count(*) from public.listing_claims where applicant=actor and created_at>now()-interval '1 day')>=3
   then raise exception 'Daily limit reached'; end if;
   r.applicant:=actor;
 else
   if not exists(select from public.marketplace_admins where user_id=actor)
   then raise exception 'Admin required'; end if;
   if op='queue' then
     return (select coalesce(jsonb_agg(c order by c.created_at),'[]') from public.listing_claims c
       where status='pending' or notified is distinct from status);
   end if;
   select * into strict r from public.listing_claims where id=(payload->>'id')::uuid for update;
   if op='retry' and r.notified is distinct from r.status then return to_jsonb(r)||jsonb_build_object('admins',(
     select jsonb_agg(u.email) from auth.users u join public.marketplace_admins m on m.user_id=u.id
     where u.email_confirmed_at is not null and not exists(select from public.member_suspensions where user_id=u.id))); end if;
   if r.status<>'pending' or actor=r.applicant or op is null or op not in ('approve','reject')
   then raise exception 'Invalid review'; end if;
   k:=r.target;
   if op='approve' and (coalesce(length(trim(payload->>'check')),0) not between 12 and 300
     or not exists(select from auth.users where id=r.applicant and email=r.email and email_confirmed_at is not null)
     or exists(select from public.member_suspensions where user_id=r.applicant))
   then raise exception 'Verification required'; end if;
 end if;
 if op in ('submit','approve') then
   perform pg_advisory_xact_lock(1,hashtext(k));
   parts:=k::jsonb;
   if jsonb_array_length(parts)=4 then
     if parts->>0='shop' then
       perform from public.business_shops where id=(parts->>3)::uuid and owner_id=r.applicant and published and name=parts->>1 and county=parts->>2 for share;
     elsif parts->>0='club' then
       perform from public.hobby_clubs where id=(parts->>3)::uuid and owner_id=r.applicant and name=parts->>1 and county=parts->>2 for share;
     else raise exception 'Unknown listing'; end if;
     if not found then raise exception 'Registered owner required'; end if;
   end if;
   if exists(select from public.listing_claims where target=k and status='approved')
   then raise exception 'Already verified'; end if;
 end if;
 if op='submit' then
   insert into public.listing_claims(target,applicant,email,evidence)
   values(k,actor,mail,payload->>'evidence') returning * into r;
 else
   update public.listing_claims set reviewer=actor,checked_via=left(payload->>'check',300),reviewed_at=now(),
   status=case when op='approve' then 'approved' else 'rejected' end where id=r.id returning * into r;
 end if;
 return to_jsonb(r)||jsonb_build_object('admins',(
     select jsonb_agg(u.email) from auth.users u join public.marketplace_admins m on m.user_id=u.id
     where u.email_confirmed_at is not null and not exists(select from public.member_suspensions where user_id=u.id)));
end $$;
revoke all on function public.process_listing_claim(uuid,jsonb) from public,anon,authenticated;
grant execute on function public.process_listing_claim(uuid,jsonb) to service_role;
