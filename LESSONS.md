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

## 9. Pembaruan v2–v4 (29 Des 2026): Root Cause Lambat T4, Fix Bug Klon, & Feedback `v3_preview`

> Panduan operasional lengkap & kaidah prompt siap serah terima antar-agent: lihat **`PLAYBOOK_PROMPT_DAN_PIPELINE_V4.md`**.

- **Akar lambat T4 terpecahkan secara empiris (`bgbank_v2`, T4 High-RAM `2.17 CU/hr`):**
  - Encoder lama `qwen_3_4b.safetensors` (`8.04 GB`) → diganti **`qwen_3_4b_fp4_flux2.safetensors`** (`3.58 GiB`, `full load: True`).
  - Upscaler lama `RealESRGAN_x4plus.pth` (`33.4 MB`, `4×` `5120×2880` di dalam loop ComfyUI) → diganti **`realesr-animevideov3.pth`** (`2.4 MB`, SRVGGNetCompact) **di luar loop ComfyUI** (`POST /free` lalu batch `spandrel` `fp16`).
  - Flag wajib T4 (`sm_75`): `--highvram --fp16-vae --fp16-unet` → total model `7.88 GB` muat 100% di VRAM, **0 offload**.
  - **Hasil ukur nyata:** normal `1280×720` **`15.4–15.9s`** + upscale 4K **`0.57–0.59s`**; panorama `wf01` `1920×768` (`anchor=0.45 MP`) **`21.7–21.9s`** + upscale **`0.92–0.94s`** (2× lebih cepat dari `wf02` `44.6s`!).
- **Bug `sample_mass.py` lama (penyebab hasil klon):** rumus `WALL_COLORS[(v*2)%6]` & `FEATURES[v%4]` mengunci semua eksterior ke 3 klon rumah; `build_prompt` memaksa `pos_ronda`/`jalan_gang` jadi `"Indonesian house front"`; kamar putih steril; ruang tamu menaruh blok hitam TV di foreground. Semua diperbaiki di `sample_v3.py` & `sample_v4_mass.py`.
- **Bug 2-pintu di `FLUX.2 klein` (`CFG=1.0`):** mengulang kata `"NO double door / NO second door"` di prompt positif justru memancing pintu kedua → ganti dengan deskripsi positif afirmatif.
- **Feedback verbatim user pada `v3_preview_20261229_085459` (`16/22` langsung `approved`, `0 rejected`):**
  1. `ruang_tamu` (#7): *"harusnya tidak ada lampu samping sofa, ini bagus sebenarnya"* → hapus *floor lamp* samping sofa.
  2. `kamar` (#13): *"lampu di meja sepertinya tidak perlu, karena di indonesia nyaris tidak ada orang biasa begini."* → hapus *bedside/table lamp*.
  3. `kantor` (#16): *"perlu cetak tanpa meja, dan meja kantor bisa digenerate terpisah (background putih bersih)"* → cetak `kantor` clean + 2-Pass Paired prop `meja_kantor`/`kursi_kantor` `1:1` `#FFFFFF` dari BG tersebut.
  4. `kafe_modern` (#15): *"cetak scene cafe, lalu pisahkan kursinya atau mejanya, tapi nanti jadi sepasang"* → cetak `kafe_modern` clean + 2-Pass Paired prop `kursi_kafe`/`meja_kafe` `1:1` `#FFFFFF` dari BG tersebut.
  5. `pos_ronda`: *"tidak usah diperbanyak"* → hentikan penambahan `pos_ronda`.
- **Terobosan Anti-Bayangan Tegas Jendela (`test_deshadow_ab.py`, 29 Des 2026):**
  - *Mode A (Generate baru, `+0s`):* hapus seluruh kata pemicu arah cahaya (`sunlight/golden/midday/clear blue sky/morning/afternoon`), ganti dengan `uniform flat overcast ambient lighting, diffused wrap-around illumination...` (warna hangat natural tetap terjaga). Default di `sample_v4_mass.py --lighting flat`.
  - *Mode B (`i2i` De-Shadow Relight `wf02`, `~19s` normal / `~40s` pano):* menyelamatkan gambar jadi (termasuk hasil Nano Banana) agar **100% pixel-identical** tapi seluruh sinar diagonal & kotak cahaya jendela hilang bersih (`p90-p10` turun `-22%` s/d `-26%`).
- **Keep-alive run panjang:** saat `bgbank_v2` menjalankan batch >18 menit detached, Colab sempat mem-prune sesi setelah Wave 2 (`48/108` aman di Supabase berkat auto-upload per wave!). Jadi selalu jalankan ping ringan periodik atau pecah per 2 wave.
- **Feedback verbatim user pada `v4_mass` + `v4_soft_w345` (29 Des 2026, total `287` aset):**
  1. `prop_paired` (`5 rejected`, `2 approved`): *"terlalu tinggi view nya"* (3×), *"terlalu tampak atas sepertinya, dan space untuk duduk karakter sempit, usahakan kursi tanpa pinggiran atau kursi yang agak lebar sehingga muat digunakan"*, *"kaki meja anomali"* → **JANGAN tulis `top tilt / 10-12 degree`** di FLUX.2 klein! Tulis *LOW STRAIGHT-ON EYE-LEVEL camera directly in front* + kursi *WIDE ARMLESS (NO armrests)* + *FOUR simple straight legs*.
  2. `kantor` clean (`--lighting flat`): **`4/5` approved (`0 rejected`!)** — arah yang sudah tepat.
  3. `kafe_modern`: *"kalau sudah bolong sampingnya , lebih baik tidak ada pintu"* → dinding tertutup rapi + jendela saja (tanpa pintu ekstra di sebelah bukaan samping).
  4. `taman_warga` (`3 rejected`): *"terlihat seperti pagar dan tempat kosong saja"* → wajib taman hijau rindang berlapis (rumput, bunga, pohon rindang, lampu taman, jalan setapak), tanpa tembok/pagar memblokir belakang.
  5. `halaman_belakang`: *"tidak punya jendela begitu, ini seperti teras malahan"* → dinding bata/semen belakang polos tanpa jendela rumah.
  6. `kamar` (`2 rejected`): *"pintu terhalang, ranjang aneh"*, *"anomali atasnya"* → pastikan jarak jauh & bersih antara ranjang (kiri/kanan) dan pintu (sisi berlawanan), tanpa objek/lemari menutup pintu.
  7. `koridor_kos` (`3 rejected` pada v4): *"seperti bukan koridor, malah seperti baru masuk ke dalam"* → jangan pakai anchor `TERAS_DEPAN_RUMAH` untuk koridor (sementara kurangi porsi sampai anchor/prompt benar-benar cocok).

## 10. Batch 30 Des 2026 (`v5_flat_20261230_010102` + `v4_more_20261230`, 104 aset)

- Eksekusi persis playbook v4: sesi baru `bgbank_v2` T4 High-RAM (tidak ada
  sesi lama), `setup_flux_v2.py` detached beres 84s, `sample_v5.py` 56/56
  (±26 menit) lalu `sample_v4_mass.py` wave 1–2 seed-baru 3100000 48/48
  (±18 menit). Pantau log via `colab download`, ping kernel tiap ~10 menit
  dengan client `colab exec` yang dibatasi timeout agar tidak menggantung.
  Sesi sengaja **dibiarkan hidup** sesuai instruksi user; keeper lama TIDAK
  dipakai (setup legacy-nya konflik dengan pipeline v2).
- QC visual agent atas 104 thumbnail: **96 lolos draft, 8 ke `ragu`** —
  1 teras tampak ruang kosong interior, 1 perumahan dua pintu, 3
  `koridor_kos` v4 (tetap lemah: hanya 1/4 terbaca selasar; jangan ulangi
  anchor TERAS untuk koridor), 1 `halaman_belakang` berpintu samping, 1
  `warung` di balik pagar panjang, 1 prop kursi tamu bersandaran tangan
  (klausa armless belum 100% dipatuhi model).
- Prop paired v5 eye-level: **5/6 lolos** — feedback v4 "terlalu tinggi
  view-nya" teratasi. Metrik luminance 104 thumbnail: rentang 127–240,
  nol flag crushed/blown.
- Total Supabase sesudah QC: draft 379, ragu 16, approved 32, rejected 20.

## 11. Batch round-2 30 Des 2026 (`v5_flat_20261230_034106` + `v4_more2_20261230`, 104 aset)

- Resep sama persis dengan §10, seed baru (v5 seed-base 1250000; v4_more2
  wave 1–2 seed-base 4200000). Sesi `bgbank_v2` yang dibiarkan hidup dari
  batch sebelumnya sudah di-prune Colab — dibuat sesi T4-HM baru dengan
  nama sama, setup ulang 84s, batch jalan 56/56 + 48/48, sesi kembali
  dibiarkan hidup di akhir.
- QC visual 104 thumbnail: **92 draft lolos, 12 ke `ragu`** (v5: 3, v4: 9).
  Metrik luminance 121–240, nol flag.
- **Pola gagal persisten antar-seed (perbaiki spec prompt-nya di round
  berikutnya, jangan harap seed menolong):**
  - `koridor_kos` v4 ber-anchor TERAS: 3/4 gagal lagi (hanya #39 selasar
    3-pintu yang lolos, dua round berturut-turut).
  - Spec warung kopi kampung (v5 w4) & warung v4 sore: pagar panjang
    menutupi stall — 2 gambar/round ke ragu.
  - Spec `halaman_belakang` kedua (v5 w4): selalu muncul pintu samping.
  - Prop kursi tamu kantor_04: selalu bersandaran tangan (klausa armless
    kalah oleh bentuk kursi tamu klasik).
  - Spec teras v4 w1_008: selalu menjadi ruang kosong interior.
  - Kejadian acak per-seed: dua pintu (ruang tamu, perumahan, kamar),
    warung diagonal curam.
- Total Supabase sesudah QC: draft 471, ragu 28, approved 32, rejected 20.
  Saran round-3: patch kelima spec di atas atau potong kategorinya,
  baru generate massal lagi.

## 12. Batch round-3 30 Des 2026 (`v5_flat_20261230_044451` + `v4_more3_20261230`, 104 aset) + patch dari komentar user terbaru

- Komentar user baru atas round-2 (30 Des): kamar *"hal aneh di paling
  kiri itu apa?"* (fragmen lemari terpotong di tepi frame), koridor *"kos
  aneh, terlalu rapat"* (koridor datar 3 pintu yang sempat lolos QC),
  teras ×2 *"sekitarnya sempit tertutup pagar, harusnya ada rumah lain
  atau vegetasi alami"* (+1 reject diam teras carport-kosong), ruko
  *"semuanya terlihat tertutup, harusnya berisi seperti toko pada
  umumnya, mungkin bisa tentukan mau toko apa"*, +2 reject diam ruang
  tamu. Semuanya sudah di-patch ke spec **sebelum** v4_more3 jalan.
- **Patch yang terbukti berhasil di round-3:**
  - Koridor: view menyusuri selasar (deretan pintu satu titik hilang)
    → **4/4 lolos** (sebelumnya 1/4 dua round).
  - Ruko v4: toko terbuka berisi spesifik (kelontong / warung makan /
    pakaian / aksesoris HP) → **4/4 lolos**.
  - Warung: frontal terbuka tanpa penghalang → 4/4 v4 + 2/2 v5 lolos
    (sebelumnya pagar 2/round).
  - Halaman belakang spec-2: dinding polos utuh tanpa pintu → lolos.
  - Prop kursi tamu: bench-seat armless lebar → lolos (sebelumnya
    selalu bersandaran tangan).
  - Kamar: lemari wajib utuh di dalam frame → fragmen tepi hilang.
  - Teras spec-8: interior kosong → eksterior dengan atap & langit.
- **Kegagalan baru round-3 (6 ragu dari 104; 98 draft lolos — terbaik):**
  - Framing teras yang dilebarkan (atap tetangga + vegetasi) memicu
    **multi-pintu di 4/12 teras v4** (#1/#8/#9/#11). Round-4: pertahankan
    surroundings terbuka tapi tegaskan SATU rumah subjek di tengah,
    rumah tetangga hanya atap kecil terpotong di tepi jauh.
  - Kamar spec meja (#47) tetap dua pintu 3 round berturut-turut —
    ganti/persempit spec itu.
  - Ruko v5 wave-4 masih shutter tertutup (spec lama, sudah dipatch di
    file untuk round-4) → langsung `ragu` sesuai komentar user.
- Eksekusi: sesi `bgbank_v2` round-2 masih hidup (server ComfyUI utuh,
  tanpa setup ulang), v5 seed 2200000 56/56, v4_more3 wave1-2 seed
  5300000 48/48, sesi dibiarkan hidup lagi di akhir.
- Total Supabase sesudah QC: draft 561, ragu 34, approved 32, rejected 28.

## 13. Pano-drama (96) + prop harian (100) 30 Des 2026

- **Pano-drama** (`pano_drama_20261230_101427`, driver baru
  `sample_pano_drama.py`, 96 strip memanjang 2.5:1 bangunan drama):
  QC visual agent **92 draft, 4 ragu** — #3 gang jeruman perspektif
  menyusuri lorong (vertikal), #54 sungai kota & #59 taman berundak
  vista simetris ke titik lenyap, #80 lahan kosong pasar didominasi
  dinding kosong. Sisanya strip samping horizontal yang utuh.
- **Feedback user terbaru atas round-3 (WAJIB untuk batch normal
  berikutnya, belum dipatch):** koridor perspektif-menyusuri-lorong
  DITOLAK (*"jangan buat vertikal begini, harus horizontal"*) → koridor
  kembali frontal horizontal dengan deretan pintu berjarak lega
  (bukan rapat, bukan menyusuri lorong). Kamar: *"pintu anomali, jika
  menunjukkan pintu maka tidak boleh ada yang menghalangi, lebih
  baik tanpa pintu"* → spec kamar berikutnya: daun pintu utuh jelas
  tanpa halangan apa pun, atau kamar tanpa daun pintu terlihat.
- **Prop harian** (`props_daily_20261230_122935`, driver baru
  `sample_props_daily.py`, kategori `prop_harian`): 100 prop harian
  mengikuti katalog `/PROPS` TSB_SEQUENCER (KB_05 + UniversalPropFormula:
  anti-over-prop aksi on-screen, kelas harian, alas rata satu baseline,
  tas satu jinjingan atas tengah, ransel 3/4 panel punggung, kursi
  armless, meja kaki lurus). **Instruksi user eksplisit: TANPA
  penghilangan background dulu — fokus generate putih saja** (helper
  cutout di driver dormant; bug read-only `np.asarray` sempat tertangkap
  tes sebelum akhirnya fitur dibatalkan). QC agent: **94 lolos, 6 ragu**
  (#8 congklak & #24 mie goreng jadi poster tegak, #26 sate jadi sofa,
  #70 penggaris mungil tak terbaca, #74 sofa 1-seat armless gagal jadi
  bersandaran tangan 2-seater, #89 helm tembus pandang). 3 dari 94
  sudah dikurasi user langsung (1 approved, 2 rejected) → draft batch
  tersisa 91.
- **Operasional:** exec `colab exec` ke sesi berumur intermiten timeout
  (ping kadang pulih setelah retry). Pola aman: wrapped-exec dengan
  timeout+kill untuk launch/zip/test, verifikasi launch lewat log HTTP
  `colab download` (jangan dobel-launch), satu shell QC zip yang
  menggantung diganti wrapped-exec baru (berhasil). Sesi `bgbank_v2`
  tetap dibiarkan hidup.
- Total Supabase sesudah QC: draft 734, ragu 44, approved 40, rejected 33.

## 14. Batch prop daily-2 (30) 31 Des 2026 (`props_daily2_20261231`)

- Feedback user atas `props_daily` pertama yang sudah diakomodasi:
  prop sebaiknya punya **view samping dan belakang** agar cocok
  dipegang karakter 2D dari samping; **combo dua benda harus dipisah**
  (wajan+sutil, talenan+pisau); mangkok soto/bakso masih terlalu
  tinggi view-nya; es kelapa & dispenser & "hp jadul" (salah bentuk)
  ditolak/dikomentari jelek. Set baru `SPECS2` di `sample_props_daily.py`
  (`--set daily2`) memakai template kamera per-deskripsi (front /
  profil samping / belakang / 3-4) dan satu objek per file.
- Sesi sebelumnya sudah tidak aktif (perintah stop dijalankan, tidak
  ada sesi); sesi baru T4 reguler (T4-HM 503 sekali ini), setup ulang,
  generate 30/30 ±15 menit, sesi dibiarkan hidup lagi di akhir.
- QC visual agent: **24 lolos, 6 ragu**. Sukses view baru: ransel
  dewasa tampak BELAKANG (panel punggung + strap) ✓, troli pasar
  profil samping opsi tarik ✓, kendi & lampu teplok & palu profil
  samping ✓. Gagal: rak piring (piring putih hanya rangka tak
  terbaca), centong & sikat gigi (tipis nyaris tak terlihat di putih),
  parutan kelapa (tampak atas mungil), jam dinding (jadi jam saku),
  sofa bench armless (gagal lagi jadi sofa bersandaran tangan —
  kata "sofa" mengalahkan klausa armless; round berikutnya pakai
  objek "waiting bench" tanpa kata sofa, atau terima rate gagalnya).
  Pelajaran: benda tipis/putih kecil di latar putih hilang — beri
  warna kontras atau hindari spec seperti itu.
- Total Supabase sesudah QC: draft 758, ragu 50, approved 40, rejected 33.

## 15. Riset REAL-WORLD → BG: formula v6 subject-first (31 Des 2026)

- **Riset foto asli:** pool 50+ kandidat Wikimedia Commons + Openverse
  (script `scripts/fetch_real_refs.py`, `scripts/fetch_bengkel_ref.py`).
  Query Indonesia mentah hampir selalu nihil/429; yang berhasil:
  kategori Commons (`cat_houses`, `cat_streetfood`, `cat_markets`) +
  query Inggris + Openverse. **WAJIB zoom-cek tiap kandidat** — 3
  lolos saring ternyata bukan Indonesia (trailer makanan Meksiko,
  pasar Afrika x2) dan dibuang. Foto bengkel baru dapat di retry
  Openverse terpisah (`bengkel_motor_1.jpg`, Bekasi).
- **Formula gerobak PROPS (dari 3 file di `TSB_SEQUENCER/PROPS`):**
  badan kotak kayu/aluminium + etalase kaca depan + kanopi datar/piramida
  di 4 tiang + 2 roda jari-jari besar + gagang dorong samping + panel
  nama besar di depan (di BGbank dibuat **blank polos**). Varian
  `GEROBAK AYAM GEPREK` paling kaya (3/4, wajan, etalase ayam, cabai
  gantung) tapi versi BG-nya (#32) jatuh jadi kereta sirkus — detail
  PROPS terlalu padat untuk Klein 4B, versi kotak sederhana (#30 tahu
  krispi) justru **eksak mirip**. Pelajaran: tiru struktur PROPS yang
  sederhana, bukan yang paling detail.
- **FORMULA PROMPT v6 (dari BFL FLUX.2 guide + deAPI Klein guide):**
  (1) kalimat SUBJEK-material PALING DEPAN (bukan prefix gaya) —
  Klein/Qwen3 paling memperhatikan kata awal; label gaya 2D ditaruh
  sesudah subjek. (2) Prosa natural berlapis foreground/midground/
  background, bukan tag-list. (3) Material bernama spesifik + hex
  terikat objek (`walls #EDE6D6`, `roof panels #5E93B8`). (4) Kamera
  ala fotografer: "straight-on front elevation at eye level, slight
  15-degree side angle, 35mm lens, deep focus". (5) Frasa positif:
  "completely empty and unoccupied", "blank solid-color signboard,
  clean and unlettered". (6) Istilah asli (gerobak bakso, warung,
  angkringan) — encoder multibahasa memahaminya. Tetap: FLAT_TIMES
  overcast, ground strip bawah ~25%, 1 pintu single-panel utuh.
  Driver: `colab_worker/sample_realworld.py`, batch
  `realworld_20261231` (32 percobaan, sesi lama dipakai ulang tanpa
  setup ulang, 32/32 ±14 menit).
- **Hasil QC seleksi 20 terbaik (draft) vs 12 ragu:** JUARA mirip:
  #16 bakso motor (struktur = foto Sanur persis, papan nama diblank),
  #4 rumah bata belum diplester (≈ foto konstruksi asli), #30 gerobak
  tahu krispi PROPS (eksak), #7 limasan putih-hijau, #17 batagor,
  #9 panggung betang, #10 jerami bambu, #28 pasar payung warna.
  Gagal khas v6 yang harus diingat: **tembok pagar penuh** tetap
  muncul di #2/#8/#14 walau prompt tak menyebut pagar (kata "house +
  front terrace" memicu pagar tetangga) → filter QC yang menangkap,
  bukan prompt; **jendela persegi kosong** #1/#11 (tulis "dark glass
  windows" eksplisit, jangan andalkan "lattice"); **gerobak jadi
  profil samping 90°** #15/#22/#31 (frasa "seen straight-on from the
  front" di kalimat pertama subjek — yang menyelamatkan #16 — wajib
  untuk gerobak); **lampu angkringan menyala siang** #19 (kata
  "hanging bulbs" = menyala; hindari di scene siang); **kartun
  sirkus** #32 (kanopi piramida garis merah-kuning terlalu ramai).
  Zoom individual WAJIB untuk kandidat borderline — sheet kecil
  menipu (#11/#27 terlihat lolos di sheet, gagal saat dizoom).
- **Lembar banding REAL vs AI** (20 terbaik, kiri foto asli/PROPS,
  kanan AI): `colab_worker/output/report_realworld/pairs_sheet1_top10.jpg`
  + `pairs_sheet2_top10.jpg` (script `scripts/make_realworld_pairs.py`).
  Pasangan adaptasi tipologi (bukan subjek identik) ditandai apa
  adanya di laporan: sate/kopi/es-kelapa/kelontong/ruko/bengkel-kecil
  adalah transfer struktur gerobak/warung, sesuai permintaan user
  ("cek gerobak real + PROPS, buatkan versi usaha lainnya").
- Total Supabase sesudah QC: draft 778, ragu 62, approved 40, rejected 33.

## 16. Koreksi batch real-world (feedback user keras, 31 Des 2026)

- **Batch v6 (`realworld_20261231`) DITOLAK user & dipindah SEMUA ke
  `ragu`** (32 aset): (1) style terlalu realistis — penyebab terbukti:
  bahasa kamera foto ("shot on 35mm lens", "f/8", "deep focus") menarik
  Klein ke fotorealisme dan klausul gaya digeser ke belakang;
  (2) gerobak dibuat sebagai BG scene berbayar background, padahal
  gerobak adalah **prop** yang harus putih bersih ala PROPS;
  (3) rumah panggung/tradisional (betang, jerami, balai, joglo,
  limasan, gadang) **bukan rumah warga biasa Indonesia** — yang umum
  adalah rumah tembok/bata plester sederhana kampung & kota kecil.
- **KAIDAH BARU (mengikat semua batch berikutnya):**
  (a) STYLE LOCK selalu kalimat pertama persis pola terbukti
  (`STYLE_FOLLOW`/`STYLE_PAIR_PROP`) dan **DILARANG kata kamera foto/
  lensa/f-stop** di prompt BG/prop (formula v6 §15 poin kamera
  DICABUT — subjek-material-hex tetap boleh, bahasa fotografer tidak);
  (b) gerobak = prop putih `#FFFFFF` (kind `prop`, 2048²), BUKAN BG
  scene jalanan; (c) rumah hanya tembok/bata warga biasa (termasuk
  varian sangat umum: setengah diplester, bata ekspos, sedang
  dibangun) — tanpa pagar depan `(no front fence or gate)`, jendela
  "dark glass" eksplisit, 1 pintu utuh tak terhalangi.
- **Batch koreksi `realworld2_20261231`** (driver
  `colab_worker/sample_realworld2.py`, 28 percobaan: 14 rumah warga +
  14 gerobak prop putih; template rumah/prop meniru persis
  `sample_v4_mass`/`sample_props_daily`): QC seleksi **20 terbaik
  draft (9 rumah + 11 prop), 8 ragu**. Style kembali standar 2D
  (terverifikasi visual semua sheet). Juara prop: bakso dorong
  (#15, etalase 4 tray + panci sup), bakso motor (#16), tahu krispi
  & molenmini PROPS (#24/#25 eksak bentuk kotak PROPS), ayam geprek
  3/4 kanopi piramida polos (#26). Juara rumah: bata sedang dibangun
  (#7 ≈ foto asli), seng biru teras (#2), setengah diplester (#6).
- **Pola gagal baru rw2 yang harus diingat:** model sering membuat
  **DUA rumah** padahal prompt "one house" (#1/#3/#14) — kalimat
  "one modest house" + "set comfortably back" wajib dipertahankan,
  tetap QC zoom yang menangkap; tembok depan masih muncul sesekali
  (#5/#9) walau ada "(no front fence or gate)"; prop martabak panel
  nama raksasa mengalahkan griddle (#22); angkringan terlalu gelap
  (#19). Zoom individual kandidat borderline tetap wajib (sheet
  menyesatkan dua arah: #15 bakso terlihat kecil di sheet, ternyata
  sangat bagus saat dizoom).
- Lembar banding koreksi: `colab_worker/output/report_realworld2/pairs2_sheet1_rumah9.jpg`
  + `pairs2_sheet2_prop11.jpg` (script
  `scripts/make_realworld2_pairs.py`; rumah = pasangan tipologi dari
  pool foto yang sama, prop = foto/PROPS asli vs putih bersih).
- Total Supabase sesudah QC: draft 778, ragu 90, approved 40, rejected 33.

## 17. Batch BG-300 cara lama — Chunk 1 (96): patch koridor/kamar BERHASIL, ledakan pintu ganda di teras (31 Des 2026)

- **Riset TSB diterapkan** (`tools/ns_mcp/docs/KB_BG_STYLE.md` sequencer,
  dibaca sebelum batch): BG wajib ramah bonerig — eye-level frontal,
  horizon 45–58%, `v_back` 75–81% (plafon ≤15%, lantai bawah 20–23%),
  daun pintu utuh 44–65% tinggi frame tak terhalangi, lantai tengah
  lapang untuk karakter, 1 anchor sekelas ekonomi tokoh (jangan
  upgrade kontrakan jadi cluster), pano walk-and-talk harus aman
  mirror-tile (tanpa objek ikonik tunggal simetris). Semua sudah
  sejalan dengan kaidah prompt lama; KB menguatkan khususnya:
  koridor kos = deretan pintu frontal di dinding belakang, kamar =
  ranjang horizontal + tanpa jendela luar terang di samping pintu.
- **Patch sebelum C1:** koridor_kos v4 ditulis ulang frontal horizontal
  (4 pintu berjarak lega dalam satu baris sejajar dinding, keset,
  lantai datar — bukan menyusuri lorong) + kamar: lemari dihapus dari
  prompt, dinding di samping pintu wajib kosong agar daun pintu utuh
  tak terhalangi (feedback *"letak pintu anomali"*). **Hasil QC: koridor
  4/4 lolos, kamar 6/6 lolos** — patch terbukti. `sample_v5` diberi
  flag `--no-props` untuk melewati paired props di wave 4 (batch ini
  BG-only). `bg_taxonomy.py` (diimpor `worker_generate`) sempat belum
  ter-upload ke VM → 48 pano pertama taksonominya null; modul sudah
  di-upload, sisanya terisi otomatis, pano pertama diisi backfill final.
- **Komposisi C1 (96):** pano_drama waves 1–4 (48) + v4 waves 1–2 (48:
  teras 12, ruang_tamu 12, perumahan 6, ruko 4, warung 4, koridor 4,
  kamar 6). **QC: 75 draft, 21 ragu.**
  - Pano 40 lolos / 8 ragu — gagal khas lama: vista menyusuri jalan/
    kanal ke titik tengah (#3/#5/#9/#33/#38/#41), tembok putih panjang
    (#27), sawah kosong mendominasi (#48).
  - Normal 35 lolos / 13 ragu — **ledakan pintu ganda di teras (7/12
    gagal: 2–3 daun pintu sefasad)** dan ruang tamu 4/12 (pintu kedua
    di tepi frame / sepasang daun terbuka), perumahan 2/6 (model
    membuat dua rumah + tembok penghubung). Rumus lama "one single
    door" ternyata tidak cukup untuk fasad simetris teras — chunk
    berikutnya **menghindari pengulangan spec teras/rt v4 wave 1**
    dan memakai varian v5 (flat) yang terbukti lebih aman; kegagalan
    pintu ganda tetap disaring QC zoom, bukan diasumsikan bersih.
    Ruko/warung/koridor/kamar C1 bersih semua.
- Total Supabase sesudah QC C1: draft 853, ragu 111, approved 40, rejected 33.

## 18. BG-300 Chunk 2 (100): taman v4 semua berpagar, kantor/kafe v4 pintu tepi ganda; spec flat v5 jauh lebih bersih (31 Des 2026)

- **Komposisi C2 (100):** pano_drama waves 5–8 (48) + v4 wave 3 (24:
  dapur 6, halaman 4, taman 4, kantor 5, kafe 5) + v5 wave 3 (16:
  kantor/rt/teras/kafe/dapur flat) + v5 wave 1 pano wf01 (12).
  **QC: 84 draft, 16 ragu** (pano 43/5, v4w3 16/8, v5w3 15/1,
  v5pano 10/2).
- **Pelajaran antar-driver (penting untuk C3):**
  (a) **Taman v4 gagal total 4/4** — semuanya pagar tembok hijau +
  gerbang menutup depan (model membaca "taman_warga" sebagai taman
  berpagar). Spec taman di v5 wave 4 adalah versi yang sudah
  diperbaiki user (rumput/bunga/pohon/lampu, TANPA tembok) → dipakai
  di C3 sebagai pembanding langsung.
  (b) **Kantor/kafe v4 (TIMES) sering pintu kedua di tepi frame**
  (4 gagal), sedangkan **kantor/kafe/ruang-tamu/teras v5 flat
  nyaris bersih** (15/16, satu-satunya gagal sepasang daun pintu
  ruang tamu). Kesimpulan: spec interior flat-overcast v5 lebih
  aman daripada v4 untuk ruangan — C3 mengulang v5, bukan v4 w1.
  (c) Vista pano tersisa hanya pada spec yang deskripsinya memang
  berpusat pada kanal/jalur tengah (sungai kota, taman jogging,
  jalan tanah) — wording kanal/jalur-tengah mengundang vista
  simetris; spec strip bangunan permukiman selalu lolos.
- **Operasional:** sesi Colab mati di tengah pemantauan C2-pano,
  tetapi VM sempat menyelesaikan upload 48/48 sebelum mati —
  verifikasi hitungan per `batch_name` di Supabase yang menyelamatkan
  (jangan dobel-launch). Thumbnail QC yang hilang bersama VM dapat
  diambil dari bucket Supabase `thumbnails` (kunci = `thumb_path`):
  script `scripts/fetch_thumbs_bucket.py` sekarang disimpan di repo
  dan dipakai untuk semua QC chunk berikutnya.
- Total Supabase sesudah QC C2: draft 937, ragu 127, approved 40, rejected 33.

## 19. BG-300/400 selesai: 396 percobaan, 330 draft baru, 66 ragu; sesi Colab mati 5× (semua ter-resume tanpa kehilangan baris) (31 Des 2026)

- **Komposisi total (semua BG, tanpa prop):** C1 96 (pano_drama w1–4 +
  v4 w1–2) → 75 draft/21 ragu. C2 100 (pano_drama w5–8 + v4 w3 +
  v5 w3 + v5 w1) → 84/16. C3 102 ter-insert (v4 pano w5 24 + v5 pano
  w2 12 + v5 w4 parsial 6 + v4 w2 24 + pano_drama w1–2 ulang 24 +
  v5 w1 ulang 12) → 90/12. C4 98 (pano_drama w3–6 ulang 48 + v5 w3
  ulang 16 + v5 w4 10 + v4 w2 ulang 24) → 81/17. **Grand total
  396 percobaan ter-upload, 330 draft baru, 66 ke `ragu`.**
- **Spec yang gagal di SEMUA seed (perbaiki wording spec, bukan seed):**
  (a) pano halte — panel shelter abu kosong selalu mendominasi tengah
  (gagal 3× berturut); (b) halaman belakang v5 wave 4 — sudut tembok
  kosong tanpa pintu/tanaman (gagal 4×; halaman v4 yang ada pintu +
  jemuran justru lolos); (c) pano gang/kanal/sungai/jalan-tanah/bambu
  — vista ke titik tengah adalah sifat deskripsinya, buang dari
  daftar pano berikutnya atau tulis ulang sebagai strip permukiman
  menyamping; (d) perumahan spec tertentu (v4 #1/#2, v5w4 #1) selalu
  jadi dua rumah + tembok — fasad simetris "two windows + door"
  memicu rumah kembar.
- **Yang terbukti paling aman (pertahankan):** interior flat v5
  (kantor/ruang-tamu/teras/kafe/dapur) lolos ~94% di dua run;
  koridor frontal patched 12/12; kamar patched (tanpa lemari) 18/18;
  pano strip permukiman/kios/ruko ~85–90%. Pintu ganda tetap pola
  gagal #1 di fasad simetris (teras v4) — disaring QC, bukan prompt.
- **Operasional (pelajaran keras):** sesi Colab T4 mati sendiri
  5× selama run ini (±35–70 menit per sesi). Tidak ada satu pun
  baris hilang: upload per-wave + verifikasi `count by batch_name`
  + resume wave yang belum masuk + thumbnail QC dari bucket
  Supabase (`scripts/fetch_thumbs_bucket.py`) menutup semua celah.
  Sesi yang mati setelah generate selesai tidak masalah — yang
  penting cek hitungan DB sebelum menyimpulkan apa pun.
- **Taksonomi:** `backfill_taxonomy.py --apply` dijalankan di akhir:
  48 baris terisi (tepat pano C1 yang insert-nya sebelum
  `bg_taxonomy` ter-upload), 1289 sudah terisi otomatis oleh
  `enrich_row` di uploader. Coverage akhir: kind/theme 1337/1337,
  subtag 1305, time_of_day 1207, dimensi 1309.
- **Total Supabase akhir: draft 1108, ragu 156, approved 40,
  rejected 33, promoted 0 (1337 baris).** User tinggal kurasi di web
  (filter kind/theme/subtag sekarang terisi); yang di Meragukan
  adalah 66 kegagalan QC batch ini + 90 lama.

## 20. Run 300 kedua (A+B ter-generate 194): permukaan pano cocok-adegan TERBUKTI, kontrakan-depan ternyata belum pernah ada, vista adalah masalah wording (1 Jan 2027)

- **Instruksi user baru:** strip bawah pano harus cocok dengan suasana —
  sawah/kebun/desa = jalan tanah/padang perkebunan, kota = aspal,
  gang/kampung = paving/cor, pantai = pasir. Diimplementasikan sebagai
  `pano_surface()` (pano_drama) + `pano_surface_v4()` (v4/v5) yang memilih
  permukaan per tag, plus spec `kebun_karet_desa` diganti jadi
  `kebun_sawit_desa`. **Hasil QC membuktikan:** sawit (#42 B-pano, tanah
  padat di bawah barisan palem) lolos, warung_desa jalan tanah lolos,
  sungai_kota hasil patch elevasi-samping lolos horizontal. Permukaan
  yang salah-tidak-lagi-aspal-semua.
- **Kontrakan dari depan TIDAK PERNAH ADA (0 baris kategori kontrakan):**
  TERAS_DEPAN_RUMAH_KONTRAKAN hanya nama file anchor; hasil pakainya
  cuma 2 gambar sample 28 Des (malam; satu rumah tunggal, satu kontrakan
  3 pintu). Kontrakan hanya muncul sebagai anchor teras, koridor kos,
  dan 2 spec pano yang terbaca seperti rumah biasa. **Fix:** v4 WAVE 6
  baru — 12 spec kontrakan_depan 16:9 (3–4 petak dari depan, tiap unit
  pintu 1-daun tak terhalangi + jendela + teras kecil, anchor kontrakan
  asli), kategori baru `kontrakan` (tema Perumahan & Teras di
  `bg_taxonomy` + backfill). Spec pano petak diperjelas sama. Batch 100
  berikutnya didahulukan wave ini (24 percobaan).
- **Komentar terbaru user yang dipatch sebelum generate lanjutan:**
  (a) koridor kos approve *"lebih luas lagi, agar dapat 3–4 pintu"* —
  patch 3 pintu renggang dengan panel lebar sudah jalan (B-koridor
  4/4 lolos, 1 di-approve user); (b) teras *"atap maju di tengah tapi
  pintu di samping = aneh"* → kalimat eksplisit pintu berdiri TEPAT DI
  BAWAH atap teras yang maju; (c) ruang tamu *"ada yang menghalangi
  tempat duduk"* → kursi wajib bersih total dari meja/penghalang
  (1 gagal tertangkap QC: v5 A #8, meja kecil depan sofa); (d) perumahan
  approve *"samping rumah selalu tembok tanpa vegetasi kecil"* → wajib
  semak/rumput/pot di kedua sisi fasad.
- **QC A+B (194 percobaan ter-generate): pano A 41/7, v4pano A 17/7,
  v5 A 15/1, v5pano A 9/3, pano B 39/9, v5pano2 B 12/0, v4w2 B 21/3
  (2 sudah di-approve user), v5w4 B 6/4 → 158 draft baru, 36 ragu.**
  Pola gagal dominan tetap **vista wording**: spec berisi kata
  road/lane/path/plaza sebagai subjek ("village road", "garden park:
  walkway", "plaza leading...") selalu jadi jalur menyusut ke tengah —
  termasuk pano_desa_* versi v4/v5 (10 dari 12 gagal vista!). Semua
  spec itu **ditulis ulang** sebagai SIDE ELEVATION "dilihat dari
  seberang jalan, deretan bangunan mengisi lebar, jalan hanya strip
  tipis di bawah" (18 spec pano_drama + 4 v4 + 4 v5 + 3 taman v5w4)
  sebelum Chunk C dan batch 100 jalan. Spec perumahan #1–#3 v4 tetap
  selalu jadi dua rumah (gagal 3/3 lagi di B) — dipertahankan hanya
  sebagai bahan QC, jangan diandalkan.
- **Operasional:** sesi T4 mati 5× lagi selama run ini (bahkan ±20
  menit); setup ulang ±5 menit tiap sesi. Generate sendiri 17–25
  dtk/gambar dan stabil sampai sesi mati tanpa error (bukan OOM/RAM —
  mati dari sisi server Google). Strategi upload-per-wave +
  count-by-batch + resume tetap 100% aman, nol baris hilang
  (total DB: draft 1263, ragu 190, approved 42, rejected 36).
- **Sisa antrean saat catatan ini ditulis:** Chunk B v5-repeat (16) +
  Chunk C (94) dari run 300 kedua, lalu batch 100 baru berisi
  kontrakan wave-6 ×2 (24) + v4 w1 (24) + v4 w2 (24) + v5 w3 (16) +
  pano w1 (12). Semua memakai spec yang sudah dipatch di atas.

## 21. Run kedua SELESAI + batch 100 + cont-1: kontrakan-depan 36/36, pano hasil patch nyaris bersih; sesi T4 satu ini hidup 3 jam (1 Jan 2027)

- **Run 300 kedua tuntas:** A 100 (41+17+15+9 draft, sisanya ragu
  termasuk pano 41/7) + B 110 (pano 39/9, v5pano2 12/0, v4w2 21/3
  termasuk 2 approve user, v5w4 6/4, v5r 15/1) + C 94 (pano 22/2,
  v4pano 19/5, v4w2 20/4, v5pano 10/2, v5w4 9/1). Total run2:
  **304 percobaan → 247 draft baru.**
- **Batch 100 (`bg100r3_*`): 99 draft / 1 ragu.** Kontrakan wave-6
  **24/24 lolos** — kategori `kontrakan` yang sebelumnya 0 baris
  sekarang terisi dan terbaca jelas petak dari depan. Pano w1 hasil
  patch **12/12 lolos** (termasuk kampung kayu + bambu yang sebelumnya
  selalu vista).
- **Cont-1 (106, seed baru, sesi yang sama): kontrakan 12/12,
  pano34 22/2, v4w1 22/2, v5w4 8/2, v5pano 10/2, pano56 24/0.**
  Bukti patch elevasi-samping bekerja menyeluruh: gang sempit, tepi
  kali, lapangan, alun-alun, jembatan kali, sawah muda, taman
  berundak, hutan jati, sawah menguning, masjid tepi sawah, kebun
  kopi, tambak, taman v5w4 (0/3 vista → 3/3 lolos) — semuanya lolos
  di run ini. Sisa gagal dominan: (a) `pano_desa_asri` v4/v5 tetap
  vista di 3 run berturut meski sudah elevasi — kata "lane" di
  deskripsi mengalahkan patch; kandidat buang dari rotasi; (b)
  spec perumahan #1/#2 selalu dua rumah (gagal di semua run);
  (c) teras v4 spec #8/#12 selalu pintu ganda; (d) sofa rotan +
  kabinet sudah dihapus dari prompt (hasil: meja penghalang hilang
  di v4w1, masih muncul samar di v5 satu kali).
- **Permukaan pano cocok-adegan konsisten:** sawah/kebun/sawit/desa
  selalu tanah padat, gang paving, kota aspal — tidak ada lagi
  keluhan permukaan salah tema dari QC visual.
- **Operasional:** satu sesi T4 kali ini hidup >3 jam dan
  menyelesaikan 210 + 106 gambar tanpa mati — umur sesi memang
  acak (kadang 20 menit, kadang 3 jam). Total DB sesudah cont-1:
  draft 1529+, ragu 216, approved 42. User minta generate terus
  jalan (CU banyak) → rantai kontinyu diluncurkan per sesi:
  `bgcont_*` lalu `bgcont2_*`, pola: kontrakan + rotasi wave
  terbaik dengan seed baru, QC + verdict per batch yang mendarat,
  spec vista baru dipatch segera sebelum batch berikutnya jalan.
