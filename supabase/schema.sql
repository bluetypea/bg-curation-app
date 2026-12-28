-- =====================================================================
-- BGbank — Skema Supabase (jalankan SEKALI di Supabase Dashboard →
-- SQL Editor → New query → Run)
--
-- Prasyarat manual (Dashboard):
--   1. Authentication → Users → Add user (email + password admin Anda)
--      untuk login web kurasi.
--   2. SQL di bawah membuat: tabel public.assets + RLS + index,
--      bucket privat `thumbnails` + policy storage, dan trigger updated_at.
-- =====================================================================

-- ---------------------------------------------------------------------
-- 1) Tabel assets (sesuai PRD §3A, ditambah check status & updated_at)
-- ---------------------------------------------------------------------
create table if not exists public.assets (
  id uuid primary key default gen_random_uuid(),
  batch_name text not null,
  category text not null,              -- 'kampung' | 'perumahan' | 'ruko' | 'warung' | 'jalan'
  status text not null default 'draft'
    check (status in ('draft', 'approved', 'rejected', 'promoted')),
  rating smallint check (rating between 1 and 5),
  notes text,                          -- catatan feedback user untuk agent
  prompt text not null,
  negative_prompt text,
  seed bigint,
  model_name text,
  ref_image text,                      -- nama file foto referensi yang dipakai (nullable = T2I)
  workflow_json jsonb,                 -- workflow API ComfyUI lengkap
  hf_draft_path text not null,         -- path di repo bg-drafts: <category>/<batch>/<file>
  hf_perm_path text,                   -- path di repo bg-assets setelah dipromote
  thumb_path text not null,            -- path di bucket 'thumbnails'
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- Index untuk filter web kurasi + query script agent
create index if not exists assets_status_idx        on public.assets (status);
create index if not exists assets_category_idx      on public.assets (category);
create index if not exists assets_batch_idx         on public.assets (batch_name);
create index if not exists assets_created_at_idx    on public.assets (created_at desc);
create index if not exists assets_status_rating_idx on public.assets (status, rating);

-- updated_at otomatis setiap UPDATE (kurasi approve/rating/notes)
create or replace function public.set_updated_at()
returns trigger
language plpgsql
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

drop trigger if exists assets_set_updated_at on public.assets;
create trigger assets_set_updated_at
before update on public.assets
for each row execute function public.set_updated_at();

-- ---------------------------------------------------------------------
-- 2) Row Level Security: hanya user terautentikasi (admin) yang boleh akses
--    Role `authenticated` = akun admin yang Anda buat di Authentication.
--    anon key TIDAK bisa membaca tabel ini sama sekali.
-- ---------------------------------------------------------------------
alter table public.assets enable row level security;

drop policy if exists "Admin only access" on public.assets;
create policy "Admin only access"
on public.assets
for all
to authenticated
using (true)
with check (true);

-- Hak akses tabel: WAJIB di proyek Supabase baru (tabel di schema public
-- tidak otomatis ter-grant ke role API; tanpa ini PostgREST membalas
-- 403 / permission denied untuk service_role maupun authenticated).
grant select, insert, update, delete on public.assets to service_role, authenticated;

-- ---------------------------------------------------------------------
-- 3) Storage bucket privat `thumbnails` (480px WebP ~25 KB per gambar)
-- ---------------------------------------------------------------------
insert into storage.buckets (id, name, public)
values ('thumbnails', 'thumbnails', false)
on conflict (id) do nothing;

-- Policy storage: hanya authenticated yang bisa baca/tulis bucket ini.
-- Web membaca lewat signed URL berumur pendek (createSignedUrls).
drop policy if exists "thumbnails select authenticated" on storage.objects;
drop policy if exists "thumbnails insert authenticated" on storage.objects;
drop policy if exists "thumbnails update authenticated" on storage.objects;
drop policy if exists "thumbnails delete authenticated" on storage.objects;

create policy "thumbnails select authenticated"
on storage.objects for select
to authenticated
using (bucket_id = 'thumbnails');

create policy "thumbnails insert authenticated"
on storage.objects for insert
to authenticated
with check (bucket_id = 'thumbnails');

create policy "thumbnails update authenticated"
on storage.objects for update
to authenticated
using (bucket_id = 'thumbnails')
with check (bucket_id = 'thumbnails');

create policy "thumbnails delete authenticated"
on storage.objects for delete
to authenticated
using (bucket_id = 'thumbnails');

-- ---------------------------------------------------------------------
-- Verifikasi cepat setelah Run:
--   select status, count(*) from public.assets group by status;
--   select id, name, public from storage.buckets where id = 'thumbnails';
-- ---------------------------------------------------------------------
