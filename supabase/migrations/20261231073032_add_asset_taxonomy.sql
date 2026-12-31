-- add_asset_taxonomy
-- Menambah kolom pengelompokan baru untuk rombak UI BGbank:
--   kind        : kelompok besar (pano = BG panjang, normal = BG biasa, prop)
--   theme       : tema di dalam kind (mis. Kampung & Hunian, Komersial & Jalan)
--   subtag      : sub-kelompok di dalam tema (UI hanya menampilkannya bila > 5 gambar)
--   time_of_day : pagi / siang / sore / malam / netral
--   width/height: ukuran akhir gambar dalam piksel
--
-- Semua kolom nullable: seluruh baris lama tetap valid apa adanya.
-- Nilai kolom-kolom ini diisi oleh backfill terpisah, bukan oleh migration ini.
-- Rollback manual (bila diperlukan): DROP kolom-kolom di atas dari public.assets.

alter table public.assets
  add column if not exists kind text
    check (kind in ('pano', 'normal', 'prop')),
  add column if not exists theme text,
  add column if not exists subtag text,
  add column if not exists time_of_day text,
  add column if not exists width integer check (width > 0),
  add column if not exists height integer check (height > 0);

comment on column public.assets.kind is
  'Kelompok besar: pano (BG panjang), normal (BG biasa 16:9), prop';
comment on column public.assets.theme is
  'Tema di dalam kind, mis. Kampung & Hunian atau Interior';
comment on column public.assets.subtag is
  'Sub-kelompok di dalam tema; UI hanya menampilkannya bila isinya lebih dari 5 gambar';
comment on column public.assets.time_of_day is
  'Waktu adegan: pagi, siang, sore, malam, atau netral';
comment on column public.assets.width is
  'Lebar gambar akhir dalam piksel (mis. 3840)';
comment on column public.assets.height is
  'Tinggi gambar akhir dalam piksel (mis. 2160, 1536, atau 2048)';

create index if not exists assets_kind_theme_idx
  on public.assets (kind, theme);
create index if not exists assets_kind_category_idx
  on public.assets (kind, category);
create index if not exists assets_subtag_idx
  on public.assets (subtag);
