#!/usr/bin/env python3
"""
sample_props_daily.py — 100 prop kehidupan sehari-hari ala katalog
TSB_SEQUENCER `/PROPS`: SATU objek terisolasi per file, jenisnya mengikuti
katalog PROPS sequencer. Generate PUTIH saja di batch ini — penghilangan
background/cutout DITUNDA sesuai instruksi user (30 Des 2026).

Aturan generate mengikuti KB_05 + DEV_CHAR_UNIVERSAL_PROP_FORMULA:
- Anti-over-prop: hanya benda aksi on-screen (pegang/serah/taruh/buka/
  pakai/duduki), kelas setting harian (kontrakan/warung/rumah biasa).
- Kamera LOW straight-on eye-level (hanya sliver tipis permukaan atas;
  dilarang tampak atas — feedback user berulang).
- Alas/kaki lurus rata satu baseline (mendarat 0px di permukaan mana pun).
- Tas: satu jinjingan atas di tengah + badan bawah solid (hang_handle_1h);
  ransel: view 3/4 panel punggung (auto-strap rule).
- Kursi tamu/serving: lebar TANPA sandaran tangan; meja: kaki lurus
  T-trestle/pedestal rata satu garis.
- Makanan/minuman selalu di wadah/penyangga (tidak melayang).

Pipeline: wf01 1024x1024 (anchor RT 0.7 MP, style mengikuti referensi)
-> upscale realesr-animevideov3 -> WebP PUTIH 2048x2048. Upload per wave
ke HF bg-drafts (kategori prop_harian) + Supabase. TANPA cutout di batch
ini; helper cutout di file ini dormant (tidak dipakai).
"""
import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

try:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
except NameError:
    pass
for _cand in ("/content/BGbank/colab_worker", "/content/bgbank_job/colab_worker"):
    if _cand not in sys.path:
        sys.path.insert(0, _cand)

from sample_v2 import FastComfyClient, build_workflow_01  # noqa: E402
from sample_v4_mass import (  # noqa: E402
    ANCH_RT, NO_PEOPLE, STYLE_PAIR_PROP, upscale_batch_v4,
)
import worker_generate as wg  # noqa: E402

# (tag, deskripsi objek) — 100 prop harian BARU (disaring dari katalog
# PROPS/ root sequencer yang sudah ada; varian kelas/angle berbeda OK).
SPECS = [
    # ---- Wave 1: tas & jinjing ----
    ("tote_kanvas_polos", "plain beige canvas tote bag with two short top handles standing upright, solid flat bottom, one small front pocket"),
    ("kresek_merah_sayur", "red plastic grocery bag tied at the top handles and filled with green leafy vegetables peeking out, solid rounded bottom"),
    ("keranjang_pasar_bambu", "woven bamboo market basket with a single arched handle over the top, filled with fresh green vegetables, solid flat base"),
    ("ransel_sekolah_anak_34", "child school backpack in THREE-QUARTER view showing the padded back panel facing the camera-left, cushioned shoulder straps visible on the side, mesh side pocket on the right side, sturdy solid bottom"),
    ("tas_selempang_kain", "soft cloth sling bag with one long shoulder strap forming a high loop above the bag body, solid bottom"),
    ("duffel_olahraga", "small sports duffel bag with two top carry handles joined in the middle and a shoulder sling, solid flat bottom"),
    ("tas_kertas_cokelat", "brown paper shopping bag with twisted paper handles, folded top rim, solid flat bottom"),
    ("besek_bambu_tertutup", "closed woven bamboo besek food box with a lid and small loop handle on top, square solid base"),
    ("dompet_panjang_cokelat", "closed long brown leather wallet standing upright, simple stitching detail, no brand marks"),
    ("koper_besar_keluarga", "large family suitcase standing upright with extended telescopic pull handle, hard shell ridges, four small spinner wheels on one flat baseline"),
    # ---- Wave 2: makanan siap saji ----
    ("bubur_ayam_mangkok", "paper bowl of Indonesian chicken porridge topped with shredded chicken, crackers and celery, on a small saucer"),
    ("soto_ayam_mangkok", "ceramic bowl of soto ayam soup with glass noodles, half boiled egg and fried shallots, on a small saucer"),
    ("bakso_mangkok_komplit", "ceramic bowl of bakso meatball soup with noodles and greens, spoon resting on the saucer"),
    ("mie_goreng_piring", "plate of Indonesian fried noodles with egg, cabbage strips and cucumber slices"),
    ("nasi_liwet_daun", "small mound of savory coconut rice served on a banana leaf with a dried anchovy sambal portion and half egg beside it"),
    ("sate_ayam_piring", "plate of chicken satay skewers with a small bowl of peanut sauce beside them"),
    ("gorengan_tas_kertas", "open paper bag of assorted Indonesian fritters (gorengan) with crispy irregular shapes peeking from the top"),
    ("kue_lapis_piring", "small plate with a neat stack of colorful rainbow layer cake slices"),
    ("es_kelapa_muda_batok", "young green coconut with a drinking straw sticking out of the top opening"),
    ("wedang_jahe_gelas", "clear glass of warm ginger tea on a saucer with a small raw ginger piece beside it"),
    # ---- Wave 3: dapur kecil ----
    ("wajan_sutil_dalam", "dark wok pan with a wooden spatula resting inside it, long handle to one side, flat round bottom"),
    ("panci_tutup_kaca", "small stainless saucepan with a clear glass lid and knob, straight side handle"),
    ("rice_cooker_kecil", "small white rice cooker with its lid open showing cooked white rice and a rice paddle inside"),
    ("blender_plastik", "small plastic blender with a clear measuring jar on its motor base, unplugged"),
    ("termos_nasi_bundar", "round insulated rice warmer container with fitted lid and top carry handle"),
    ("talenan_pisau", "thick wooden cutting board with a simple kitchen knife lying flat on top of it"),
    ("rantang_susun_stainless", "three-tier stacked stainless tiffin carrier with a folding top handle over the tiers, flat stable base"),
    ("teko_enamel_biru", "blue enamel kettle with black rim, curved spout and arched handle over the top"),
    ("kompor_gas_satu_tungku", "single-burner portable gas stove, unlit, with a small gas canister attached at the side"),
    ("mangkok_plastik_susun", "neat stack of four colorful plastic bowls in different muted colors"),
    # ---- Wave 4: rumah tangga & kebersihan ----
    ("pengki_sampah", "simple plastic dustpan with a short handle, empty and clean"),
    ("sapu_ijuk", "palm-fiber broom with a long bamboo handle standing upright"),
    ("kemoceng_bulu", "soft feather duster with a short wooden handle"),
    ("pel_lantai_gagang", "flat cotton string mop with a long metal handle standing upright, damp mop head resting flat at the bottom"),
    ("gayung_plastik_biru", "blue plastic water dipper with a long handle and round cup bowl"),
    ("ember_cat_bekas_bersih", "clean empty used paint bucket with metal handle rests flat, blank label area with no text"),
    ("kain_lap_lipat", "neat stack of three folded cleaning cloths in muted colors"),
    ("keset_gulung_sabut", "rolled natural coir doormat standing upright as a neat tall cylinder tied with a strap"),
    ("keranjang_jemuran_penuh", "plastic laundry basket filled with a mound of unfolded plain clothes"),
    ("handuk_lipat_putih", "neat stack of folded white and cream towels"),
    # ---- Wave 5: elektronik ----
    ("tablet_layar_polos", "tablet computer with a blank lit screen (no text, no icons) in a plain dark case, standing upright slightly tilted"),
    ("hp_jadul_tombol", "old candybar keypad phone with a small dark blank screen and physical number buttons"),
    ("charger_kabel_gulung", "small white phone charger brick with its cable neatly coiled beside it"),
    ("powerbank_kabel_pendek", "slim rectangular power bank with a short cable loop on top, no brand marks"),
    ("remote_tv_hit138", "black television remote control standing upright, simple plain buttons without readable labels"),
    ("kipas_berdiri_rumah", "household standing fan with a round protective grille, three blades visible inside, pole stand with round base"),
    ("dispenser_galon", "countertop water dispenser with a large clear inverted water gallon bottle on top"),
    ("galon_air_isi_utuh", "full clear refill water gallon bottle standing upright with cap, empty handle grip at the neck"),
    ("kulkas_mini_satu_pintu", "small single-door mini refrigerator standing upright with a top freezer line and simple handle"),
    ("radio_kecil_antena", "small transistor radio with telescopic antenna extended diagonally and two round tuning knobs"),
    # ---- Wave 6: uang, dokumen & alat tulis ----
    ("map_dokumen_cokelat", "brown document folder with a strap-and-button closure standing upright slightly open"),
    ("binder_dokumen_tegak", "ring binder document folder standing upright showing its spine and metal rings edge"),
    ("buku_tulis_terbuka", "open lined notebook viewed from a low front angle showing blank ruled pages, pen resting in the center fold"),
    ("pulpen_hitam_polos", "plain black ballpoint pen lying diagonally with its cap on"),
    ("kalkulator_meja_polos", "simple desk calculator with a blank dark display and plain button grid (no readable numbers), standing slightly tilted"),
    ("amplop_kondangan_merah", "plain red wedding gift envelope standing upright, completely blank front with no text or decoration text"),
    ("kwitansi_kosong", "small stack of blank receipt papers with faint ruled lines, top sheet completely blank of handwriting"),
    ("gunting_kantor", "office scissors with black handles lying closed, blades pointing to one side"),
    ("cap_kantor_kecil", "small rubber stamp with a round wooden handle standing on its flat base"),
    ("penggaris_kayu_polos", "plain wooden ruler lying horizontally, blank surface without measurement text"),
    # ---- Wave 7: kursi, meja & furnitur kecil ----
    ("kursi_bak_mandi", "low plastic bathroom stool chair with drainage holes pattern, four short straight legs on one baseline"),
    ("dingklik_kayu_kecil", "small low wooden foot stool (dingklik) with thick seat slab and four straight legs"),
    ("kursi_lipat_besi", "open folding steel chair facing three-quarter front, simple frame with cross bars, four straight legs on one baseline"),
    ("sofa_1seat_armless_lebar", "single-seat sofa cushion chair, unusually WIDE armless (broad flat unobstructed seat cushion, NO armrests at all), low plain backrest, four short straight wooden legs"),
    ("meja_lipat_belajar", "small folding study table with a rectangular top and simple straight folding legs on one baseline"),
    ("meja_tamu_rendah_kayu", "low wooden coffee table with a thick rectangular top and four straight sturdy legs, narrower than a sofa"),
    ("rak_sepatu_2susun", "simple two-tier shoe rack frame completely empty, four straight legs, no shoes on the shelves"),
    ("lemari_laci_plastik", "small plastic drawer cabinet with three stacked drawers and simple handles, four short feet"),
    ("meja_rias_kecil", "small vanity table with a hinged mirror panel standing open in the middle and one small drawer, four straight legs"),
    ("kursi_goyang_kayu", "wooden rocking chair in side profile showing the curved rockers resting flat on the baseline, woven seat"),
    # ---- Wave 8: pribadi & bepergian ----
    ("payung_panjang_terlipat", "closed long umbrella standing upright with a curved J-hook handle on top and strap around the fabric"),
    ("jas_hujan_lipat", "neatly folded plain raincoat bundle tied with a strap, compact rectangular shape"),
    ("sandal_rumah_sepasang", "one pair of simple house sandals placed side by side pointing forward"),
    ("topi_rimba_polos", "plain wide-brim bucket hat without any logos or text"),
    ("kacamata_hitam_polos", "pair of plain black sunglasses in three-quarter front view"),
    ("jam_tangan_digital", "digital wristwatch with blank dark display standing upright as if on an invisible stand"),
    ("botol_minum_anak", "child water bottle with a straw spout cap and carry loop, plain bright color without cartoon prints"),
    ("kotak_bekal_anak", "child lunch box with a snap lid and side carry handle, plain color without cartoon prints"),
    ("helm_motor_fullface_polos", "plain full-face motorcycle helmet with clear visor raised, no logos or stickers"),
    ("botol_kaca_label_kosong", "small clear glass bottle with a blank white label (no text) and a simple cork stopper"),
    # ---- Wave 9: belanja & pasar ----
    ("kresek_beras_kecil", "small tied plastic sack of rice (5 kg style) standing upright with a knotted top"),
    ("setandan_pisang_kepok", "bunch of short bananas still joined at the thick stem"),
    ("jeruk_sekresek_merah", "red plastic bag filled with round oranges, tied handles on top"),
    ("tempe_bungkus_daun", "tempeh wrapped in a banana leaf parcel tied with a small bamboo string"),
    ("cabai_bumbu_plastik", "small clear plastic bag filled with red chilies and shallots"),
    ("timbangan_pasar_duduk", "simple market weighing scale with a flat round pan on top and a dial face without readable numbers"),
    ("botol_isi_ulang_polos", "clear refill bottle with a blank label and small cap, standing upright"),
    ("kantong_gula_pasir", "clear plastic bag of white granulated sugar tied at the top, compact pyramid bottom"),
    ("kerupuk_plastik_bundar", "clear plastic bag densely filled with round raw crackers stacked flat"),
    ("tray_telur_karton", "open cardboard egg tray holding six brown eggs in two rows"),
    # ---- Wave 10: anak & harian ----
    ("tas_bekal_jinjing", "insulated lunch tote bag with a single top handle and zipper line, solid flat bottom"),
    ("bola_sepak_polos", "classic soccer ball with plain black-and-white panels, no brand logos"),
    ("raket_badminton", "badminton racket leaning upright with strings and grip tape, plain frame without brand marks"),
    ("tali_skipping_gulung", "coiled skipping rope with two short wooden handles, neat loops"),
    ("layang_layang_plastik", "flat diamond plastic kite facing the camera with a simple string tail hanging down one side"),
    ("pancing_sederhana", "simple fishing rod standing upright diagonally with a small spinning reel near the handle"),
    ("boneka_kain_kecil", "small handmade cloth doll with simple stitched smile and yarn hair, sitting upright"),
    ("congklak_kayu_biji", "wooden congklak board with colorful seeds resting in its pits, viewed straight-on"),
    ("kantung_kelereng", "small drawstring cloth pouch with a few glass marbles spilling out at its base"),
    ("buku_cerita_anak", "closed hardcover childrens storybook with a plain colorful illustrated cover (no readable text), standing upright slightly tilted"),
]
SPECS2 = [
    ("kendi_tanah_liat_samping", "traditional clay water jug (kendi) seen from the exact SIDE PROFILE: rounded terracotta body, narrow neck and pouring lip pointing left, small drinking opening on top, solid flat base"),
    ("lampu_teplok_samping", "simple kerosene oil lamp (lampu teplok) from the exact SIDE PROFILE: glass chimney, metal font tank with handle loop, flat stable base"),
    ("ransel_dewasa_belakang", "adult backpack seen from the BACK (rear view): padded back panel facing the camera with two shoulder straps hanging naturally on both sides, top grab handle, solid bottom — a back view, not the front pocket side"),
    ("rol_kabel_listrik", "extension cable reel with thick black cable coiled around its spool, small plug at the end, flat round base"),
    ("obeng_tunggal_merah", "single large screwdriver with a red plastic handle standing upright on its flat handle end, metal shaft pointing straight up"),
    ("palu_martil_samping", "claw hammer from the exact SIDE PROFILE: wooden handle rising diagonally, steel claw head at the top, standing upright on the flat face of the head"),
    ("tang_kombinasi_samping", "combination pliers from the exact SIDE PROFILE with closed jaws pointing up and dipped plastic handles down, standing on the handle ends"),
    ("sekop_tanah_kecil", "small garden hand trowel from the exact SIDE PROFILE: flat metal scoop blade resting on the baseline, short wooden handle rising diagonally"),
    ("pot_bunga_tanah", "terracotta flowerpot with a leafy green plant, pot rim clearly visible, solid flat base, plant height about equal to pot height"),
    ("semprotan_air_plastik", "plain plastic hand spray bottle with trigger head, translucent body, flat round base, blank label area without text"),
    ("rak_piring_plastik", "plastic dish rack with vertical plate slots holding three plain white plates upright inside it, flat stable base"),
    ("tempat_tisu_rotan", "woven rattan tissue box holder with one white tissue sheet peeking from the oval slot on top, flat base"),
    ("wadah_bumbu_susun", "stack of three small round spice containers with fitted lids in muted colors, completely blank labels"),
    ("toples_kerupuk_besar", "large clear plastic jar densely filled with round raw crackers, lid screwed on top, flat base"),
    ("kaleng_biskuit_bulat", "round butter-biscuit tin with a plain patterned lid (no text, no logos), standing upright"),
    ("centong_sayur_samping", "plastic soup ladle from the exact SIDE PROFILE: deep round bowl at the bottom resting on the baseline, long handle rising up"),
    ("parutan_kelapa_duduk", "traditional seated coconut grater in three-quarter front-low view: low wooden seat board with a serrated metal blade at the front edge and a coconut half resting on the blade"),
    ("sikat_gigi_tunggal", "single toothbrush with a small toothpaste blob on the bristles, standing upright on its flat handle end"),
    ("gayung_tempurung", "coconut-shell water dipper (gayung batok) with a short bamboo handle, dark brown shell bowl facing front-up resting on its flat cut rim"),
    ("bendera_merah_putih", "small Indonesian red-and-white flag on a wooden pole held upright, flag fabric waving gently to one side in flat front view, pole base resting on the baseline"),
    ("karung_beras_besar", "large woven rice sack in 25 kg style tied at the top, bulging body with flat stable bottom, completely blank sack surface without text"),
    ("peti_kayu_sayur", "wooden vegetable crate filled with round cabbages, horizontal slatted sides, flat base"),
    ("troli_pasar_samping", "small two-wheel market hand trolley seen from the exact SIDE PROFILE as if being pulled: tilted frame with handle angled back, toe plate down, two wheels resting on the baseline"),
    ("tas_pinggang_kain", "fabric waist bag (tas pinggang) in three-quarter front view with its adjustable strap forming a loop behind the pouch, solid rounded pouch bottom"),
    ("topi_baseball_polos", "plain baseball cap in three-quarter side view showing the curved brim pointing left, completely blank panels without logos or text"),
    ("kacamata_baca", "wire-frame reading glasses in three-quarter front view with temples open, clear blank lenses, resting on the bottom rims"),
    ("jam_dinding_bundar", "round wall clock facing the camera with a plain white face, simple hour markers without numbers or text, two hands, small hanging loop on top"),
    ("bingkai_foto_kosong", "empty standing photo frame in three-quarter front view with a completely blank white inner area and a small support leg behind, flat base"),
    ("cermin_tangan", "hand mirror facing the camera showing a smooth pale reflective mirror surface, short handle below the round frame"),
    ("sofa_bench_1seat_armless", "low wide ONE-seat bench sofa: a single broad seat cushion as wide as a small bench, completely OPEN sides with NO armrests at all (no side bolsters), plain low backrest panel, four short straight wooden legs on one baseline"),
]
assert len(SPECS) == 100, len(SPECS)
assert len(SPECS2) == 30, len(SPECS2)


def build_jobs(seed_base=4400000, specs=None):
    jobs = []
    use_set = specs or SPECS
    daily2 = use_set is SPECS2
    cam = (
        "LOW STRAIGHT-ON EYE-LEVEL CAMERA at object height with the viewpoint exactly as described "
        "below (front view, exact side profile, back view, or three-quarter view): "
        if daily2 else
        "LOW STRAIGHT-ON EYE-LEVEL FRONT CAMERA directly in front at object height: "
    )
    for i, (tag, desc) in enumerate(use_set, start=1):
        prompt = (
            f"{STYLE_PAIR_PROP}Single isolated {desc}, centered with generous empty margin on a "
            f"completely pure solid flat white background (#FFFFFF). {cam}almost flat elevation "
            f"showing the FULL height of the object and only a very thin sliver of any top surface, "
            f"zero high-angle looking down, no top-down view. The object rests on one flat horizontal "
            f"baseline with every leg and bottom edge sitting on the same line. Clean crisp ink "
            f"silhouette, flat even diffused light, pure white background. {NO_PEOPLE}"
        )
        jobs.append({
            "wave": (i - 1) // 10 + 1, "index": i, "tag": tag,
            "anchor": ANCH_RT[(i - 1) % len(ANCH_RT)],
            "category": "prop_harian", "kind": "prop",
            "w": 1024, "h": 1024, "seed": seed_base + i * 149,
            "prompt": prompt,
        })
    return jobs


def cutout_white_to_png(src_path, dst_path):
    """White-key cutout persis gaya PROPS sequencer: flood dari border
    pada piksel nyaris-putih + lubang background kecil (<2% kanvas,
    mis. loop gagang) ikut transparan; sisanya (isi objek) solid.
    Lalu trim ke bbox alpha + padding 3%."""
    import numpy as np
    from PIL import Image, ImageFilter
    from scipy import ndimage

    im = Image.open(src_path).convert("RGB")
    arr = np.asarray(im)
    minc = arr.min(axis=2)
    bgmask = minc >= 240
    lab, n = ndimage.label(bgmask)
    border = set(np.unique(np.concatenate(
        [lab[0, :], lab[-1, :], lab[:, 0], lab[:, -1]])).tolist())
    border.discard(0)
    sizes = np.bincount(lab.ravel())
    total = lab.size
    transp = set(border)
    for lb in range(1, n + 1):
        if sizes[lb] < 0.02 * total:
            transp.add(lb)
    alpha = np.where(np.isin(lab, list(transp)), 0, 255).astype("uint8")
    alpha = np.array(Image.fromarray(alpha, "L").filter(ImageFilter.GaussianBlur(0.7)), copy=True)
    alpha[alpha < 8] = 0
    out = Image.fromarray(np.dstack([arr, alpha]), "RGBA")
    ys, xs = np.where(alpha > 8)
    if len(xs):
        x0, x1, y0, y1 = int(xs.min()), int(xs.max()), int(ys.min()), int(ys.max())
        padx = int((x1 - x0) * 0.03) + 4
        pady = int((y1 - y0) * 0.03) + 4
        out = out.crop((max(0, x0 - padx), max(0, y0 - pady),
                        min(out.width, x1 + padx + 1), min(out.height, y1 + pady + 1)))
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    out.save(str(dst_path), optimize=True)
    return dst_path


def make_thumb_png(png_path, dst_path, size=512):
    from PIL import Image

    im = Image.open(png_path).convert("RGBA")
    bg = Image.new("RGBA", im.size, (222, 222, 222, 255))
    bg.alpha_composite(im)
    bg = bg.convert("RGB")
    bg.thumbnail((size, size))
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    bg.save(str(dst_path), quality=88)
    return dst_path


def parse_args():
    ap = argparse.ArgumentParser(description="BGbank prop harian: 100 PNG transparan ala PROPS sequencer.")
    ap.add_argument("--refs-dir", default="/content/BGbank/REFERENSI")
    ap.add_argument("--comfy-dir", default="/content/ComfyUI")
    ap.add_argument("--comfy-url", default="http://127.0.0.1:8188")
    ap.add_argument("--workdir", default="/content/bgbank_props_work")
    ap.add_argument("--batch-name", default="")
    ap.add_argument("--waves", default="1,2,3,4,5,6,7,8,9,10")
    ap.add_argument("--seed-base", type=int, default=4400000)
    ap.add_argument("--set", choices=["daily1", "daily2"], default="daily1")
    ap.add_argument("--clip-name", default="qwen_3_4b_fp4_flux2.safetensors")
    ap.add_argument("--target-w", type=int, default=2048)
    ap.add_argument("--no-upload", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    return ap.parse_known_args()[0]


def main():
    args = parse_args()
    all_jobs = build_jobs(args.seed_base, specs=(SPECS2 if args.set == "daily2" else SPECS))
    want_waves = {int(x.strip()) for x in args.waves.split(",") if x.strip().isdigit()}
    selected = [j for j in all_jobs if j["wave"] in want_waves]
    batch_name = wg.slugify(args.batch_name or "props_daily_" + datetime.now().strftime("%Y%m%d_%H%M%S"))

    if args.dry_run:
        from collections import Counter
        print(json.dumps({
            "dry_run": True, "batch_name": batch_name, "total": len(selected),
            "by_wave": dict(Counter(j["wave"] for j in selected)),
            "by_category": dict(Counter(j["category"] for j in selected)),
            "unique_anchors": sorted({j["anchor"] for j in selected}),
        }, ensure_ascii=False, indent=2))
        return

    env_values = {
        "HF_TOKEN": os.environ.get("HF_TOKEN", ""),
        "HF_USERNAME": os.environ.get("HF_USERNAME", ""),
        "SUPABASE_URL": os.environ.get("SUPABASE_URL", ""),
        "SUPABASE_SERVICE_ROLE_KEY": os.environ.get("SUPABASE_SERVICE_ROLE_KEY", ""),
        "SUPABASE_THUMB_BUCKET": os.environ.get("SUPABASE_THUMB_BUCKET", "thumbnails"),
    }
    env_values["HF_DRAFT_REPO"] = f"{env_values['HF_USERNAME']}/bg-drafts" if env_values["HF_USERNAME"] else ""
    if not args.no_upload:
        miss = [k for k in ("HF_TOKEN", "HF_USERNAME", "SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY") if not env_values[k]]
        if miss:
            raise SystemExit("MISSING ENV: " + ", ".join(miss))

    refs_dir = Path(args.refs_dir)
    workdir = Path(args.workdir) / batch_name
    base_dir = workdir / "base_png"
    out_4k = workdir / "white_webp"
    out_cut = workdir / "cutout_png"
    out_th = workdir / "thumbs"
    base_dir.mkdir(parents=True, exist_ok=True)
    upscaler_pth = Path(args.comfy_dir) / "models/upscale_models/realesr-animevideov3.pth"

    comfy = FastComfyClient(args.comfy_url)
    if not comfy.is_alive():
        raise SystemExit(f"ERROR: ComfyUI tidak menjawab di {args.comfy_url}")

    uploaded_cache = {}
    total_ok = total_uploaded = total_fail_up = 0
    t_all0 = time.time()
    print(f"[start] batch={batch_name} total_jobs={len(selected)} waves={sorted(want_waves)}", flush=True)

    for wnum in sorted(want_waves):
        wjobs = [j for j in selected if j["wave"] == wnum]
        if not wjobs:
            continue
        t_w0 = time.time()
        print(f"\n=== WAVE {wnum} ({len(wjobs)} jobs) ===", flush=True)
        wave_base_items = []
        wave_meta = {}
        for job in wjobs:
            ref_path = refs_dir / job["anchor"]
            if not ref_path.is_file():
                print(f"[{job['index']}] SKIP anchor missing: {ref_path}", flush=True)
                continue
            ck = str(ref_path)
            if ck not in uploaded_cache:
                uploaded_cache[ck] = comfy.upload_ref(ref_path)
            stem = f"{batch_name}_w{wnum}_{job['index']:03d}_{job['tag']}_{job['seed']}"
            wf = build_workflow_01(
                prompt=job["prompt"], ref_image_name=uploaded_cache[ck], seed=job["seed"],
                width=job["w"], height=job["h"], anchor_megapixels=0.7,
                clip_name=args.clip_name, filename_prefix=stem)
            try:
                pid = comfy.queue(wf)
                png_bytes, tinfo = comfy.wait_and_download(pid)
            except Exception as exc:
                print(f"[{job['index']}] GAGAL {stem}: {exc}", flush=True)
                continue
            out_png = base_dir / f"{stem}.png"
            out_png.write_bytes(png_bytes)
            wave_base_items.append((str(out_png), job["kind"]))
            wave_meta[out_png.name] = (job, stem, job["anchor"], tinfo)
            total_ok += 1
            print(f"[w{wnum} {len(wave_base_items)}/{len(wjobs)}] OK {job['tag']} srv={tinfo['srv_exec_s']}s", flush=True)

        comfy.free_vram()
        up_res = upscale_batch_v4(wave_base_items, out_4k, out_th, upscaler_pth, target_w=args.target_w)
        if not args.no_upload and up_res:
            uploader = wg.BatchUploader(env_values=env_values, upload_every=6, workdir=workdir)
            uploader.start()
            for pname, uinfo in up_res.items():
                job, stem, ref_label, tinfo = wave_meta[pname]
                fn = Path(uinfo["out_4k"]).name
                hf_path = f"{job['category']}/{batch_name}/{fn}"
                row = {
                    "batch_name": batch_name,
                    "category": job["category"],
                    "status": "draft",
                    "rating": None,
                    "notes": None,
                    "prompt": job["prompt"],
                    "negative_prompt": None,
                    "seed": job["seed"],
                    "model_name": f"flux-2-klein-4b-Q8_0.gguf+{args.clip_name}",
                    "ref_image": ref_label,
                    "workflow_json": {
                        "wave": wnum, "kind": job["kind"], "w": job["w"], "h": job["h"],
                        "tag": job["tag"], "lighting": "flat_even",
                        "cutout": "none_deferred_by_user",
                        "srv_exec_s": tinfo.get("srv_exec_s"), "upscale_s": uinfo.get("upscale_s"),
                        "upscaler": "realesr-animevideov3.pth",
                    },
                    "hf_draft_path": hf_path,
                    "hf_perm_path": None,
                    "thumb_path": hf_path,
                }
                uploader.add({"row": row, "file_4k": uinfo["out_4k"], "file_thumb": uinfo["out_thumb"]})
            uploader.finish()
            total_uploaded += uploader.done_count
            total_fail_up += uploader.failed_count
            print(f"=== WAVE {wnum} DONE in {time.time()-t_w0:.1f}s | uploaded={uploader.done_count} fail={uploader.failed_count} ===",
                  flush=True)

    print(f"\n[ALL DONE] batch={batch_name} total_gen={total_ok} total_uploaded={total_uploaded} "
          f"fail_upload={total_fail_up} elapsed={time.time()-t_all0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
