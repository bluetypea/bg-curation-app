#!/usr/bin/env python3
"""
sample_realworld.py — Batch riset REAL-WORLD -> BG (31 Des 2026).

32 percobaan dari foto asli Indonesia (Wikimedia Commons/Openverse, pool
`BGbank/colab_worker/output/real_refs/`) + formula gerobak katalog PROPS
TSB_SEQUENCER (`GEROBAK AYAM GEPREK.png`, `gerobak_molenmini.png`,
`gerobak_tahu_krispi.png`). Hasil akhir diseleksi: 20 terbaik yang paling
mirip tipologi foto aslinya dipertahankan draft, sisanya ke status `ragu`.

FORMULA PROMPT BARU (riset BFL FLUX.2 prompting guide + deAPI Klein guide,
31 Des 2026) — beda dari batch lama:
  1. SUBJEK DI DEPAN: kalimat subjek-material jadi kalimat pertama
     (FLUX Klein/Qwen3 paling memperhatikan kata awal), BUKAN prefix gaya.
  2. Prosa natural berlapis (foreground/midground/background), bukan
     tag-list koma. Target ~100-130 kata.
  3. Material spesifik bernama ("exposed red clay brick with grey cement
     mortar", "blue corrugated galvanized panels") + hex color terikat
     objek ("roof panels in weathered blue #5E93B8").
  4. Kamera ala fotografer: "straight-on front elevation at eye level,
     slight 15-degree side angle, 35mm lens, deep focus f/8".
  5. Frasa positif untuk ketiadaan: "completely empty and unoccupied",
     "blank solid-color signboard panels with clean unlettered surfaces".
  6. Istilah asli Indonesia (gerobak bakso, warung, angkringan) — encoder
     Qwen3 multibahasa memahaminya dan memberi keaslian budaya.
  7. Ground strip kosong di bawah (aturan BGbank terbukti), 1 pintu
     single-panel utuh tak terhalangi untuk rumah, halaman terbuka tanpa
     pagar/gate di depan, flat overcast (FLAT_TIMES terbukti).
Label gaya 2D tetap dari anchor REFERENSI (STYLE_REAL), tapi ditaruh
SETELAH subjek.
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
from sample_v4_mass import ANCH_OUT, FLAT_TIMES, NO_PEOPLE, upscale_batch_v4  # noqa: E402
import worker_generate as wg  # noqa: E402

STYLE_REAL = (
    "Same exact 2D background art style, linework and color harmony as the "
    "reference image; layout and materials follow the real subject above. "
)
CAMERA_TAIL = (
    "Camera: straight-on front elevation at eye level, slight 15-degree side "
    "angle, 35mm lens, deep focus, sharp detail throughout, medium-tight framing. "
    "Empty ground strip across bottom ~25%, main subject large in the midground, "
    "tropical trees and pale cloudy sky behind. Completely empty and unoccupied "
    "scene; every signboard is a blank solid-color panel, clean and unlettered. "
)


def make_prompt(subject, tl):
    return (
        f"{subject} {CAMERA_TAIL}{FLAT_TIMES[tl]}. {STYLE_REAL}{NO_PEOPLE} "
        f"NO readable text anywhere, NO logos, NO watermarks."
    )


DOOR_OK = "Exactly one single-panel wooden entry door fully visible and unobstructed on the front wall. "
OPEN_YARD = ""

# (tag, category, real_ref_pool_file, subject_sentence)
SPECS = [
    # ---------------- RUMAH (14) ----------------
    ("rumah_atap_seng_biru_teras", "perumahan", "candidates2/cat_houses_1.jpg",
     "A modest single-story Indonesian village house with warm white plastered walls (#EDE6D6) and a steep gable roof of weathered blue corrugated galvanized panels (#5E93B8) with peach-orange trim boards, a tiny front terrace porch on two turned columns with patterned tile steps, tall coconut palms and leafy trees behind the house, and a simple open dirt yard in front. " + DOOR_OK + OPEN_YARD),
    ("rumah_seng_sage_teras", "perumahan", "candidates2/cat_houses_1.jpg",
     "A modest single-story Indonesian small-town house with pale sage-green plastered walls (#B9C4A8) and a steep gable roof of dull corrugated galvanized panels, a tiny front terrace porch on two square columns with a low tiled step, banana plants beside the wall, and a simple open packed-earth yard in front. " + DOOR_OK + OPEN_YARD),
    ("rumah_genteng_krem_teras", "perumahan", "candidates2/cat_houses_1.jpg",
     "A modest single-story Indonesian village house with warm cream plastered walls (#EFE3C8) and a steep gable roof of overlapping terracotta clay tiles, a tiny front terrace porch on two turned columns with a low tiled step, mango tree shade behind the house, and a simple open grass-and-earth yard in front. " + DOOR_OK + OPEN_YARD),
    ("rumah_bata_belum_diplester", "perumahan", "candidates2/cat_houses_3.jpg",
     "A humble Indonesian brick house still under construction with exposed red clay brick walls and grey cement mortar, raw concrete frame columns and beams, a finished greenish corrugated metal roof already mounted, empty window openings with simple brown frames, rough wooden ladders leaning against the front wall, and a weedy grass yard with a small stack of spare bricks in front. "),
    ("rumah_kayu_tua_tangga_batu", "perumahan", "candidates1/rumah_kayu_1.jpg",
     "An old weathered Indonesian wooden plank house in dim grey-brown teak boards with a steep mossy clay-tile roof, a raised stone-and-concrete entrance staircase at the front corner, dense tropical shrubs and flowering plants crowding the front wall, and a narrow worn earth path in front. " + DOOR_OK),
    ("rumah_papan_jati_sederhana", "perumahan", "candidates1/rumah_kayu_2.jpg",
     "A modest dark-teak plank Indonesian house scaled small and humble, vertical wooden panel walls with one carved window frame, a wide low tiered clay-tile roof, a simple tiled front terrace step, and a flat manicured low hedge strip across the front yard. " + DOOR_OK),
    ("rumah_limasan_putih_hijau", "perumahan", "candidates1/rumah_limasan_1.jpg",
     "A modest Indonesian limasan house with clean white plastered walls and green-painted window shutters and door trim, a wide hipped clay-tile roof with green fascia boards, a long low front wall wing extending to the left, and a broad open packed-earth yard in front with one leafy tree at the corner. " + DOOR_OK + OPEN_YARD),
    ("rumah_gadang_kecil_kota", "perumahan", "candidates2/cat_houses_5.jpg",
     "A small modern Indonesian house in a West Sumatran town with cream plastered walls and three upswept horn-shaped gable peaks (gonjong) along its tiled roof ridge, pointed decorative finials, dark window frames in a row across the front facade, and leafy trees rising behind it. " + DOOR_OK),
    ("rumah_panggung_genting_tinggi", "perumahan", "candidates2/ov_rumah_3.jpg",
     "A single tall Indonesian stilt house of dark weathered vertical wooden planks on strong timber stilts, an extremely steep gable roof, a central open doorway at the raised floor reached by one steep wooden ladder in the middle, a small wooden balcony rail at the door, and flat green grassland stretching in front with tall casuarina trees behind. "),
    ("rumah_panggung_jerami_bambu", "perumahan", "candidates1/rumah_bambu_1.jpg",
     "A simple Indonesian stilt hut of woven bamboo walls under a huge low thatch roof of dried alang-alang grass hanging almost to the ground, short wooden stilts, one dark open doorway in the front wall, and a bare beaten-earth clearing with palm trees behind. "),
    ("deret_rumah_kampung_sederhana", "perumahan", "candidates2/cat_houses_2.jpg",
     "A front-facing row of three modest Indonesian village houses with varied faded pastel plastered walls in cream, pale blue and peach, mixed clay-tile and corrugated roofs at slightly different heights, small front terraces, and a wide flat green field in front of the row. " + DOOR_OK),
    ("rumah_papan_atap_seng_karat", "perumahan", "candidates1/rumah_limasan_4.jpg",
     "A humble Indonesian wooden plank house with weathered grey-brown boards, a rusty corrugated zinc roof patched in two tones, a small raised front porch with wooden steps, banana plants and a papaya tree beside the walls, and a worn dirt yard in front. " + DOOR_OK + OPEN_YARD),
    ("balai_bambu_panggung_terbuka", "perumahan", "candidates2/ov_rumah_1.jpg",
     "A long open Indonesian bamboo stilt pavilion with a high thatched hip roof, rows of slender bamboo posts holding the raised wooden floor, an open shaded interior visible from the front, one long wooden rice trough resting on the pavilion floor, and packed earth with tropical greenery in front. "),
    ("rumah_gang_kampung_kota", "perumahan", "candidates2/cat_houses_2.jpg",
     "A narrow two-level Indonesian kampung-city house squeezed between neighbors on a small-town lane, faded turquoise plastered walls, a simple clay-tile gable roof, a tiny shop-like open frontage at ground level with a rolled blank canvas awning, tangled overhead power cables above, and a narrow paved lane strip in front. " + DOOR_OK),
    # ---------------- USAHA / GEROBAK (18) ----------------
    ("gerobak_bakso_dorong_kaca", "warung", "candidates2/cart_bakso_1.jpg",
     "A classic Indonesian bakso pushcart (gerobak bakso) with a wooden box body, a slanted glass display case at the front filled with trays of meatballs and noodles, a big lidded aluminum soup pot and a stack of white bowls on the counter, a flat canopy roof on four posts with a completely blank green signboard panel, two large spoked wheels and side push handles, parked on an empty paved roadside. "),
    ("gerobak_bakso_motor_blank", "warung", "candidates2/cart_bakso_2.jpg",
     "An Indonesian motorcycle bakso cart seen straight from the front: the plain red motorbike nose in front, behind it a tall wooden cart box with a glass shelf of bowls and crackers, a big aluminum soup pot, and a wide blank green-and-brown signboard panel with completely clean unlettered surfaces, standing on a quiet paved town roadside with leafy trees behind. "),
    ("gerobak_batagor_kayu_kaca", "warung", "candidates2/cart_bakso_3.jpg",
     "An Indonesian batagor cart of reddish-brown varnished wood with a tall glass display cabinet, a flat overhanging roof slab, one giant wok of golden fried dumplings with a wire strainer resting on the front counter, stacked serving plates inside the glass, and one large spoked bicycle wheel visible at the lower front, parked on empty clean asphalt. "),
    ("gerobak_sate_arang_berderet", "warung", "candidates2/cart_bakso_4.jpg",
     "An Indonesian sate pushcart (gerobak sate) with a long wooden body, a long charcoal grill trough across the front counter laid with rows of skewered meat, bundles of raw satay skewers hanging from the canopy rail, a deep peanut-sauce pot, folded banana-leaf bases stacked beside, a flat striped canvas canopy with a blank solid-color banner panel, and two large spoked wheels on an empty roadside. "),
    ("angkringan_gerobak_keterangan", "warung", "candidates2/ov_angkringan_1.jpg",
     "A low long Indonesian angkringan food cart of dark weathered wood, a big black kettle steaming on a tiny charcoal stove at one end, a neat row of glass jars with colorful snacks under a glass case, hanging unlit bulb strings above the counter, a blank wooden signboard panel, simple low wooden stools folded and stacked aside, on an empty quiet village street. "),
    ("gerobak_kopi_sachet_dan_ketel", "warung", "candidates2/ov_angkringan_2.jpg",
     "An Indonesian street coffee cart (gerobak kopi) with a sturdy wooden box body, one big polished kettle on a small stove, neat rows of small colorful instant-coffee sachets pinned on a front display board as tiny blank color rectangles, stacked plastic cups, a flat canopy with a completely blank signboard panel, and two wheels resting on an empty paved roadside. "),
    ("gerobak_gorengan_kaca_wajan", "warung", "candidates2/stall_market_4.jpg",
     "An Indonesian gorengan fried-snack cart with a wooden frame and a wide glass display front showing stacked trays of golden fried fritters and tofu puffs, a black wok with oil on the side counter, plastic tongs resting on the trays, a striped canvas canopy on poles, a completely blank signboard panel, and two wheels on a quiet empty street. "),
    ("gerobak_martabak_griddle_besar", "warung", "candidates2/cart_bakso_3.jpg",
     "A wide low Indonesian martabak night-cart adapted for daytime, a broad rectangular wooden counter body, one huge round flat black griddle pan in the center of the counter with a metal batter jug beside it, a neat stack of folded thin crepes on a tray, a high flat canopy on four posts with a blank solid-color signboard, and two large wheels on an empty paved roadside. "),
    ("gerobak_es_kelapa_muda", "warung", "candidates2/cart_bakso_1.jpg",
     "An Indonesian young-coconut ice cart (gerobak es kelapa) with a wooden box body, a big neat pyramid pile of fresh green coconuts on the front counter, a glass-front ice chest beside them, a tall stack of drinking cups, a flat canopy roof with a completely blank light-blue signboard panel, and two spoked wheels on an empty roadside under leafy trees. "),
    ("warung_kelontong_teras_rumah", "warung", "candidates2/ov_angkringan_2.jpg",
     "A small Indonesian grocery stall (warung kelontong) built into a humble house front terrace, a long wooden counter shelf packed with rows of packaged goods shown as neat blank-labeled colorful boxes and jars, a striped canvas awning stretched over the counter, woven baskets and a wooden crate at the side, and a narrow packed-earth path in front of the terrace. "),
    ("bengkel_motor_kecil_seng", "warung", "candidates2/bengkel_motor_1.jpg",
     "A tiny Indonesian motorcycle repair shed (bengkel motor) open at the front, a rusty corrugated metal roof on wooden posts, a long scarred workbench with hand tools laid in a row, a neat stack of three black tires in one corner, a blank pegboard wall behind the bench, oil cans on a shelf, and a bare concrete forecourt in front. "),
    ("ruko_kecil_dua_lantai_blank", "ruko", "candidates2/cat_houses_2.jpg",
     "A narrow two-story Indonesian small-town shophouse (ruko) with a flat front facade, cream plastered walls, a wide completely blank signboard panel across the top floor, one dark window with bars on the upper floor, a ground-floor shop opening with simple shelves of blank boxes inside and a half-raised plain rolling shutter, and a narrow empty paved sidewalk in front. "),
    ("lapak_ikan_meja_panjang", "warung", "candidates2/stall_market_3.jpg",
     "An Indonesian roadside fish market stall with one long wooden table covered in neat rows of fresh silvery fish laid on crushed ice, colorful plastic baskets at both ends, one large beach umbrella shading the table, buckets of seawater underneath, and a quiet paved village road behind. "),
    ("lapak_pasar_payung_warna", "warung", "candidates2/cat_markets_4.jpg",
     "A front-facing row of Indonesian traditional market stalls under big colorful beach umbrellas in red, yellow, green and blue, wooden tables heaped with piles of vegetables and fruits in woven baskets, blank canvas awnings, and a clean empty dirt market lane across the foreground. "),
    ("lapak_sayur_terpal_warna", "warung", "candidates2/cat_markets_3.jpg",
     "A single Indonesian vegetable market stall (lapak sayur) with a weathered wooden counter, a faded patchwork tarpaulin canopy in orange and blue stretched on poles, woven baskets overflowing with cabbage, carrots and leafy greens, hanging bundles of herbs, and dusty packed earth in front. "),
    ("gerobak_tahu_krispi_props", "warung", "PROPS/gerobak_tahu_krispi.png",
     "An Indonesian crispy-tofu pushcart exactly in the boxy style of a real street cart: a rectangular light-wood panel body, a flat blue roof slab overhanging on white corner posts, one wide blank white signboard panel across the middle front with a completely clean unlettered surface, a wooden push handle sticking out of the right side, one black support leg at the front corner, standing on an empty paved roadside. "),
    ("gerobak_molenmini_props", "warung", "PROPS/gerobak_molenmini.png",
     "An Indonesian mini-molen snack pushcart exactly in the boxy style of a real street cart: a rectangular grey-blue aluminium panel body, a flat blue roof slab overhanging on white corner posts, one wide blank white signboard panel across the middle front with a completely clean unlettered surface, a wooden push handle sticking out of the right side, and a small black support leg, standing on an empty paved roadside. "),
    ("gerobak_ayam_geprek_props", "warung", "PROPS/GEROBAK AYAM GEPREK.png",
     "A richly detailed Indonesian fried-chicken cart (gerobak ayam geprek) in three-quarter front view: a wooden plank body on two large spoked wheels, a pointed pyramid canopy of red and yellow striped canvas, a completely blank wide banner panel under the canopy edge, a glass display case heaped with golden fried chicken pieces, a mound of white rice in a tray, hanging chili strings and cooking utensils on the front panel, and a side crate of bottled drinks, parked on an empty paved roadside. "),
]
assert len(SPECS) == 32, len(SPECS)
WAVE_SIZE = 8


def build_jobs(seed_base=6600000):
    jobs = []
    times = ["pagi", "siang", "sore"]
    for i, (tag, cat, real_ref, subject) in enumerate(SPECS, start=1):
        tl = times[(i - 1) % 3]
        jobs.append({
            "wave": (i - 1) // WAVE_SIZE + 1, "index": i, "tag": tag,
            "anchor": ANCH_OUT[(i - 1) % len(ANCH_OUT)],
            "category": cat, "time": tl, "kind": "normal",
            "w": 1280, "h": 720, "seed": seed_base + i * 149,
            "real_ref": real_ref,
            "prompt": make_prompt(subject, tl),
        })
    return jobs


def parse_args():
    ap = argparse.ArgumentParser(description="BGbank real-world conversion: 32 percobaan, seleksi 20 terbaik.")
    ap.add_argument("--refs-dir", default="/content/BGbank/REFERENSI")
    ap.add_argument("--comfy-dir", default="/content/ComfyUI")
    ap.add_argument("--comfy-url", default="http://127.0.0.1:8188")
    ap.add_argument("--workdir", default="/content/bgbank_realworld_work")
    ap.add_argument("--batch-name", default="")
    ap.add_argument("--waves", default="1,2,3,4")
    ap.add_argument("--seed-base", type=int, default=6600000)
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
    batch_name = wg.slugify(args.batch_name or "realworld_" + datetime.now().strftime("%Y%m%d_%H%M%S"))

    if args.dry_run:
        from collections import Counter
        print(json.dumps({
            "dry_run": True, "batch_name": batch_name, "total": len(selected),
            "by_wave": dict(Counter(j["wave"] for j in selected)),
            "by_category": dict(Counter(j["category"] for j in selected)),
            "unique_anchors": sorted({j["anchor"] for j in selected}),
            "sample_prompt": selected[0]["prompt"] if selected else "",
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
                        "lighting": "flat_overcast", "formula": "realworld_v6_subject_first",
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
