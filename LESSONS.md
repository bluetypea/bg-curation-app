# BGbank — Catatan Kesalahan, Solusi Terbaik, dan Komentar User

> Dibuat atas permintaan user (29 Des 2026) agar kesalahan tidak terulang.
> Status: file ini di folder plan OpenCode. Langkah permanen berikutnya
> (agent eksekusi): salin file ini menjadi `BGbank/LESSONS.md` dan rujuk
> dari `AGENTS.md`, lalu rawat di sana.
> CATATAN KEAMANAN: file ini sengaja TIDAK berisi token/key/password apa pun.

---

## 1. Komentar user (verbatim dari web kurasi, via read_feedback)

1. ruang_tamu: "harusnya tv dibuat menghadap sofa" (muncul di 2 batch berbeda)
2. kamar (rejected): "harusnya kamar tidak ada jendela ke luar di sisi itu, karena pintunya mengarah ke ruang tengah, aneh"
3. kamar: "harusnya kamar tidak ada jendela di situ, karena kalau keluar pintu jadinya keluar rumah dong? harusnya tanpa jendela saja"
4. perumahan: "rumah lumayan bagus, tapi pintu harusnya cuma 1 daun saja, itu aneh ada 3 pintu"
5. perumahan: "bagus, tapi terlalu sempit luasnya"
6. ruko: "bagus untuk ruko, tapi pintunya anomali, harusnya semua pintu cuma 1 daun pintu"
7. kampung: "untuk jalan panjang mungkin bisa render sekaligus, 1 referensi saja, dan gas 10 langsung, dengan aspect ratio panjang entah itu 25x10 mungkin? saya tidak tau, coba riset, aspect ratio untuk generate panjang gimana baiknya, agar hasilnya dapat bg panjang yang bersambung smooth"

Komentar lisan di chat (sama mengikatnya):
8. Semua view harus front-facing lurus / sedikit menyamping saja; jangan diagonal parah.
9. Rumah/pagar tidak boleh menghalangi pintu; kalau ada pagar harus tidak menutupi pintu — lebih baik tanpa pagar.
10. Hasil malam terlalu gelap semua dan jelek; yang diminta variasi dari referensi, jangan sangat mirip, harusnya siang.
11. Prompt selalu mengunci style ke "soft painterly watercolor" — padahal style bisa mengikuti gambar referensi; hasilnya sama semua dan banyak yang mirip referensi.
12. Panorama: burik/burem, tidak konsisten memanjang ke samping; ganti referensi (ditanyakan apakah ganti referensi lambat — jawaban terbukti: tidak).
13. Komentar jangan terlihat seperti mengedit prompt; komentar dan prompt harus beda.
14. Steps: di PC lokal max 20 detik/gambar dengan 4 steps — steps banyak bukan berarti lebih bagus.

## 2. KAIDAH PROMPT FINAL (dari komentar user di atas)

- **Style mengikuti referensi.** Prompt default TIDAK mengandung kata style
  (tanpa "watercolor"/"webtoon"/dsb). Kalimat baku:
  "Keep the exact same art style, medium, linework, and color palette as
  the reference image — do not change the style at all."
  Style dibawa latent referensi. Pengecualian hanya job eksperimen
  style-shift yang disengaja dan diberi label di filename.
- **Konten harus bervariasi dari anchor** (bukan meniru layout):
  prompt mendeskripsikan penempatan objek/warna rumah yang berbeda.
- **Front-facing**: straight-on eye-level, maksimal ~15° menyamping.
  Dilarang diagonal/tiga-perempat curam/dutch tilt.
- **Tanpa pagar**: NO fence/gate/enclosing wall di depan rumah eksterior.
- **Pintu tepat satu, satu daun**: "Exactly ONE single-panel door only
  (one door leaf — no double door, no multiple doors)". Pintu terlihat
  penuh, tidak terhalang apa pun, ada walkway kosong menuju pintu.
- **Kamar tanpa jendela sama sekali** (windowless; pintu ke ruang tengah).
- **TV menghadap sofa**: sofa membelakangi kamera di foreground, layar TV
  di dinding jauh jelas menghadap sofa.
- **Perumahan framing lebar lega**, tidak sempit/terpotong rapat.
- **Waktu siang terang** (pagi/siang/sore). Malam hanya bila diminta,
  dengan penekanan exposure terang terbaca (pre-grading playbook).
- `notes` di DB khusus komentar user — script TIDAK BOLEH mengisinya.
  Field `prompt` adalah resep generate (read-only di web).

## 3. MODEL & STEPS — jawaban yang benar

- Steps adalah resep per model, BUKAN keunggulan Colab/GPU.
  - FLUX.2 [klein] 4B (lokal user, playbook §1): **distilled, optimal 4 steps**,
    CFG 1.0, euler + Flux2Scheduler, ConditioningZeroOut. Draft 1024x576
    ±8.7s, i2i 1280x720 ±25s warm di RX 6700 XT. Steps ekstra TIDAK
    menaikkan kualitas (cenderung jenuh/drift).
  - FLUX.1 Kontext dev 12B: **non-distilled, butuh ±20 steps** (resep resmi:
    FluxGuidance 2.5, CFG 1.0, euler/simple, FluxKontextImageScale,
    ReferenceLatent hanya di positive). 24 steps yang sempat dipakai
    hampir tidak berbeda dari 20 — hanya buang waktu.
- Bobot: klein GGUF Q8 diffusion 4.01–4.30 GB (+encoder Qwen 7.49–8.04 GB
  di RAM, VAE 0.31–0.34 GB). Kontext fp8_scaled diffusion 11.90 GB
  (+t5xxl fp8 5.16 GB, clip_l 0.25 GB, ae 0.34 GB; total ±17.65 GB).
- **Aturan pemilihan engine per GPU (terbukti):**
  - GPU premium (G4/A100/L4/H100) → Kontext layak (puluhan detik/gambar).
  - T4 (→ semua premium 503 berulang kali) → klein. Kontext di T4 =
    offloading RAM↔VRAM tiap step → ±4–6 menit/gambar (terukur). Merekomendasikan
    Kontext di T4 adalah kesalahan agent.
- App driver mendukung keduanya: `--engine klein|kontext`, override env
  `BG_ENGINE` (sesuaikan dengan GPU yang benar-benar didapat sesi itu).

## 4. PANORAMA JALAN PANJANG — riset & solusi terbukti

- Rasio terbaik: **32:9 (3.56:1)** — cocok dengan anchor BARRU10 (2688x756).
  Generate ±2560x720 (atau native anchor ±2 MP), deliver lebar mengikuti
  aspek (3840 / 5120).
- **JANGAN pakai Seamless Tiling pada workflow ref-guided**: patch
  SeamlessTiling/SeamlessTilingVAE membungkus atensi antar tepian →
  sisi kanan terduplikasi/pucat hancur (terbukti di pano batch-1).
- **Pure T2I panorama juga bermasalah**: burem (2x upscale 2560→5120) dan
  perspektif mengada-ngada (vanishing point tengah), tidak konsisten
  sebagai strip (terbukti di pano2).
- **Solusi terbaik terbukti (pano3)**: edit i2i klein dari anchor panorama
  asli, TANPA tiling, ±2 MP native anchor, deliver 3840px. Strip konsisten
  dari referensi, kanan utuh, tajam. Anchor digilir (BARRU10 32:9,
  prop_jalanan11 2.5:1, jalan_panjang_dekatkampus 1.83:1) — **ganti
  referensi tidak memperlambat** (model tetap loaded; hanya upload+encode).
- Tiling hanya sebagai eksperimen terpisah di T2I bila loop mulus sempurna
  benar-benar dibutuhkan; verifikasi visual tepian wajib.

## 5. Kesalahan agent & solusi (kronologis, agar tidak terulang)

1. **Terlalu malam + terlalu gelap.** Semua sample awal siang→malam
   (template playbook) padahal user minta variasi siang. Template malam
   playbook ditulis untuk klein; di Kontext hasilnya crushed-black,
   melanggar aturan pre-grading-nya sendiri. → Default siang; malam
   hanya bila diminta, selalu inspeksi brightness visual dulu.
2. **Mengunci style "soft painterly watercolor" di semua prompt.**
   Menghomogenkan hasil dan melawan style asli anchor (cel-shaded
   vibrant teras, webtoon flat interior, watercolor muted gang).
   → Lihat kaidah §2. Wajib inspeksi: bandingkan gaya hasil vs anchor.
3. **Hasil terlalu mirip referensi.** i2i edit mempertahankan layout.
   → Prompt wajib mendeskripsikan penempatan/warna berbeda; pano pakai
   strategi §4. Tetap inspeksi kesamaan visual sebelum lapor selesai.
4. **Memilih Kontext 24 steps di T4.** Lihat §3. → Engine adaptif per GPU.
5. **Seamless Tiling merusak pano ref-guided.** Lihat §4. → Tanpa tiling.
6. **Upload batch all-or-nothing** (`upload_every=len`): crash Supabase
   di tengah = semua terasa hilang. → `upload_every=5` di semua driver
   batch; hasil ter-upload bertahap dan aman.
7. **Crash parsing JSON respons kosong gateway** (insert PostgREST
   balas body kosong/non-JSON; `RequestsJSONDecodeError` berbasis
   simplejson TIDAK selalu subclass ValueError → catch `Exception`).
   Diperbaiki di `worker_generate.SupabaseAdmin.insert_asset`
   (Prefer: return=representation + safe parse) dan `scripts/common.py`
   (`_json_or_none`). Plus `recover_samples.py` idempotent dari
   `failed_manifest.jsonl` (skip yang sudah ada via hf_draft_path).
8. **Path HF dobel folder batch** (`kategori/batch/batch/file`) karena
   staging dest sudah mengandung kategori/batch lalu `path_in_repo`
   menambahkannya lagi — DB `hf_draft_path` jadi tidak cocok dengan HF
   (promote akan gagal unduh). Diperbaiki di `BatchUploader` (dest =
   staging/<kategori>/<filename>) dan 58 path DB dimigrasi diverifikasi
   terhadap listing HF nyata (0 missing).
9. **Notes tercemar label script** (27 baris) sehingga kotak komentar
   user terlihat seperti prompt yang sudah terisi/bisa diedit.
   → Semua label dikosongkan (0 komentar user hilang); driver mengisi
   `notes: None`; UI: prompt = "hanya tampilan", komentar = milik user.
10. **Kegagalan exec Colab berulang yang membuang ±1 jam:**
    - `colab exec` menyisipkan arg kernel `-f kernel.json` → argparse
      wajib `parse_known_args()` di semua script Colab.
    - Cache modul kernel: menimpa file `.py` tidak cukup — import
      memakai modul lama dari sesi kernel yang sama. → `restart-kernel`
      (atau sesi baru) setelah mengubah library yang diimpor driver.
    - Env kernel persisten antar-exec: `SKIP_PANO=1` dari exec
      sebelumnya membuat pano jadi 0 job. → parsing env eksplisit 1/0
      dan selalu kirim override yang jelas tiap exec.
    - **Connection lost saat exec dimulai setelah sesi idle** + client
      lokal menggantung ±50 menit tanpa output. → Alur wajib: sesi baru
      → setup → generate **berurutan tanpa jeda**; verifikasi `sessions`
      tepat sebelum exec; jangan menahan sesi idle lama (Colab juga
      mem-prune sesi idle); setelah batch selesai verifikasi jumlah
      baris per batch_name di Supabase, jangan percaya exit code exec.
    - Jangan memulai exec kedua saat exec pertama masih berjalan.
11. **GPU premium selalu 503** (G4/A100/L4/H100, berkali-kali dicoba);
    yang berhasil T4 / T4 high-mem. → Coba premium satu putaran singkat,
    langsung fallback T4; jangan loop retry lama.
12. **Supabase proyek baru tidak auto-grant**: query assets balas
    403/42501 permission denied walau tabel+bucket+user sudah ada dan
    SQL "Success. No rows returned" (normal untuk DDL). → `schema.sql`
    kini berisi GRANT SELECT/INSERT/UPDATE/DELETE ON assets TO
    service_role, authenticated.
13. **Folder REFERENSI ikut ter-commit ke repo GitHub PUBLIK** (35 gambar,
    via `git add -A`) — user belum memutuskan penghapusannya.
    → PENDING keputusan user: hapus dari history (force-push) +
    gitignore `REFERENSI/`. Jangan commit folder data user tanpa cek dulu.
14. **Higiene rahasia**: user sempat menempel token HF write, password DB,
    dan password login di chat. → Rekomendasi tercatat: rotasi token HF,
    reset password DB bila perlu, ganti password login yang kuat.
    `.env` terverifikasi TIDAK pernah masuk Git (remote 404). Anon/
    publishable key aman di frontend (RLS); secret/service_role hanya
    di .env/VM. Password DB tidak dipakai pipeline REST — jangan disimpan
    di .env/frontend. (Nilai rahasia TIDAK dicatat di file ini.)
15. **Kewajiban inspeksi visual**: batch dinyatakan selesai hanya setelah
    thumbnail representatif dilihat (termasuk tepian kanan pano, eksposur
    malam, dan kepatuhan aturan user). Beberapa batch terlanjur dilaporkan
    sebelum inspeksi cukup — jangan ulangi.

16. **DDL constraint harus dipilih berdasarkan NAMA, bukan urutan baris.**
    Script pertama memilih `rows[0]` dari pg_constraint yang ternyata
    constraint *rating*; akibatnya constraint rating ter-drop dan
    constraint status lama (tanpa 'ragu') tetap ada → update status
    'ragu' balas 400. Perbaikan terbukti: query terurut nama, drop
    `assets_status_check` lama, rename yang berisi definisi status,
    lalu pulihkan `assets_rating_check` ((rating>=1) AND (rating<=5)).
    Wajib verifikasi definisi SEMUA constraint setelah ALTER.

## 6. Resep yang terbukti berhasil (jalur Colab — WSL GeminiAgent)

Sumber operasional: `F:\COLAB_GOOGLE\README_COLAB_WSL_AGENT.md`.
Ringkasan alur yang berhasil berkali-kali:
1. `wsl -d GeminiAgent -e /home/agent/.local/bin/colab sessions` + `usage`
   (hanya distro GeminiAgent; jangan sentuh Ubuntu-24.04; jangan baca keyring).
2. Buat sesi (premium sekali putaran → T4). **Langsung lanjut tanpa jeda**:
   transfer Windows→WSL via UNC `\\wsl.localhost\GeminiAgent\home\agent\...`
   (automount=false), buat folder remote dulu (upload gagal 500 bila
   folder remote belum ada — pakai exec mkdir kecil), upload script+refs.
3. Exec setup sesuai engine (`setup_flux.py` untuk klein+T4;
   `setup_kontext.py` hanya bila GPU premium didapat) `--timeout 0`.
4. Exec driver generate dengan secret via `--env` (jangan upload `.env`),
   upload_every=5, print progres per gambar (flush).
5. Verifikasi: hitung baris Supabase per batch_name + unduh/inspeksi
   thumbnail sampel.
6. **Sesi dimatikan di akhir blok kerja** (`colab stop`) dan diverifikasi
   (`sessions` kosong, `usage` rate 0.00) — kecuali user secara eksplisit
   meminta ditahan, dengan sadar risiko prune otomatis saat idle.

## 7. Status terakhir terverifikasi (29 Des 2026)

- Colab: OFF (0 sesi, 0.00 CU/hr), saldo 982.46 CU.
- Supabase: tabel assets + bucket thumbnails privat + 1 akun admin;
  GRANT beres. Total aset terakhir terverifikasi 68 (draft 57,
  approved 5, rejected 6, promoted 0) — batch4 menghasilkan 0
  (exec mati di detik pertama, Connection lost).
- HF: `bg-drafts` 58 file pada saat listing terakhir (sebelum batch3
  normal+pano+pano2+pano3 menambah lagi; path DB sudah dimigrasi);
  `bg-assets` 0 file (promote belum pernah dijalankan);
  `bg-refs` 0 file (referensi belum pernah di-upload ke HF).
- Keputusan user yang masih pending: (a) hapus REFERENSI dari GitHub
  publik atau tidak, (b) rotasi rahasia yang sempat ter-paste,
  (c) jalankan ulang batch4 (style-follow-ref) dengan alur anti-putus §5.10,
  (d) promote approved ke bg-assets bila sudah final.

## 8. Pembelajaran tambahan (29 Des 2026): timing jujur + workflow yang benar + QC gate

### 8.1 Bedah waktu (dari log sesi-sesi Colab)
- **Install/setup per sesi baru**: clone ComfyUI + pip + unduh model
  (klein ±12.6 GB / Kontext ±17.6 GB) ≈ 2–5 menit. Cepat karena CDN HF.
- **Generate klein (resep lokal)**: terukur ±40 detik/gambar wall-clock
  (14 gambar = 9.5 menit termasuk upload+postprocess). Rinciannya:
  sampling 4 steps hanya belasan detik; sisanya upload referensi,
  encode teks (Qwen 8 GB), decode, postprocess Pillow 4K WebP q95
  (CPU beberapa detik), upload HF/Supabase saat flush.
- **Generate Kontext di T4**: ±4–6 menit/gambar (offloading, §3).
- **Pano ±2 MP**: ±80 detik/gambar (piksel 2.2× dari 0.92 MP).
- **"1 jam menunggu" kemarin BUKAN waktu generate**: dua exec mati di
  detik pertama (`Connection was lost` setelah sesi idle) lalu client
  lokal menggantung ±52–54 menit menunggu koneksi mati. Ditambah
  percobaan GPU premium yang 503 dan setup ulang tiap sesi baru.
- Lokal user "max 20 detik/gambar" = waktu generate murni di GUI yang
  sudah warm (tanpa upload/postprocess/4K/upload jaringan), model muat
  penuh VRAM. T4 tidak "jauh lebih hebat" untuk beban ini: bandwidth
  memori T4 (320 GB/s) di bawah RX 6700 XT (384 GB/s), dan keunggulan
  aslinya hanya muncul bila model muat VRAM. Resolusi normal kita
  (0.92 MP) sama dengan lokal; yang mahal adalah pano ±2 MP dan
  terutama offload Kontext.

### 8.2 Kesalahan arsitektur yang baru disadari: workflow 02 vs 01
- Driver selama ini meniru workflow `02` (edit pixel-aligned: latent
  mengikuti ukuran gambar referensi 0.92 MP) → hasil pasti mirip layout.
- Untuk VARIASI, playbook menyediakan workflow `01` (StyleRef) yang
  benar: EmptyFlux2LatentImage TETAP 1280x720, anchor di-encode hanya
  **0.5 MP** (pengaruh layout kecil, style yang diwariskan), prompt
  diawali REFERENCE USAGE RULE (pinjam hanya linework/shading/harmoni
  warna; DILARANG meniru layout/posisi pintu-jendela; ciptakan warna
  dinding & setting baru). Inilah mekanisme anti-tiru yang hilang.
- Riset web mengonfirmasi: klein distilled sweet spot ±1 MP, 4 steps
  adalah yang dilatihkan ("more steps rarely helps") — docs resmi
  ComfyUI FLUX.2 Klein + panduan komunitas 2026.
- Kekurangan node pada driver lama: tidak ada upscale model — output
  0.92 MP diperbesar Lanczos ke 3840px sehingga burem ("burik").
  Perbaikan: tambahkan UpscaleModelLoader + ImageUpscaleWithModel
  (RealESRGAN_x4plus, file terverifikasi) sebelum SaveImage, bandingkan
  tajamnya vs Lanczos pada 2 gambar tes.

### 8.3 Kewajiban QC sebelum gambar diserahkan ke user (baru)
Gambar rusak/jelek/tidak sesuai kriteria TIDAK boleh dikirim untuk
diperiksa user. Setiap batch wajib lolos:
1. **Metrik otomatis per gambar** (di driver, sebelum upload):
   dimensi sesuai target; mean luminance (flag <35 crushed / >245 blown);
   Laplacian variance untuk blur (bandingkan dengan ambang dari anchor);
   khusus pano: selisih mean luminance sepertiga kiri vs kanan
   (flag fade >25%).
2. **Inspeksi visual agent atas SEMUA thumbnail batch** (bukan sampel):
   front-facing, pintu tepat 1 daun dan tidak terhalang, tanpa pagar,
   kamar tanpa jendela, TV hadap sofa, style mengikuti anchor
   masing-masing (bukan seragam), tidak meniru layout anchor.
3. **Gagal QC** → jangan upload; catat ke manifest kegagalan berisi
   metrik + alasan, coba ulang maks 2× dengan seed/prompt disesuaikan;
   tetap gagal → laporkan sebagai gagal (jujur), jangan diserahkan.
4. **Anti-hang**: pantau output exec; bila `[1/N]` tidak muncul dalam
   ±4 menit atau muncul `Connection was lost`, hentikan client, buat
   sesi baru — jangan menunggu puluhan menit pada koneksi mati.
   Alur baku: sesi baru → setup → generate berurutan tanpa jeda idle.

### 8.4 Studi referensi (sebelum generate massal berikutnya)
REFERENSI memuat cluster gaya berbeda yang harus dibaca per anchor,
bukan diseragamkan: watercolor muted (BARU2susi, AGEN2), watercolor
cerah (AGEN1, BARRU10), cel-shaded vibrant (TERAS_* (1).jpeg dkk.),
webtoon flat (KAMAR, RUANG_TAMU, TERAS malam), pano foto/ilustrasi
(prop_jalanan11, jalan_panjang_dekatkampus). Untuk tiap anchor catat:
palet, jenis linework, shading, sudut kamera khas — lalu prompt hanya
mengatur isi scene; style diwariskan latent referensi pada 0.5 MP
(workflow 01).

### 8.5 Aturan kepemilikan user (29 Des 2026) — workflow & dokumentasi lokal READ-ONLY
- File workflow lokal (`F:\COLAB_GOOGLE\workflows\*.json`) dan dokumentasi
  lokal (`PROMPT_PLAYBOOK_TSB_COMFY.md`, `README_SETUP_PC_RX6700XT.md`,
  `README_COLAB_WSL_AGENT.md`, playbook lain di folder induk) TIDAK BOLEH
  diedit/di-overwrite/dirapikan oleh agent BGbank. Hanya boleh DIBACA.
  Alasan user: sudah matang dikerjakan agent sebelumnya.
- Implementasi di `BGbank/colab_worker/` adalah kode BGbank sendiri yang
  *meniru* graf workflow lokal (dibaca, lalu diimplementasikan di kode
  BGbank) — file aslinya tidak disentuh. Bila ada keraguan soal graf/
  parameter, baca ulang file lokalnya apa adanya; jangan "memperbaiki"
  file lokalnya. Perubahan hanya boleh hidup di kode BGbank.
