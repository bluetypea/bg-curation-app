#!/usr/bin/env python3
"""
sample_realworld2.py — Koreksi batch real-world (31 Des 2026, feedback user):
Batch v6 (`realworld_20261231`) DITOLAK user: (1) style terlalu realistis
karena bahasa kamera foto + klausul gaya digeser, (2) gerobak dibuat sebagai
BG scene berbayar background padahal harusnya PROP putih bersih ala PROPS,
(3) rumah panggung/tradisional (betang/joglo/limasan/jerami) BUKAN rumah
warga biasa Indonesia. Batch v6 dipindah semua ke status `ragu`.

Batch koreksi ini (28 percobaan, diseleksi 20 terbaik):
  - STYLE LOCK DIPULIHKAN PERSIS pola terbukti batch approved: STYLE_FOLLOW
    (rumah) / STYLE_PAIR_PROP (prop) di kalimat pertama, TANPA kata kamera
    foto/lensa/f-stop sama sekali.
  - Rumah HANYA rumah warga tembok/bata sederhana kampung & kota kecil:
    plester warna pudar/pastel, atap genteng atau seng, teras kecil,
    "(no front fence or gate)", jendela kaca gelap eksplisit, 1 pintu
    single-panel utuh tak terhalangi. Termasuk varian sangat umum:
    setengah diplester (bata ekspos di bawah, plester di atas) dan
    rumah bata sedang dibangun.
  - Gerobak sebagai PROP PUTIH ala PROPS TSB_SEQUENCER: satu objek
    terisolasi di latar #FFFFFF murni, elevasi depan eye-level (atau 3/4
    ringan untuk ayam geprek), roda+kaki satu baseline, papan nama BLANK.
    Kategori `prop_harian`, kind `prop` (upscale 2048x2048).
Template rumah meniru persis `sample_v4_mass.py` perumahan_specs (terbukti
tingkat approved tertinggi); template prop meniru `sample_props_daily.py`.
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
    ANCH_OUT, ANCH_RT, FLAT_TIMES, NO_PEOPLE, STYLE_FOLLOW, STYLE_PAIR_PROP,
    upscale_batch_v4,
)
import worker_generate as wg  # noqa: E402

# ---------------- RUMAH WARGA BIASA (14) ----------------
# (tag, real_ref, setting, yard, wall, roof, dside, oside, other)
HOUSE_SPECS = [
    ("rw2_rumah_krem_genteng_teras", "candidates2/cat_houses_1.jpg", "village", "packed-earth yard",
     "warm cream plastered brick walls (#EFE3C8) with a slightly weathered base", "classic terracotta clay tile roof",
     "RIGHT", "LEFT", "wooden casement window with dark glass panes"),
    ("rw2_rumah_seng_biru_teras", "candidates2/cat_houses_1.jpg", "village", "dirt yard",
     "clean white plastered brick walls with peach-orange trim boards", "steep blue corrugated galvanized metal roof",
     "RIGHT", "LEFT", "twin window with dark glass panes and green lattice trim"),
    ("rw2_rumah_sage_atap_seng", "candidates2/cat_houses_1.jpg", "small-town", "grass-and-earth yard",
     "pale sage-green plastered brick walls with faded patches near the base", "dull grey corrugated galvanized metal roof",
     "LEFT", "RIGHT", "wooden window with dark glass and a small planter box below"),
    ("rw2_rumah_peach_genteng", "candidates2/cat_houses_2.jpg", "village", "grass yard",
     "soft peach plastered brick walls (#EBC9A8)", "dark terracotta clay tile roof",
     "RIGHT", "LEFT", "tall twin window with dark glass panes and simple curtains half-drawn"),
    ("rw2_rumah_turquoise_gang", "candidates2/cat_houses_2.jpg", "kampung lane in a small town", "narrow paved lane strip",
     "faded turquoise plastered brick walls", "simple clay tile gable roof",
     "LEFT", "RIGHT", "small wooden window with dark glass panes and tangled overhead power cables above the roof edge"),
    ("rw2_rumah_setengah_diplester", "candidates2/cat_houses_3.jpg", "village", "earth yard with a small stack of spare bricks",
     "half-finished walls: exposed red clay brick on the lower half and fresh cream plaster on the upper half", "terracotta clay tile roof",
     "RIGHT", "LEFT", "empty window opening with a simple brown wooden frame and dark glass pane fitted"),
    ("rw2_rumah_bata_sedang_dibangun", "candidates2/cat_houses_3.jpg", "village", "weedy grass yard",
     "exposed red clay brick walls with grey cement mortar and raw concrete frame columns", "finished greenish corrugated metal roof already mounted",
     "RIGHT", "LEFT", "dark window openings with rough wooden ladders leaning against the front wall"),
    ("rw2_deret_tiga_rumah_warga", "candidates2/cat_houses_2.jpg", "village", "flat green field strip",
     "three modest neighboring houses in faded cream, pale blue and peach plastered brick", "mixed terracotta clay tile roofs at slightly different heights",
     "RIGHT", "LEFT", "dark glass windows on every house front"),
    ("rw2_rumah_sudut_kota_kecil", "candidates2/cat_houses_2.jpg", "small-town street corner", "empty concrete sidewalk strip",
     "clean pale grey-beige plastered brick walls", "grey concrete tile roof",
     "LEFT", "RIGHT", "wooden casement window with dark glass panes and a low flowerbed below"),
    ("rw2_rumah_putih_atap_abu", "candidates2/cat_houses_1.jpg", "village", "packed-earth yard",
     "plain white plastered brick walls with a weathered grey base", "grey corrugated metal roof",
     "RIGHT", "LEFT", "small square window with dark glass panes and white frame"),
    ("rw2_rumah_kuning_mentega", "candidates2/cat_houses_2.jpg", "small-town", "grass yard",
     "pale butter-yellow plastered brick walls", "classic curved terracotta clay tile roof",
     "RIGHT", "LEFT", "wooden double window with dark glass panes, pale curtains and a low flowerbed"),
    ("rw2_rumah_pudar_seng_karat", "candidates2/cat_houses_3.jpg", "kampung", "worn dirt yard",
     "faded dirty-cream plastered brick walls with peeling paint patches", "patchwork rusty corrugated zinc roof in two tones",
     "LEFT", "RIGHT", "small wooden window with dark glass panes"),
    ("rw2_rumah_dua_lantai_kota_kecil", "candidates2/cat_houses_2.jpg", "small-town", "narrow concrete forecourt strip",
     "modest two-story cream plastered brick house walls with a tiny first-floor side balcony", "simple clay tile roof",
     "RIGHT", "LEFT", "two dark glass windows on the upper floor and one barred window beside the door"),
    ("rw2_rumah_bata_ekspos_selesai", "candidates2/cat_houses_3.jpg", "village", "earth yard with stepping stones",
     "finished exposed red-orange clay brick walls left unplastered with neat grey mortar joints", "dark terracotta clay tile roof",
     "LEFT", "RIGHT", "wooden window with dark glass panes and a small potted plant on the sill"),
]

# ---------------- GEROBAK PROP PUTIH ala PROPS (14) ----------------
# (tag, real_ref, tiga_perempat_bool, desc)
PROP_SPECS = [
    ("rw2_prop_bakso_dorong", "candidates2/cart_bakso_1.jpg", False,
     "Indonesian bakso pushcart (gerobak bakso): wooden box body, slanted glass display case across the front filled with trays of round meatballs, a big lidded aluminum soup pot on the right side of the counter, a neat stack of white bowls on the left, a flat canopy roof on four slender posts with a completely blank green signboard panel, two large spoked wheels at the bottom sides and wooden push handles"),
    ("rw2_prop_bakso_motor", "candidates2/cart_bakso_2.jpg", False,
     "Indonesian motorcycle bakso cart seen straight from the front as one merchant unit: the plain red motorbike nose centered at the bottom front, directly behind it a tall wooden cart box with a glass shelf holding bowls and cracker trays, a big aluminum soup pot on the side shelf, and a wide completely blank green signboard panel across the top with clean unlettered surfaces"),
    ("rw2_prop_batagor", "candidates2/cart_bakso_3.jpg", False,
     "Indonesian batagor cart: reddish-brown varnished wooden frame, tall glass display cabinet in the upper front filled with stacked fried dumplings, one giant wok with golden fried pieces and a wire strainer on the front counter, a flat overhanging roof slab, stacked serving plates inside the glass, and one large spoked bicycle wheel visible at the lower left side"),
    ("rw2_prop_sate", "candidates2/cart_bakso_4.jpg", False,
     "Indonesian sate pushcart (gerobak sate): long wooden box body, a long charcoal grill trough across the front counter laid with neat rows of skewered meat, bundles of raw satay skewers hanging from a rail under the canopy, a deep peanut-sauce pot and folded banana-leaf bases stacked at one end, a flat striped canvas canopy with a completely blank solid-color banner panel, and two large spoked wheels"),
    ("rw2_prop_angkringan", "candidates2/ov_angkringan_1.jpg", False,
     "Indonesian angkringan cart: one long low dark-weathered wooden cart body, a big black kettle on a tiny charcoal stove at the left end, a neat row of glass jars with colorful snacks under a glass case along the counter, a completely blank wooden signboard panel above the jars, a flat canopy roof on posts, and two wheels with folded low wooden stools stacked at the right side"),
    ("rw2_prop_kopi", "candidates2/ov_angkringan_2.jpg", False,
     "Indonesian street coffee cart (gerobak kopi): sturdy wooden box body, one big polished metal kettle on a small stove, neat rows of small colorful instant-coffee sachets pinned on a front display board as tiny blank color rectangles, tall stacks of plastic cups, a flat canopy with a completely blank signboard panel, and two wheels"),
    ("rw2_prop_gorengan", "candidates2/stall_market_4.jpg", False,
     "Indonesian gorengan fried-snack cart: wooden frame with a wide glass display front showing stacked trays of golden fried fritters and tofu puffs, a black wok with a wire strainer on the right counter, plastic tongs resting on the trays, a striped canvas canopy on four poles with a completely blank banner panel, and two wheels"),
    ("rw2_prop_martabak", "PROPS/gerobak_tahu_krispi.png", False,
     "Indonesian martabak cart: wide rectangular wooden counter body, one huge round flat black griddle pan centered on the counter with a tall metal batter jug beside it, a neat stack of folded thin crepes on a tray, a high flat canopy on four posts with a completely blank solid-color signboard panel, and two large wheels plus small front caster legs"),
    ("rw2_prop_es_kelapa", "candidates2/cart_bakso_1.jpg", False,
     "Indonesian young-coconut ice cart (gerobak es kelapa): wooden box body, a big neat pyramid pile of fresh green coconuts heaped on the front counter, a glass-front ice chest beside the pile, one tall stack of drinking cups, a flat canopy roof with a completely blank light-blue signboard panel, and two spoked wheels"),
    ("rw2_prop_tahu_krispi_props", "PROPS/gerobak_tahu_krispi.png", False,
     "a boxy Indonesian crispy-tofu pushcart exactly in real street-cart form: rectangular light-wood panel body, flat blue roof slab overhanging on white corner posts, one wide completely blank white signboard panel across the middle front with a clean unlettered surface, a wooden push handle sticking out of the right side, and one black support leg at the front corner"),
    ("rw2_prop_molenmini_props", "PROPS/gerobak_molenmini.png", False,
     "a boxy Indonesian mini-molen snack pushcart exactly in real street-cart form: rectangular grey-blue aluminium panel body, flat blue roof slab overhanging on white corner posts, one wide completely blank white signboard panel across the middle front with a clean unlettered surface, a wooden push handle sticking out of the right side, and one small black support leg"),
    ("rw2_prop_ayam_geprek_props", "PROPS/GEROBAK AYAM GEPREK.png", True,
     "Indonesian fried-chicken cart (gerobak ayam geprek): wooden plank body on two large spoked wheels, a pointed pyramid canopy of plain red canvas (solid color, no stripes), a completely blank wide banner panel under the canopy edge, a glass display case heaped with golden fried chicken pieces, a mound of white rice in a tray, hanging chili strings on the front panel, and a side crate of bottled drinks"),
    ("rw2_prop_siomay", "candidates2/cart_bakso_1.jpg", False,
     "Indonesian siomay steamer cart: wooden box body, three stacked round bamboo steamer baskets on the left counter filled with pale siomay dumplings, a glass display case with cabbage rolls in the center, a peanut-sauce bowl and serving tongs, a flat canopy with a completely blank signboard panel, and two large spoked wheels"),
    ("rw2_prop_es_teh", "candidates2/ov_angkringan_2.jpg", False,
     "Indonesian iced-tea cart (gerobak es teh): wooden box body with a glass display front holding rows of plastic cups, one big clear beverage dispenser filled with amber tea on the counter with a tap at the bottom, a pile of ice cubes in a metal tray beside it, a flat canopy with a completely blank signboard panel, and two wheels"),
]

assert len(HOUSE_SPECS) == 14 and len(PROP_SPECS) == 14
SEQ = HOUSE_SPECS + PROP_SPECS


def house_prompt(spec, tl):
    _tag, _ref, setting, yard, wall, roof, dside, oside, other = spec
    return (
        f"{STYLE_FOLLOW}Wide spacious straight-on eye-level exterior view of one modest "
        f"Indonesian {setting} house set comfortably back with generous open sky and wide "
        f"{yard} around it (no front fence or gate): {wall}, {roof}. On the {dside} sits a "
        f"small covered front porch framing one single brown wooden entry door fully visible "
        f"and completely unobstructed, with stepping stones leading straight to it. The "
        f"{oside} facade is continuous plastered masonry featuring only a {other}. Leafy "
        f"tropical shade tree far at the outer edge, flat empty ground strip across bottom "
        f"~23%. {FLAT_TIMES[tl]}. {NO_PEOPLE}"
    )


def prop_prompt(spec):
    _tag, _ref, tiga_empat, desc = spec
    if tiga_empat:
        cam = (
            "EYE-LEVEL THREE-QUARTER FRONT CAMERA at object height from a slight front-side "
            "angle of about 25 degrees: showing the front face and one side face with the FULL "
            "height of the cart, zero high-angle looking down, no top-down view. "
        )
    else:
        cam = (
            "LOW STRAIGHT-ON EYE-LEVEL FRONT CAMERA directly in front at object height: almost "
            "flat front elevation showing the FULL height of the cart and only a very thin "
            "sliver of any top surface, zero high-angle looking down, no top-down view. "
        )
    return (
        f"{STYLE_PAIR_PROP}Single isolated {desc}, centered with generous empty margin on a "
        f"completely pure solid flat white background (#FFFFFF). {cam}The cart rests on one "
        f"flat horizontal baseline with every wheel and leg sitting on the same line. Clean "
        f"crisp ink silhouette, flat even diffused light, pure white background. {NO_PEOPLE} "
        f"NO readable text anywhere, NO logos, NO watermarks, NO scenery, NO ground surface "
        f"beyond the white background."
    )


def build_jobs(seed_base=7700000):
    jobs = []
    times = ["pagi", "siang", "sore"]
    for i, spec in enumerate(SEQ, start=1):
        tag, real_ref = spec[0], spec[1]
        tl = times[(i - 1) % 3]
        if i <= len(HOUSE_SPECS):
            jobs.append({
                "wave": (i - 1) // 7 + 1, "index": i, "tag": tag,
                "anchor": ANCH_OUT[(i - 1) % len(ANCH_OUT)],
                "category": "perumahan", "time": tl, "kind": "normal",
                "w": 1280, "h": 720, "seed": seed_base + i * 149,
                "real_ref": real_ref, "prompt": house_prompt(spec, tl),
            })
        else:
            jobs.append({
                "wave": (i - 1) // 7 + 1, "index": i, "tag": tag,
                "anchor": ANCH_RT[(i - 1) % len(ANCH_RT)],
                "category": "prop_harian", "time": tl, "kind": "prop",
                "w": 1024, "h": 1024, "seed": seed_base + i * 149,
                "real_ref": real_ref, "prompt": prop_prompt(spec),
            })
    return jobs


def parse_args():
    ap = argparse.ArgumentParser(description="BGbank real-world koreksi v2: 14 rumah warga + 14 gerobak prop putih.")
    ap.add_argument("--refs-dir", default="/content/BGbank/REFERENSI")
    ap.add_argument("--comfy-dir", default="/content/ComfyUI")
    ap.add_argument("--comfy-url", default="http://127.0.0.1:8188")
    ap.add_argument("--workdir", default="/content/bgbank_realworld2_work")
    ap.add_argument("--batch-name", default="")
    ap.add_argument("--waves", default="1,2,3,4")
    ap.add_argument("--seed-base", type=int, default=7700000)
    ap.add_argument("--clip-name", default="qwen_3_4b_fp4_flux2.safetensors")
    ap.add_argument("--target-w", type=int, default=3840)
    ap.add_argument("--no-upload", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    return ap.parse_known_args()[0]


def main():
    args = parse_args()
    all_jobs = build_jobs(args.seed_base)
    want_waves = {int(x.strip()) for x in args.waves.split(",") if x.strip().isdigit()}
    selected = [j for j in all_jobs if j["wave"] in want_waves]
    batch_name = wg.slugify(args.batch_name or "realworld2_" + datetime.now().strftime("%Y%m%d_%H%M%S"))

    if args.dry_run:
        from collections import Counter
        print(json.dumps({
            "dry_run": True, "batch_name": batch_name, "total": len(selected),
            "by_wave": dict(Counter(j["wave"] for j in selected)),
            "by_category": dict(Counter(j["category"] for j in selected)),
            "by_kind": dict(Counter(j["kind"] for j in selected)),
            "unique_anchors": sorted({j["anchor"] for j in selected}),
            "sample_house_prompt": next((j["prompt"] for j in selected if j["kind"] == "normal"), "")[:500],
            "sample_prop_prompt": next((j["prompt"] for j in selected if j["kind"] == "prop"), "")[:500],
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
    out_4k = workdir / "4k"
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
            stem = f"{batch_name}_w{wnum}_{job['index']:03d}_{job['tag']}_{job['time']}_{job['seed']}"
            wf = build_workflow_01(
                prompt=job["prompt"], ref_image_name=uploaded_cache[ck], seed=job["seed"],
                width=job["w"], height=job["h"], anchor_megapixels=0.45,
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
                        "tag": job["tag"], "real_ref": job["real_ref"],
                        "lighting": "flat_overcast", "formula": "realworld2_stylelock_restore",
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
