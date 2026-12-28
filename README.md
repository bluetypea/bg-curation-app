# BGbank — Generator & Kurasi Background Indonesia 4K

Memproduksi stok background animasi **4K** (3840×2160) bangunan/jalanan nyata
Indonesia memakai Colab + ComfyUI, dikurasi lewat web, lalu aset pemenang
dipromosikan ke gudang permanen. Semua 4K langsung di-upload dari Colab ke
Hugging Face — **tidak ada file 4K di PC lokal**. Biaya tambahan **$0**
(GitHub Pages + Supabase Free + Hugging Face Free Private).

Arsitektur & PRD lengkap: [`prd.md`](prd.md).

```text
refs/ (foto Anda) → ComfyUI Colab (ControlNet Depth / T2I + upscale 4K)
  → HF bg-drafts (4K) + Supabase thumbnails (480px) & tabel assets
  → Web kurasi GitHub Pages (login, approve/reject/rating/notes)
  → promote_winners.py → HF bg-assets (permanen, per kategori)
  → read_feedback.py → agent iterasi batch berikutnya
```

## Langkah manual Anda (±45–60 menit, sekali di awal)

### 1. Hugging Face

1. Buat 3 **Private Dataset**: `bg-refs`, `bg-drafts`, `bg-assets`
   (di huggingface.co → New Dataset).
2. Buat 1 **Access Token (Write)** di Settings → Access Tokens.

### 2. Supabase

1. Buat 1 proyek baru (Free).
2. **Authentication → Users → Add user**: buat 1 user email+password
   (akun admin web kurasi Anda).
3. **SQL Editor → New query**: buka [`supabase/schema.sql`](supabase/schema.sql),
   jalankan seluruh isinya (tabel `assets`, RLS, bucket privat `thumbnails`).
4. Catat dari **Settings → API Keys** (dashboard baru):
   `Project URL` (juga terlihat di Settings → General / URL browser
   `project/<ref>/...`), **publishable key** (`sb_publishable_...`,
   pengganti anon key), dan **secret key** (`sb_secret_...`, pengganti
   service_role — hanya untuk server/.env, JANGAN ke frontend).

### 3. GitHub Pages

1. Buat repo (mis. `bg-curation-app`) dari folder ini.
2. **Settings → Pages**: Source = branch utama, folder = `/docs`.
3. Isi [`docs/config.js`](docs/config.js) (= salinan `config.example.js`)
   dengan Project URL + anon key. Anon key aman tampil di frontend karena
   RLS hanya mengizinkan user yang login. **Jangan pernah** isi
   service_role key di sini.

### 4. File `.env` lokal

```bash
cp .env.example .env   # Windows: copy .env.example .env
```

Isi `HF_TOKEN`, `HF_USERNAME`, `SUPABASE_URL`, `SUPABASE_ANON_KEY`,
`SUPABASE_SERVICE_ROLE_KEY`. File `.env` sudah di-`.gitignore`.

### 5. Foto referensi

Kumpulkan foto rumah/jalanan/ruko Anda ke `refs/kampung/`, `refs/perumahan/`,
`refs/ruko/`, `refs/warung/` (detail: [`refs/README.md`](refs/README.md)),
lalu agent akan upload ke HF `bg-refs` dengan `scripts/upload_refs.py`.

### 6. Terminal Colab

Di **Linux/macOS/WSL2** jalankan `colab sessions` sekali untuk login OAuth
akun Google AI Ultra Anda. (Di Windows native tanpa WSL2, CLI Colab resmi
tidak didukung — pakai WSL2.)

## Tugas Anda selama ±1 minggu

- Buka web GitHub Pages tiap beberapa jam: **Approve / Reject, Rating 1–5,
  tulis Notes** pada gambar draft (dari HP/PC bisa).
- Shortcut: `A` approve · `R` reject · `1–5` rating · `←`/`→` navigasi ·
  `Esc` tutup. Notes auto-save saat pindah gambar.
- Beri arahan singkat ke agent, mis. *"Baca feedback terbaru dan jalankan
  100 gambar lagi untuk kategori ruko malam."*
- Di akhir masa langganan: setelah semua pemenang `promoted`, hapus
  dataset `bg-drafts` manual di Hugging Face.

## Yang dikerjakan agent

- Seluruh struktur proyek ini (folder, `.gitignore`, `AGENTS.md`, SQL).
- Web kurasi `docs/` (login, filter, grid 24/halaman, signed URL).
- Pipeline Colab: `colab_worker/setup_comfy.py` + `worker_generate.py`
  (GPU otomatis G4 → A100 → L4 via google-colab-cli).
- Tes 5–10 gambar pertama untuk validasi, lalu batch besar sesuai feedback.
- `scripts/promote_winners.py` berkala untuk memindahkan pemenang.

## Perintah cepat

```bash
pip install -r requirements.txt

python scripts/read_feedback.py            # ringkasan feedback untuk agent
python scripts/upload_refs.py --dry-run    # intip foto yang akan di-upload
python colab_worker/worker_generate.py --dry-run --count 5

# Di dalam Colab:
!python colab_worker/setup_comfy.py --start-server
!python colab_worker/worker_generate.py --count 5 --mode ref   # tes dulu!
```

## Keamanan (penting)

| Rahasia | Boleh hidup di | Tidak boleh |
|---|---|---|
| `HF_TOKEN`, `SUPABASE_SERVICE_ROLE_KEY` | `.env` lokal, Colab Secrets, GitHub Secrets | kode `docs/` (Pages), Git |
| `SUPABASE_ANON_KEY` | `docs/config.js` (publik by design, RLS yang menjaga) | — |

Semua aset gambar **private**: bucket `thumbnails` privat (akses web via
signed URL berumur 1 jam) dan repo HF private.

## Troubleshooting singkat

- **Web: "Config belum diisi"** — `docs/config.js` masih placeholder.
- **Login gagal** — pastikan user dibuat di Authentication → Users, dan
  `schema.sql` sudah dijalankan (policy `authenticated`).
- **Grid kosong** — belum ada batch ter-upload, atau filter status masih
  mengunci `draft` padahal semua sudah dikurasi. Klik Refresh.
- **ComfyUI tidak menjawab** — jalankan `setup_comfy.py --start-server`
  di Colab dan tunggu log `[server] ComfyUI aktif`.
- **Upload batch gagal** — worker tidak menghapus file lokal; cek
  `failed_manifest.jsonl` di workdir Colab untuk retry manual.
- **Thumbnail rejected menumpuk** — jalankan `promote_winners.py`
  (sekalian membersihkan thumbnail rejected dari bucket).
