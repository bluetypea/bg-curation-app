Berikut adalah **PRD (Product Requirements Document)** lengkap yang bisa langsung Anda simpan sebagai file `PRD.md` di folder proyek Anda untuk dibaca oleh **OpenCode**, diikuti pembagian tugas yang jelas antara **Anda (Manual)** dan **Agent (OpenCode)**.

---

# PRD: Indonesian BG Asset Generator, Curation Web & Agent Feedback Loop

## 1. Tujuan & Batasan Proyek
* **Tujuan:** Menghasilkan stok *background* (BG) animasi resolusi **4K** bernuansa bangunan/jalanan nyata Indonesia sebanyak mungkin sebelum masa aktif **Google AI Ultra (900+ CU)** berakhir (~1 minggu lagi), mengkurasi hasil terbaik lewat website, mempromosikan aset pemenang ke gudang permanen, dan memberi *feedback* ke agent untuk iterasi berikutnya.
* **Batasan Utama:**
  * **Zero SSD Lokal:** File 4K tidak disimpan di PC lokal (upload langsung dari VM Colab).
  * **Biaya Tambahan $0:** Hanya memakai layanan gratis (GitHub Pages, Supabase Free, Hugging Face Free Private 100 GB).
  * **Keamanan:** Semua aset gambar bersifat *private*; tidak ada `HF_TOKEN` atau `SUPABASE_SERVICE_ROLE_KEY` di kode frontend GitHub Pages.

---

## 2. Arsitektur & Alur Data

```text
[Foto Referensi User (refs/)]
        │
        ▼
[OpenCode Agent] ──(baca feedback: approved + notes)──┐
        │                                             │
        ▼ (google-colab-cli: G4 -> A100 -> L4)        │
[Google Colab + ComfyUI Headless]                     │
   ├─ Generate 4K WebP (q95) + Thumbnail 480px WebP   │
   └─ Per 20-30 gambar (background thread):           │
        ├─ Upload 4K ──► HF Dataset: `bg-drafts`      │
        └─ Upload Thumb + Metadata ──► Supabase       │
                                          │           │
                                          ▼           │
[Web Kurasi (GitHub Pages + Auth)] ◄──────┘           │
   └─ User Login -> Review Grid -> Approve/Reject/Notes
                                          │
                                          ▼
[Script `promote_winners.py` (di Colab / GitHub Actions)]
   ├─ Copy 4K status=`approved` dari `bg-drafts` ──► HF `bg-assets` (Permanen)
   ├─ Update status=`promoted` di Supabase
   └─ Hapus thumbnail status=`rejected` dari Supabase Storage
```

---

## 3. Spesifikasi Teknis Komponen

### A. Database & Storage (Supabase Free)
1. **Supabase Auth:** Email/Password untuk 1 akun admin (Anda).
2. **Storage Bucket:** 1 bucket privat bernama `thumbnails` (hanya menyimpan gambar preview `480px` WebP ~25 KB; RLS: hanya user terautentikasi yang bisa membaca/menulis).
3. **Tabel PostgreSQL `assets`:**
   ```sql
   create table public.assets (
     id uuid primary key default gen_random_uuid(),
     batch_name text not null,
     category text not null,              -- misal: 'kampung', 'perumahan', 'ruko', 'warung'
     status text not null default 'draft', -- 'draft' | 'approved' | 'rejected' | 'promoted'
     rating smallint check (rating between 1 and 5),
     notes text,                          -- catatan feedback user untuk agent
     prompt text not null,
     negative_prompt text,
     seed bigint,
     model_name text,
     ref_image text,                      -- nama file foto referensi yang dipakai
     workflow_json jsonb,                 -- workflow API ComfyUI lengkap
     hf_draft_path text not null,         -- path di repo bg-drafts
     hf_perm_path text,                   -- path di repo bg-assets setelah dipromote
     thumb_path text not null,            -- path di bucket 'thumbnails'
     created_at timestamptz default now()
   );

   alter table public.assets enable row level security;

   create policy "Admin only access"
   on public.assets
   for all
   to authenticated
   using (true)
   with check (true);
   ```

### B. Penyimpanan 4K (Hugging Face Private Datasets)
* **`<username>/bg-refs`** *(atau folder `refs/` di `bg-drafts`)*: Menyimpan foto referensi rumah/bangunan buatan Anda.
* **`<username>/bg-drafts`**: Gudang sementara seluruh hasil 4K (1 commit per batch isi 20–30 gambar via `HfApi.upload_folder`). Akan dihapus total setelah semua kurasi selesai.
* **`<username>/bg-assets`**: Gudang permanen khusus gambar berstatus `approved` → `promoted`, tersusun rapi per kategori (`kampung/`, `perumahan/`, `ruko/`, dll.).

### C. Web Kurasi Statis (GitHub Pages)
* Dibangun dengan HTML/CSS/Vanilla JS + `@supabase/supabase-js` CDN (tanpa proses build rumit agar cepat rilis).
* **Fitur Wajib:**
  1. **Halaman Login** (Supabase Auth email/password).
  2. **Dashboard Ringkas:** Jumlah gambar `draft`, `approved`, `rejected`, `promoted`.
  3. **Filter:** Berdasarkan `status`, `batch_name`, dan `category`.
  4. **Grid Galeri + Pagination:** Maksimal 24 thumbnail per halaman (`createSignedUrls` dari bucket `thumbnails` agar aman & hemat bandwidth).
  5. **Modal Detail & Kurasi Cepat:**
     * Tampil gambar besar, `prompt`, `seed`, `category`, `ref_image`.
     * Tombol & *Keyboard Shortcut*: **`A`** (Approve), **`R`** (Reject), **`1–5`** (Rating), dan kotak **`Notes`** (auto-save saat pindah gambar).

### D. Pipeline Colab + ComfyUI (`colab_worker/`)
* **Pemilihan GPU otomatis:** Prioritas `colab new --gpu G4` → fallback `A100` → fallback `L4`.
* **Workflow ComfyUI Headless:**
  * Terhubung ke server lokal ComfyUI (`127.0.0.1:8188`).
  * Mendukung mode **Reference-Guided** (input foto dari `refs/` → **ControlNet Depth/Canny** agar proporsi rumah Indonesia realistis) + **Base Generation** (`1344x768` atau rasio 16:9) + **4K Upscale** (3840x2160).
* **Batching & Guardrail:**
  * Print progres setiap selesai 1 gambar (mencegah `--timeout` 30 detik `google-colab-cli`).
  * Setiap **20–30 gambar**, jalankan *background thread*: konversi ke **4K WebP (q95)** + **Thumbnail 480px WebP (q75)** → upload folder ke HF `bg-drafts` (1 commit) → upload thumbnail ke Supabase Storage → insert baris ke tabel `assets`.
  * Matikan runtime (`colab stop`) otomatis saat target batch selesai atau terjadi error fatal.

### E. Agent Feedback Loop & Promoter Scripts
1. **`scripts/read_feedback.py`:** Mengambil ringkasan dari Supabase (`status = 'approved'` & `rating >= 4`, semua `notes`, serta daftar `category` yang paling sering ditolak) dalam format JSON ringkas untuk dibaca OpenCode sebelum merancang batch berikutnya.
2. **`scripts/promote_winners.py`:**
   * Query Supabase semua baris `status = 'approved'`.
   * Mengunduh sementara ke `/tmp` (di Colab atau GitHub Actions, **bukan PC lokal**), upload dalam batch ke HF `bg-assets`, update status di Supabase jadi `promoted` + isi `hf_perm_path`, lalu hapus file `/tmp`.
   * Menghapus thumbnail milik baris `status = 'rejected'` dari Supabase Storage agar kuota 1 GB tetap lega.

---

## 4. Pembagian Kerja: Manual Anda vs Agent OpenCode

### A. Yang HARUS ANDA Lakukan Manual (Estimasi: 45–60 Menit di Awal)

1. **Siapkan Akun & Kunci API:**
   * **Hugging Face:** Buat 2–3 *Private Dataset* (`bg-refs`, `bg-drafts`, `bg-assets`) dan buat 1 **Access Token (Write)**.
   * **Supabase:** Buat 1 proyek baru → buka menu **Authentication > Users** dan buat 1 user (email + password Anda untuk login web kurasi) → buat 1 *Private Bucket* bernama `thumbnails` → catat `Project URL`, `anon key`, dan `service_role key`.
   * **GitHub:** Buat 1 repository (misal `bg-curation-app`) dan aktifkan **GitHub Pages** di Settings.
2. **Setup Terminal Colab (1x saja):**
   * Pastikan berada di **Linux / macOS / WSL2 (Windows)**.
   * Buka `colab.research.google.com` di browser, lalu di terminal jalankan `colab sessions` untuk login OAuth akun Google AI Ultra Anda.
3. **Siapkan Foto Referensi Sendiri:**
   * Kumpulkan foto rumah/jalanan/ruko Anda dan kelompokkan dalam folder lokal (misal `refs/kampung/`, `refs/perumahan/`, `refs/ruko/`).
4. **Buat File `.env` Lokal:**
   * Isi dengan `HF_TOKEN`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, dan `HF_USERNAME` (jangan pernah di-commit ke Git).
5. **Tugas Anda Selama 1 Minggu ke Depan:**
   * Membuka web GitHub Pages setiap beberapa jam (bisa dari HP/PC) untuk **klik Approve/Reject, kasih Rating, dan tulis Notes** pada gambar draft.
   * Memberi arahan singkat ke OpenCode (misal: *"Baca feedback terbaru dan jalankan 100 gambar lagi untuk kategori ruko malam"*).
   * Di akhir langganan (setelah semua pemenang berstatus `promoted`), hapus dataset `bg-drafts` secara manual di Hugging Face.

---

### B. Yang Dikerjakan AGENT (OpenCode)

1. **Inisialisasi Proyek & Database:**
   * Membuat struktur folder proyek, `.gitignore` (melindungi `.env` & `refs/`), dan `AGENTS.md`.
   * Menjalankan/memberikan SQL untuk tabel `assets` & policy bucket `thumbnails` di Supabase.
2. **Membangun Web Kurasi (`docs/` atau `web/`):**
   * Menulis `index.html` + `app.js` lengkap dengan login Supabase Auth, grid pagination, shortcut keyboard, filter, dan input `notes`, lalu push ke GitHub Pages.
3. **Mengupload Referensi & Membangun Worker Colab:**
   * Meng-upload folder `refs/` Anda ke HF `bg-refs`.
   * Membuat skrip instalasi ComfyUI + node ControlNet/Upscaler di Colab dan `worker_generate.py` (mode API headless + batch upload 20–30 gambar).
4. **Mengoperasikan Loop Riset & Generate:**
   * Menyewa GPU Colab (`G4` / `A100` / `L4`) via `google-colab-cli`.
   * Menjalankan tes 5–10 gambar pertama dulu untuk Anda cek kualitasnya di web sebelum membakar banyak CU.
   * Membaca `scripts/read_feedback.py` setiap kali batch baru akan dijalankan, memvariasikan *seed*, pencahayaan, dan *prompt* sesuai `notes` Anda.
   * Menjalankan `scripts/promote_winners.py` secara berkala di Colab untuk memindahkan aset pemenang ke `bg-assets`.

---

### Cara Memulai Langsung dengan OpenCode
Setelah Anda menyelesaikan langkah manual 1–4 di atas, simpan teks PRD ini sebagai `PRD.md` di folder proyek Anda, lalu berikan perintah awal ini ke OpenCode:

> *"Baca `PRD.md`. Buat struktur folder proyek, file `.gitignore`, `AGENTS.md`, skrip SQL Supabase, dan bangun web kurasi statis di folder `docs/` agar siap di-deploy ke GitHub Pages. Setelah itu buatkan skrip `scripts/read_feedback.py`, `scripts/promote_winners.py`, dan `colab_worker/setup_comfy.py` untuk persiapan tes 5 gambar pertama di Colab."*