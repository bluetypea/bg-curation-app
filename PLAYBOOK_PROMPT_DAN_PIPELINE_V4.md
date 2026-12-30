# Playbook Prompt & Pipeline `BGbank` v4 (Handoff untuk Semua Agent)

> **Terakhir diverifikasi:** 29 Desember 2026 di Google Colab **Tesla T4 High-RAM** (`14.6 GB VRAM`, `2.17 CU/hr`, sesi `bgbank_v2`).
> **Hasil uji empiris:** `16/22` `v3_preview` langsung **`approved` (`0 rejected`)** pada review pertama user — `teras_depan` `4/4`, panorama `wf01` `5/5`, `ruang_tamu` `3/4`, `perumahan`, `warung`, `koridor_kos`, dan `dapur`.

Dokumen ini menjadi **panduan tunggal** agar agent mana pun yang menggantikan pengerjaan `BGbank` langsung tahu:
1. Konfigurasi ComfyUI & model yang **terbukti cepat** di Tesla T4 (`~16s` normal 4K, `~23s` panorama 4K).
2. Cara mengeksekusi job **anti-hang** lewat `google-colab-cli`.
3. **Kaidah prompt v4** (gabungan `LESSONS.md`, ilmu Agent #1 `TSB_SEQUENCER`, dan seluruh komentar user termasuk `v3_preview`).
4. Cara memakai **2-Pass Paired Foreground** (khusus `kafe_modern` & `kantor`).

> **Aturan Keras:** Jangan pernah mengedit `F:\COLAB_GOOGLE\workflows\*.json` atau dokumentasi di folder induk (`PROMPT_PLAYBOOK_TSB_COMFY.md`, `README_*.md`). Semua kode hidup di `BGbank/colab_worker/`.

---

## 1. Setup ComfyUI Cepat untuk Tesla T4 (`setup_flux_v2.py`)

**Kenapa pipeline lama lambat (`40–80s+`, bahkan `4–6 menit`)?**
- Lama memakai `FLUX.1 Kontext 12B` (`17.65 GB` → offload terus di T4 `15 GB`).
- Lama memakai `qwen_3_4b.safetensors` (`8.04 GB` BF16 penuh → swap VRAM + potensi emulasi BF16 di Turing `sm_75`).
- Lama menaruh `RealESRGAN_x4plus.pth` (`33.4 MB`, `4×` → `5120×2880`) **di dalam** graph ComfyUI sehingga berebut VRAM dengan diffusion setiap gambar.

**Setup v2/v4 yang TERBUKTI (install cuma `83.6 detik`):**
| Komponen | File | Ukuran | Catatan |
|---|---|---:|---|
| Diffusion | `flux-2-klein-4b-Q8_0.gguf` | `4.01 GB` (`4.30` dec) | `UnetLoaderGGUF`, loaded `4,209 MB` `torch.float16` |
| Text Encoder | `qwen_3_4b_fp4_flux2.safetensors` | `3.58 GiB` (`3.85` dec) | `CLIPLoader` `type="flux2"`, loaded `3,670 MB` **`full load: True`** |
| VAE | `flux2-vae.safetensors` | `0.31 GB` | `VAELoader` |
| Upscaler (TERPISAH!) | `realesr-animevideov3.pth` | **`2.4 MB`** | SRVGGNetCompact (sama keluarga dengan `upscale_new.py` lokal), dijalankan via `spandrel` `fp16` **setelah** generate |

**Flag wajib ComfyUI di T4 (`sm_75`, `major < 8`):**
```text
python3 main.py --listen 127.0.0.1 --port 8188 --disable-auto-launch --highvram --fp16-vae --fp16-unet
```
*(Bila di GPU Ampere/Ada seperti `L4` / `A100`, `--fp16-unet` tidak wajib — `setup_flux_v2.py` otomatis mendeteksi `compute_capability`.)*

**Kecepatan Riil Terukur di Tesla T4 (`timing_report.json`):**
- Normal `1280×720` (`wf01`, `anchor=0.5 MP`, 4 steps, `CFG=1.0`, `euler`, `Flux2Scheduler`): **`15.4–15.9s`** generate + **`0.57–0.59s`** AI upscale `3840×2160` + **`~0.8s`** simpan WebP q92 (`method=2`).
- Panorama `1920×768` (`2.5:1`, `wf01`, `anchor=0.45 MP`): **`21.7–21.9s`** generate + **`0.92–0.94s`** AI upscale `3840×1536`. *(Jauh lebih cepat & lebih variatif daripada `wf02` `44.6s`!)*
- Prop `1:1` (`1024×1024`, `wf01`, `anchor=0.75 MP` dari BG pasangannya): target **`2048×2048`** WebP (jangan pernah di-crop 16:9!).

**Urutan VRAM Aman:**
- Jalankan **seluruh gambar normal `1280×720` lebih dulu**, lalu `prop` (`1024×1024`), lalu **seluruh panorama `1920×768` terakhir** (karena panorama bisa memicu partial unload ~1 GB pada VRAM T4).
- Panggil `POST /free` (`{"unload_models": true, "free_memory": true}`) tepat sebelum menjalankan batch upscale `spandrel`.

---

## 2. Alur Eksekusi Anti-Hang di Colab (`google-colab-cli`)

`google-colab-cli v0.8.1` punya bug: saat WebSocket putus, CLI mencetak `RuntimeError: Connection was lost.` **lalu menggantung selamanya tanpa keluar**.

**Pola wajib:**
1. **Hanya** pakai distro WSL `GeminiAgent` dan path penuh `/home/agent/.local/bin/colab`. Jangan sentuh `Ubuntu-24.04`. Jangan baca/cetak keyring maupun `.env`.
2. **Jangan** jalankan `setup_flux_v2.py` atau `sample_v4_mass.py` secara blocking lewat `colab exec --timeout 0`!
   - Luncurkan **detached di dalam VM** (`subprocess.Popen(..., start_new_session=True)`) menulis stdout ke `/content/<job>.log` dan PID ke `/content/<job>.pid`.
   - Pantau progres memakai **`colab download -s <sess> /content/<job>.log ...`** (HTTP polos, cepat, tidak pernah hang WebSocket!).
   - **Penting (terbukti empiris 29 Des 2026):** `colab download` saja **tidak mereset timer idle kernel Jupyter Colab** — sesi detached yang hanya dipantau via HTTP bisa di-prune otomatis setelah **~25–30 menit**. Solusi: kirim 1 ping ringan `colab exec --timeout 30` (mis. `print('ping')`) setiap ~10 menit **atau** jalankan maksimal **≤ 2 wave (~15–18 menit)** per batch (sekaligus mengurangi risiko kehilangan wave terakhir saat upload).
3. **Upload per wave (`sample_v4_mass.py`):** tiap ~24 gambar selesai → `free_vram()` → upscale → upload HF `bg-drafts` + Supabase langsung (supaya hasil muncul bertahap di web dan aman jika sesi terputus).
4. **Higiene Rahasia:** jangan pernah upload `.env` ke VM atau menyimpannya di script/git. Saat memakai launcher detached yang butuh upload, kirim env lewat `--env` atau `os.environ` proses saja (jangan di-echo ke log!).
5. **Selalu cek `session_keeper.py`:** jangan jalankan `session_keeper.py` secara liar saat idle — loop retry-nya bisa menyalahartikan `HTTP 412` (sesi ganda) sebagai `HTTP 503` dan menahan sesi T4 berjam-jam.
6. **JANGAN matikan sesi** jika user meminta sesi dibiarkan hangat (`bgbank_v2`); matikan (`colab stop -s <nama>`) begitu user selesai bekerja.

---

## 3. Arsitektur Prompt v4 (WAJIB Diikuti Agent Pengganti)

### A. Prinsip Model `FLUX.2 [klein] 4B` (Distilled, `CFG=1.0`, `ConditioningZeroOut`)
1. **Afirmatif, bukan larangan berulang!** Karena `CFG=1.0` + `ConditioningZeroOut` **tidak punya negative prompt sejati**, kalimat larangan panjang seperti *"NO double door, NO second door on the side"* justru **memicu munculnya pintu kedua**.
   - **SALAH:** `"Exactly ONE door — NO double door, NO multiple doors, NO extra doorways."`
   - **BENAR:** `"On the LEFT stands one single brown wooden entry door (~50% frame height). The RIGHT side has only a wooden window and plain cream wall."` *(Jangan ulang kata `door` dua kali dalam 1 klausa!)*
2. **Style mengikuti referensi (`STYLE_FOLLOW`):** **jangan** hardcode kata `"watercolor"` / `"webtoon"` di prompt default. Pakai:
   > `REFERENCE USAGE RULE: Borrow ONLY the exact 2D art style, linework, shading grain, and color harmony from the reference image — keep the style identical. Invent a fresh layout and fresh wall colors suited to the description below.`
   Biarkan `ReferenceLatent` `0.5 MP` (`0.45 MP` untuk pano) yang membawa gaya asli tiap anchor.
3. **Anti-klon:** jangan pernah memakai rumus indeks sempit seperti `WALL_COLORS[(variant_idx * 2) % 6]`! Tulis spesifikasi bangunan berbeda satu per satu (warna dinding, atap, posisi pintu, bahan, waktu, anchor berbeda).
4. **Waktu default: *Flat Overcast Ambient* (Anti-Bayangan Jendela Tegas — TERBUKTI di `test_deshadow_ab.py`!):**
   - **Kenapa bayangan tegas muncul (bahkan di Nano Banana)?** Karena kata `"sunlight"`, `"golden"`, `"midday"`, `"clear blue sky"`, `"sunbeams"`, `"morning"`, `"late-afternoon"` memicu cahaya direksional tajam, sementara larangan `"no harsh shadow"` diabaikan pada `CFG=1.0`.
   - **Resep Mode A (Generate Baru, `+0s` biaya waktu):** buang semua kata pemicu arah cahaya tersebut, ganti dengan:
     - *Indoor:* `"uniform flat overcast ambient lighting, completely diffused wrap-around illumination from a calm pale-cloudy sky, even low-contrast matte exposure across every wall, furniture, and floor tile, preserving natural warm pastel tones with only faint subtle crevice shading"`
     - *Outdoor:* `"soft bright overcast cloudy-day ambient lighting, diffused wrap-around illumination from a uniform pale hazy sky, flat even low-contrast exposure across every wall, roof, door, and ground surface, natural balanced matte colors with faint subtle shading only right beneath edges"`
     - *Hangat (tanpa sinar diagonal):* `"soft warm-tinted overcast ambient lighting, completely diffused wrap-around glow from a uniform pale warm-cream cloudy sky, flat even low-contrast matte exposure"`
   - **Resep Mode B (`i2i` De-Shadow Relight, `~19s` normal / `~40s` pano):** untuk **menyelamatkan gambar yang sudah jadi & disukai** (termasuk hasil Nano Banana) tanpa mengubah garis/detail — pakai `wf02` dengan prompt relight *"Keep every single wall, door, window, furniture, ink outline, texture, and camera framing 100% identical and pixel-aligned. Change ONLY the lighting to flat, even, diffused overcast ambient light ... preserve the exact original warm wall hues"*. Terbukti memangkas rentang kontras `p90-p10` hingga **`-22% s/d -26%`** (`rt6_siang`: `159→124`, `pano20_kios`: `175→132`).
   - Malam hanya bila diminta (wajib *pre-grading blue-hour base*).
5. **Selalu akhiri dengan:** `NO people, NO characters, NO crowds, NO readable text, NO logos, NO watermarks.` *(Untuk jalanan/pano tambah `NO vehicles, NO parked motorcycles.`)*

### B. Kaidah Framing `TSB_SEQUENCER` Agent #1 (`KB_BG_STYLE.md`)
Semua BG interior/teras `action_stage` wajib ramah panggung bonerig 2.5D:
- **Kamera:** *strict medium-tight 16:9 straight-on eye-level* (maks ~10–15° menyamping; dilarang diagonal tajam / *bird's-eye* / efek aula terowongan!).
- **Plafon / lis atap atas:** tipis **`~10–14%`**.
- **Garis batas dinding–lantai (`v_back`):** rendah **`~78–79%`** dari atas → menyisakan **`~21–25%` lantai depan kosong rata** untuk karakter berdiri & berjalan.
- **Tinggi daun pintu:** besar & jelas **`~48–56%`** tinggi frame, kusen persegi utuh, gagang jelas, saklar lampu kecil di samping, **diputar posisinya** (`LEFT` / `CENTER-LEFT` / `CENTER-RIGHT` / `RIGHT`).
- **Kewajaran ekonomi Indonesia:** jangan upgrade kontrakan pekerja biasa ke WPC/LED cove mewah!

### C. Kaidah Khusus Per Kategori (Dari Feedback Verbatim User!)

| Kategori | Wajib Ada | Dilarang Keras |
|---|---|---|
| **`teras_depan`** | 1 pintu 1-daun afirmatif, tanpa pagar/gerbang menutupi pintu, lantai/teras bawah ~24% kosong, variasi cat/atap/bata/kisi kayu | Pagar depan tinggi, 2+ pintu, sudut miring parah, klon warna identik |
| **`perumahan`** | Framing **lebar lega** (langit & halaman luas di sekeliling rumah), tanpa pagar, 1 pintu afirmatif | Crop sempit, 2–3 pintu |
| **`ruko`** | Rolling shutter metal di satu sisi + **tepat 1 pintu kayu** di sisi sebelahnya, papan nama polos tanpa teks, trotoar kosong ~25% | Teks merek ngaco, 2 pintu kayu |
| **`warung`** | Etalase kaca makanan/sachet polos (tanpa teks merek), bangku kayu samping, atap seng/terpal pudar, jalan depan ~26% | Teks terbaca, gerobak memenuhi tengah depan |
| **`koridor_kos`** | *Hukum Tipologi Balik Pintu (`§2B`)*: selasar/koridor deretan 2–3 pintu kamar bernomor polos kecil + keset + rak sepatu pinggir, lantai keramik ~23% | Fasad rumah 1 pintu dilihat jauh dari jalan raya |
| **`ruang_tamu`** | Sofa **hadap kamera** mepet dinding belakang, lantai depan ~21–22% kosong bersih, pintu besar ~52% kiri/kanan, jendela gorden di tepi berlawanan, jam/kalender/kipas dinding/bufet kayu pendek | Sofa menyamping/membelakangi, **blok hitam TV di bottom foreground**, **lampu berdiri (*floor lamp*) di samping sofa** *(feedback v3 #7!)* |
| **`kamar`** | **TANPA jendela luar** (*windowless* — pintu mengarah ke ruang tengah), **ranjang menyamping horizontal** (siap rebahan & duduk!), dinding kusam/pastel hangat (bukan putih steril!), pintu kayu besar **jauh terpisah dari lemari**, kipas/kalender/gantungan handuk/saklar | Jendela luar, pintu blend warna dengan lemari, dinding putih rumah sakit, **lampu meja/nakas** *(feedback v3 #13!)* |
| **`dapur`** | Kompor 2 tungku/wastafel/rak piring/galon mepet dinding belakang, jendela kecil, keramik dinding bawah, lantai bawah ~22% kosong | Meja makan menghalangi tengah depan |
| **`kantor`** *(v4 Clean!)* | **Cetak TANPA meja & TANPA kursi!** Hanya dinding matte, blinds jendela, AC, whiteboard kosong, jam, filing cabinet pinggir, pintu ~52%, lantai kosong penuh | Menaruh meja/kursi ter-bake di BG *(feedback v3 #16!)* |
| **`kafe_modern`** *(v4 Clean!)* | **Cetak TANPA meja, TANPA kursi, TANPA bangku!** Hanya dinding matte/kisi kayu, jendela besar ke jalan, rak cangkir, papan menu polos kosong, monstera pojok, lampu gantung, lantai terrazzo kosong penuh | Menaruh kursi/meja ter-bake *(feedback v3 #15!)* |
| **`prop_paired`** *(Wave 4)* | **2-Pass Paired Foreground (`1024×1024` → `2048×2048` 1:1):** pakai BG Pass A sebagai `ReferenceLatent`, latar `#FFFFFF`, **LOW straight-on eye-level camera** (camera setinggi meja/kursi, **JANGAN tulis `top tilt / 10-12 degree`**!), kursi **lebar tanpa sandaran tangan (*wide armless*)**, 4 kaki lurus rata | Crop 16:9, tampak atas tinggi, sandaran tangan sempit, kaki anomali |
| **`jalan_panjang`** | **`wf01` `1920×768` (`2.5:1`, `anchor=0.45 MP`)** asimetris, 1 horizon datar, jalan aspal/paving kosong rata ~28–30% bawah. Variasi: semi-kota, perumahan kini, desa kini, kios/warung, gang kota, pinggir sekolah/masjid, **jalur jogging taman *mirror-safe* (0 bangku, 0 patung, 0 ikon unik!)** | `BARRU10` mirror simetris, `SeamlessTiling`, `wf02` yang cuma ganti warna |
| **`pos_ronda`** | **Cukup 1–2 saja yang sudah ada** — jangan diperbanyak lagi | Spam `pos_ronda` |

---

## 4. Checklist Menjalankan & Melanjutkan Batch

```powershell
# 1. Baca komentar terbaru user terlebih dahulu (WAJIB!)
python F:\COLAB_GOOGLE\BGbank\scripts\read_feedback.py --out F:\COLAB_GOOGLE\BGbank\scripts\feedback_latest.json

# 2. Dry-run lokal tanpa menyentuh CU
python F:\COLAB_GOOGLE\BGbank\colab_worker\sample_v4_mass.py --dry-run

# 3. Cek sesi Colab aktif (hanya GeminiAgent!)
wsl -d GeminiAgent -e /home/agent/.local/bin/colab sessions

# 4. Pantau job detached lewat HTTP (bebas hang WebSocket!)
wsl -d GeminiAgent -e /home/agent/.local/bin/colab download -s bgbank_v2 /content/sample_v4.log /home/agent/bgbank_v2_job/sample_v4.log
```

**Aturan saat selesai / berhenti:**
- Verifikasi jumlah baris di Supabase per `batch_name` (jangan percaya exit code saja!).
- Simpan `notes: None` di semua baris insert — `notes` milik user!
- Cek `scripts/read_feedback.py` sebelum merancang batch `v5` berikutnya agar setiap revisi user langsung terakomodasi.
