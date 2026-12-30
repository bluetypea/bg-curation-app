# AGENTS.md — Instruksi Operasional Agent BGbank

Baca `prd.md` dulu untuk konteks penuh. File ini adalah ringkasan kerja harian.

## Misi

Hasilkan sebanyak mungkin background animasi **4K** bernuansa bangunan/jalanan
nyata Indonesia sebelum masa aktif Google AI Ultra (~900+ CU) berakhir,
kurasi lewat web, promosikan pemenang ke gudang permanen, dan iterasi
berdasarkan feedback user.

## Peta folder

| Path | Isi |
|---|---|
| `prd.md` | PRD asli (sumber kebenaran persyaratan) |
| `LESSONS.md` | Kesalahan agent, solusi terbukti, komentar user, kaidah prompt final — WAJIB dibaca sebelum generate |
| `PLAYBOOK_PROMPT_DAN_PIPELINE_V4.md` | **Panduan utama v4 (serah terima antar-agent):** setup ComfyUI cepat T4 (`setup_flux_v2.py`), eksekusi detached anti-hang, kaidah prompt afirmatif & TSB Agent #1, 2-Pass Paired (`kantor`/`kafe_modern`), dan hasil uji `v3_preview` |
| `docs/` | Web kurasi statis GitHub Pages (`index.html`, `app.js`, `style.css`, `config.js`) |
| `supabase/schema.sql` | SQL tabel `assets`, RLS, bucket `thumbnails` |
| `scripts/read_feedback.py` | Ringkasan feedback untuk agent (approved rating≥4, notes, kategori ditolak) |
| `scripts/promote_winners.py` | Promosi approved → HF `bg-assets` + bersihkan thumbnail rejected |
| `scripts/upload_refs.py` | Upload `refs/` lokal → HF `bg-refs` |
| `scripts/common.py` | Helper env + Supabase REST + HF |
| `colab_worker/setup_comfy.py` | Instal ComfyUI + model di Colab |
| `colab_worker/worker_generate.py` | Generate batch SDXL (ComfyUI API) + upload HF/Supabase |
| `colab_worker/setup_kontext.py` | Setup ComfyUI + FLUX.1 Kontext dev 12B di Colab (model edit terbaik) |
| `colab_worker/setup_flux_v2.py` | **Rekomendasi utama v4:** ComfyUI + `flux-2-klein-4b-Q8_0.gguf` + `qwen_3_4b_fp4_flux2.safetensors` + `realesr-animevideov3.pth` (`2.4 MB`) + `--highvram --fp16-vae --fp16-unet` (~16s/img 4K di T4!) |
| `colab_worker/sample_v2.py` | Helper client cepat + `upscale_batch_anime` terpisah di luar VRAM ComfyUI + test8 |
| `colab_worker/sample_v3.py` | Preview 22 aset menyerap ilmu Agent #1 `TSB_SEQUENCER` (`16/22` approved, 0 rejected) |
| `colab_worker/sample_v4_mass.py` | **Driver massal v4 (108 aset, wave-by-wave auto-upload):** 72 BG normal + 12 prop pasangan 1:1 `#FFFFFF` (`kantor`/`kafe_modern`) + 24 panorama `wf01` `1920×768` |
| `colab_worker/setup_flux.py` | *(Legacy v1)* Setup lama dengan `qwen_3_4b.safetensors` 8 GB & `RealESRGAN_x4plus` 33 MB |
| `colab_worker/sample_refs_flux.py` | Sample i2i dari `REFERENSI/` (prompt playbook TSB, engine kontext/klein) |
| `colab_worker/sample_variations.py` | Variasi SIANG baru dari gaya `REFERENSI/` (komposisi baru, bukan pixel-identical) |
| `colab_worker/recover_samples.py` | Pulihkan batch gagal-Supabase dari `failed_manifest.jsonl` (idempotent) |
| `colab_worker/prompts.py` | Bank prompt per kategori/waktu |
| `refs/<kategori>/` | Foto referensi user (lokal, gitignore) |

## Aturan keras

1. **Zero SSD lokal** — file 4K tidak disimpan di PC Windows user. Generate &
   upload selalu dari Colab. Di PC lokal hanya kode, thumbnail hasil unduhan
   sesekali untuk inspeksi (hapus lagi bila besar).
2. **Rahasia tidak pernah ke frontend** — `HF_TOKEN` dan
   `SUPABASE_SERVICE_ROLE_KEY` hanya di `.env` / Colab Secrets / GitHub
   Secrets. `docs/` hanya boleh memakai anon key (dilindungi RLS).
   Jangan pernah commit `.env`.
3. **Tes kecil dulu** — batch pertama selalu 5–10 gambar, minta user kurasi,
   baru naik ke batch besar. Jangan bakar CU untuk ratusan gambar tanpa
   validasi kualitas.
4. **Feedback loop wajib** — sebelum batch baru: jalankan
   `python scripts/read_feedback.py`, baca `recent_notes` dan
   `rejected_by_category`, variasikan prompt/seed/pencahayaan sesuai notes.
5. **Promote hanya yang approved** — `promote_winners.py` hanya mengambil
   `status='approved'`. Jangan promosikan dari `draft`.
6. **Jangan macet diam** — worker men-print progres tiap gambar. Bila command
   Colab menggantung, cek log; jangan biarkan GPU menyala tanpa kerja.

## Loop kerja standar

```bash
# 1) Baca feedback terbaru
python scripts/read_feedback.py --out scripts/feedback_latest.json

# 2) Dry-run rencana batch (tanpa network/CU)
python colab_worker/worker_generate.py --dry-run --count 5 --mode ref

# 3) Di Colab: setup + start server (sekali per sesi)
!python colab_worker/setup_comfy.py --start-server

# 4) Tes 5 gambar dulu
!python colab_worker/worker_generate.py --count 5 --mode ref

# 5) Setelah user approve pola di web → batch besar
!python colab_worker/worker_generate.py --count 100 \
    --categories ruko,warung --times malam,sore --upload-every 25

# 6) Promosikan pemenang (dari Colab / GitHub Actions)
python scripts/promote_winners.py --dry-run
python scripts/promote_winners.py
```

## Colab via google-colab-cli

Prioritas GPU: `G4` → fallback `A100` → fallback `L4`.
Perintah persisnya mengikuti versi CLI yang terpasang — cek dengan
`colab --help` / `colab new --help` di mesin user (perintah di PRD:
`colab new --gpu G4`, lalu fallback secara berurutan bila gagal penuh).
Login OAuth sekali saja dengan `colab sessions` (langkah manual user).

Setelah batch selesai atau error fatal: hentikan runtime (`colab stop`)
agar CU tidak terbuang.

## Verifikasi lokal sebelum bilang "selesai"

```bash
python -m py_compile scripts/*.py colab_worker/*.py
node --check docs/app.js          # bila Node tersedia
python scripts/read_feedback.py --dry-run
python scripts/upload_refs.py --dry-run
python colab_worker/worker_generate.py --dry-run --count 5
```

## Hal yang hanya bisa dilakukan user (manual)

Lihat checklist di `README.md` §"Langkah manual Anda": buat dataset HF
private, proyek Supabase + user Auth + jalankan `supabase/schema.sql`,
repo GitHub + Pages, isi `.env`, kumpulkan foto `refs/`, login Colab CLI.
Agent tidak bisa membuat akun/kunci atas nama user.
