#!/usr/bin/env python3
"""
sample_batch3.py — batch lanjutan dari komentar user (read_feedback).

Pelajaran komentar yang diterapkan di SEMUA prompt batch ini:
  - PINTU SELALU 1 DAUN: "exactly ONE single-panel door only (one door
    leaf — no double door, no multiple doors)"
  - KAMAR TANPA JENDELA: "NO window at all — windowless room"
    (pintu mengarah ke ruang tengah, bukan ke luar)
  - TV MENGHADAP SOFA: sofa membelakangi kamera di foreground,
    layar TV di dinding jauh jelas menghadap sofa
  - PERUMAHAN LUAS: framing lebar lega, tidak sempit/terpotong rapat
  - (dari batch sebelumnya) front-facing lurus, tanpa pagar, siang terang

Isi batch:
  A. 11 scene normal 16:9 (7 eksterior + 2 kamar + 2 ruang tamu)
  B. 10 panorama jalan panjang 32:9 dari 1 anchor
     (BARRU10_env_JALAN_RAYA_PANJANG_SIANG_PANO.jpg 2688x756):
     generate 2560x720 (1.92 MP, aspek dipertahankan), dipatch
     Seamless Tiling X-only bila node tersedia di ComfyUI versi ini
     (cek /object_info saat runtime; bila tidak ada, jalan tanpa patch),
     lalu output diperlebar ke 5120px (tinggi mengikuti aspek, ±1440).

Engine: klein 4 steps (resep lokal playbook) — sesi T4.
"""
import argparse
import io
import json
import sys
from datetime import datetime
from pathlib import Path

try:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
except NameError:
    pass
for _cand in ("/content/BGbank/colab_worker", "/content/bgbank_job/colab_worker"):
    if _cand not in sys.path:
        sys.path.insert(0, _cand)

import requests  # noqa: E402
import worker_generate as wg  # noqa: E402
from sample_refs_flux import FluxClient, build_flux_workflow  # noqa: E402
from setup_kontext import server_alive, start_server  # noqa: E402

AWC = "BARU2susi_env_JALAN_GANG_RUMAH_PAK_SLAMET.jpg"
AAC = "AGEN1sahabatmukadua_env_JALAN_KAMPUNG_CERAH_PANORAMA.jpg"
AKM = "KAMAR (3).jpg"
ART = "RUANG_TAMU (2).jpg"
PANO = "BARRU10_env_JALAN_RAYA_PANJANG_SIANG_PANO.jpg"

STYLE_WATERCOLOR = (
    "soft painterly watercolor Indonesian background illustration, muted "
    "natural colors, gentle hand-painted shading, soft thin outlines"
)
STYLE_WEBTOON = (
    "flat 2D semi-realistic webtoon background illustration, soft thin "
    "dark-brown ink outlines, muted natural warm-neutral colors, gentle "
    "cel shading"
)

DOOR_RULE = (
    "Exactly ONE single-panel door only (one door leaf — no double door, "
    "no multiple doors, no extra doorways). The door is fully visible and "
    "completely unobstructed with a clear empty walkway/floor leading to it."
)
FRONT_RULES = (
    "Camera: straight-on front view at eye level facing the house facade "
    "directly, at most a very slight side angle of about 15 degrees — NO "
    "diagonal view, NO steep perspective, NO tilted camera. Absolutely NO "
    "fence, NO gate, and NO enclosing wall between the camera and the house."
)
ROOM_RULES = (
    "Camera: straight-on view facing the back wall at eye level, NO "
    "diagonal view and NO tilted camera, empty tiled floor in the foreground."
)

# (anchor, gaya, kategori, label waktu, scene, keterangan waktu, aturan khusus)
NORMAL_SCENES = [
    (AAC, STYLE_WATERCOLOR, "perumahan", "pagi",
     "straight-on front view of ONE neat Indonesian suburban house in the "
     "center of a WIDE spacious composition with generous empty sky and "
     "yard around it (not a tight crop), pale yellow wall, red tile roof, "
     "stone path leading to the door, a big shade tree at the far right "
     "edge not blocking the house",
     "fresh bright morning daylight, clear blue sky with soft white clouds",
     FRONT_RULES),
    (AAC, STYLE_WATERCOLOR, "perumahan", "siang",
     "straight-on front view of a white Indonesian house with brown wooden "
     "window shutters in a wide spacious composition with generous empty "
     "space around the house, small garden beds along the wall base, "
     "banana tree at the far left edge",
     "bright tropical midday sunlight, vivid daytime colors", FRONT_RULES),
    (AWC, STYLE_WATERCOLOR, "kampung", "pagi",
     "a single modest Indonesian house facade facing straight toward the "
     "camera in a wide composition, clay tile roof, cream plaster wall, "
     "small porch with two pillars at the sides, potted plants beside the "
     "porch (not in front of the door), windows with curtains both sides",
     "soft fresh morning light, bright and airy daytime", FRONT_RULES),
    (AWC, STYLE_WATERCOLOR, "kampung", "siang",
     "straight-on front view of two different kampung houses side by side "
     "in a wide composition, one sage-green walls and one warm cream walls, "
     "terracotta tile roofs, EACH house has exactly one single-panel door, "
     "small garden shrubs only at the far left and right edges",
     "bright tropical midday daylight", FRONT_RULES),
    (AWC, STYLE_WATERCOLOR, "jalan", "pagi",
     "camera facing straight down the end of a narrow kampung alley toward "
     "a house facade at the end, its single wooden door centered in the "
     "distance and clearly visible, house walls framing the left and right "
     "edges, overhead power lines above, empty paved alley foreground",
     "soft morning light, calm bright daytime", FRONT_RULES),
    (AWC, STYLE_WATERCOLOR, "ruko", "siang",
     "straight-on front view of a small Indonesian shop-house ground floor: "
     "a closed metal roller shutter on the left and ONE single wooden door "
     "clearly visible on the right, plain blank signboard above without "
     "text, simple awning, empty sidewalk foreground, second-floor windows "
     "above",
     "bright midday daylight, clean quiet commercial street", FRONT_RULES),
    (AAC, STYLE_WATERCOLOR, "perumahan", "sore",
     "front facade view (only about 15 degrees from straight-on) of a modern "
     "minimalist Indonesian house in a wide spacious composition, large "
     "single wooden door right of center, dark stone-clad wall section on "
     "the left, flat tiled roof accent, small manicured garden, clear "
     "walkway",
     "warm late-afternoon sunlight, bright and calm daytime", FRONT_RULES),
    (AKM, STYLE_WEBTOON, "kamar", "siang",
     "a simple Indonesian bedroom interior in straight-on back-wall view: "
     "single bed on the right with teal blanket, wooden door on the left "
     "background wall fully visible, plain cream walls everywhere, small "
     "wall calendar, empty tiled floor foreground — the bedroom has NO "
     "window at all (windowless room, plain walls only, because the door "
     "leads to an inner room, not outside)",
     "soft even indoor lighting, clearly readable, calm daytime mood",
     ROOM_RULES),
    (AKM, STYLE_WEBTOON, "kamar", "pagi",
     "a simple Indonesian bedroom interior facing the back wall straight-on: "
     "single bed on the left, tall wooden wardrobe on the right wall, "
     "wooden door in the center-right background fully visible, plain "
     "walls — the bedroom has NO window at all (windowless room, plain "
     "walls only, because the door leads to an inner room, not outside)",
     "soft even indoor lighting, calm and bright", ROOM_RULES),
    (ART, STYLE_WEBTOON, "ruang_tamu", "siang",
     "a modest Indonesian living room: a simple sofa in the near foreground "
     "with its BACK toward the camera, facing a television on a low wooden "
     "cabinet against the far back wall — the TV screen clearly faces the "
     "sofa; the single wooden door fully visible on the right side of the "
     "far wall; framed picture on the left part of the far wall; empty "
     "tiled floor between sofa and TV",
     "bright soft daytime light, evenly readable, warm neutral colors",
     ROOM_RULES),
    (ART, STYLE_WEBTOON, "ruang_tamu", "sore",
     "a modest Indonesian living room: sofa with its back toward the camera "
     "in the near foreground facing a wall-mounted television on the far "
     "back wall — the TV screen clearly faces the sofa; a small dining "
     "table with chairs against the left background wall; the single wooden "
     "door fully visible on the right side of the far wall; empty tiled "
     "floor foreground",
     "warm late-afternoon indoor light, still bright and clearly readable",
     ROOM_RULES),
]

# Panorama: (label waktu, keterangan waktu, variasi ritme jalan)
PANO_VARIANTS = [
    ("pagi", "soft fresh morning light, pale blue sky with gentle clouds",
     "modest houses with varied pastel walls and terracotta roofs, banana "
     "trees and utility poles rhythmically spaced"),
    ("siang", "bright tropical midday sunlight, vivid blue sky, puffy white clouds",
     "houses with red tile roofs, flowering bougainvillea splashes, "
     "poles with sagging cables"),
    ("sore", "warm golden afternoon sunlight, amber sky glow, long soft shadows",
     "houses with warm cream walls, frangipani trees, kampung rooftops in "
     "depth layers"),
    ("pagi", "soft overcast bright morning, even light, no harsh shadows",
     "simple village houses with mixed zinc and tile roofs, green tropical "
     "shrubs between houses"),
    ("siang", "clear bright midday, deep blue sky, crisp air",
     "neat suburban houses with small front gardens, young shade trees in "
     "a regular rhythm, street lamps along the road"),
    ("pagi", "gentle early sunlight, fresh air, light mist in the far distance",
     "kampung houses close to the road, brick fences interrupting the "
     "rhythm (fences low and broken, never covering doors), laundry lines"),
    ("sore", "warm late-afternoon sun, peach-colored sky, cozy neighborhood mood",
     "houses with varied roof heights, a small warung silhouette among "
     "houses, big tropical trees"),
    ("siang", "bright midday tropical sun, high contrast but readable shadows",
     "two-story houses mixed with single-story homes, balconies absent, "
     "power lines rhythm"),
    ("pagi", "clear morning after rain, wet-looking road sheen, fresh greens",
     "modest painted houses in soft blue and cream tones, banana groves "
     "between houses"),
    ("sore", "golden hour, warm amber light washing across rooftops",
     "long row of kampung homes receding left to right, corrugated zinc "
     "roofs glinting, palm trees"),
]


def make_pano_workflow(prompt, seed, filename_prefix, tiling):
    """Workflow klein + Seamless Tiling X-only (bila node tersedia)."""
    wf = build_flux_workflow(
        prompt=prompt, ref_image_name=PANO, seed=seed, megapixels=1.40,
        filename_prefix=filename_prefix)
    tuned = bool(tiling.get("model"))
    if tiling.get("model"):
        wf["30"] = {"class_type": tiling["model"],
                    "inputs": {"model": ["1", 0], "tile_x": True, "tile_y": False}}
        wf["13"]["inputs"]["model"] = ["30", 0]
    if tiling.get("vae"):
        wf["31"] = {"class_type": tiling["vae"],
                    "inputs": {"vae": ["3", 0], "tile_x": True, "tile_y": False}}
        wf["16"]["inputs"]["vae"] = ["31", 0]
        wf["22"]["inputs"]["vae"] = ["31", 0]
    return wf, tuned


def detect_seamless_nodes(comfy):
    """Cari kelas node Seamless Tiling di /object_info ComfyUI yang aktif."""
    try:
        r = comfy.http.get(comfy.base + "/object_info", timeout=60)
        r.raise_for_status()
        info = r.json()
    except Exception as exc:
        print(f"[pano] object_info tidak terbaca ({exc}) — lanjut tanpa tiling", flush=True)
        return {}
    found = {}
    for name in info:
        low = name.lower()
        if "seamless" in low and ("vae" in low):
            found.setdefault("vae", name)
        elif "seamless" in low:
            found.setdefault("model", name)
    print(f"[pano] node seamless terdeteksi: {found or 'tidak ada'}", flush=True)
    return found


def pano_postprocess(png_bytes, out_4k_path, out_thumb_path, target_w=5120):
    from PIL import Image, ImageFilter

    img = Image.open(io.BytesIO(png_bytes)).convert("RGB")
    w, h = img.size
    new_h = max(1, round(h * target_w / w))
    img = img.resize((target_w, new_h), Image.LANCZOS)
    out_4k_path = Path(out_4k_path)
    out_4k_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(out_4k_path), "WEBP", quality=95, method=4)
    thumb = img.resize((480, max(1, round(480 * new_h / target_w))), Image.LANCZOS)
    thumb = thumb.filter(ImageFilter.UnsharpMask(radius=2, percent=60, threshold=3))
    out_thumb_path = Path(out_thumb_path)
    out_thumb_path.parent.mkdir(parents=True, exist_ok=True)
    thumb.save(str(out_thumb_path), "WEBP", quality=75, method=4)


def parse_args():
    ap = argparse.ArgumentParser(description="Batch3: scene terkoreksi + panorama jalan panjang.")
    ap.add_argument("--refs-dir", default="/content/BGbank/REFERENSI")
    ap.add_argument("--comfy-dir", default="/content/ComfyUI")
    ap.add_argument("--comfy-url", default="")
    ap.add_argument("--workdir", default="/content/bgbank_batch3_work")
    ap.add_argument("--batch-name", default="")
    ap.add_argument("--seed-start", type=int, default=9912026)
    ap.add_argument("--upload-every", type=int, default=5,
                    help="Upload berkala tiap N gambar (aman bila koneksi putus di tengah).")
    ap.add_argument("--skip-pano", action="store_true")
    ap.add_argument("--skip-normal", action="store_true")
    ap.add_argument("--no-upload", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    return ap.parse_known_args()[0]


def main():
    args = parse_args()
    args.skip_pano = args.skip_pano or wg.env("SKIP_PANO") in ("1", "true", "True")
    args.skip_normal = args.skip_normal or wg.env("SKIP_NORMAL") in ("1", "true", "True")
    refs_dir = Path(args.refs_dir)
    batch_name = wg.slugify(
        args.batch_name or "batch3_" + datetime.now().strftime("%Y%m%d_%H%M%S"))
    comfy_url = args.comfy_url or wg.env("COMFYUI_URL", "http://127.0.0.1:8188")

    planned = []
    if not args.skip_normal:
        for i, (anchor, style, category, variant, scene, time_desc, rules) in enumerate(NORMAL_SCENES):
            seed = args.seed_start + i * 101
            prompt = compose(style, scene, time_desc, rules)
            planned.append({
                "kind": "normal", "anchor": anchor, "category": category,
                "variant": variant, "seed": seed,
                "output": f"{batch_name}_{category}_{variant}_{seed}.webp",
                "prompt": prompt,
            })
    if not args.skip_pano:
        for i, (variant, time_desc, rhythm) in enumerate(PANO_VARIANTS):
            seed = args.seed_start + 5000 + i * 101
            prompt = (
                f"Using the reference image only as a style reference — {STYLE_WATERCOLOR}. "
                f"Create a seamless ultra-wide horizontal panorama strip (32:9): a long "
                f"straight Indonesian road stretching across the entire width of the frame "
                f"from left edge to right edge, one continuous level horizon, {rhythm} "
                f"along the road, empty road foreground along the bottom, houses and trees "
                f"cut off naturally at both left and right edges so the strip repeats "
                f"seamlessly when tiled horizontally. {time_desc}. No people, no vehicles, "
                f"no text, no watermarks."
            )
            planned.append({
                "kind": "pano", "anchor": PANO, "category": "jalan_panjang",
                "variant": variant, "seed": seed,
                "output": f"{batch_name}_jalanpanjang_{variant}_{seed}.webp",
                "prompt": prompt,
            })

    if args.dry_run:
        print(json.dumps({
            "dry_run": True, "batch_name": batch_name, "jobs": [
                {k: v for k, v in p.items()} for p in planned],
        }, ensure_ascii=False, indent=2))
        print("[dry-run] tidak ada network, tidak ada upload.", file=sys.stderr)
        return

    wg.load_env_file()
    workdir = Path(args.workdir)
    (workdir / "4k").mkdir(parents=True, exist_ok=True)
    (workdir / "thumbs").mkdir(parents=True, exist_ok=True)

    env_values = {
        "HF_TOKEN": wg.env("HF_TOKEN"),
        "HF_USERNAME": wg.env("HF_USERNAME"),
        "SUPABASE_URL": wg.env("SUPABASE_URL"),
        "SUPABASE_SERVICE_ROLE_KEY": wg.env("SUPABASE_SERVICE_ROLE_KEY"),
        "SUPABASE_THUMB_BUCKET": wg.env("SUPABASE_THUMB_BUCKET", "thumbnails"),
    }
    env_values["HF_DRAFT_REPO"] = wg.env("HF_DRAFT_REPO") or (
        f"{env_values['HF_USERNAME']}/bg-drafts" if env_values["HF_USERNAME"] else "")

    if not server_alive(comfy_url):
        print("[server] ComfyUI belum aktif — menjalankan via setup_flux...", flush=True)
        from setup_kontext import start_server as _start_any
        _start_any(Path(args.comfy_dir), comfy_url)
    comfy = FluxClient(comfy_url)
    if not comfy.is_alive():
        raise SystemExit("ERROR: ComfyUI tidak menjawab. Jalankan setup_flux.py dulu.")

    tiling = detect_seamless_nodes(comfy) if any(p["kind"] == "pano" for p in planned) else {}

    uploader = None
    if not args.no_upload:
        missing = [k for k in ("HF_TOKEN", "HF_USERNAME", "SUPABASE_URL",
                               "SUPABASE_SERVICE_ROLE_KEY") if not env_values.get(k)]
        if missing:
            raise SystemExit("ERROR: env belum lengkap: " + ", ".join(missing))
        uploader = wg.BatchUploader(env_values=env_values,
                                    upload_every=max(1, args.upload_every), workdir=workdir)
        uploader.start()

    print(f"[start] batch={batch_name} jobs={len(planned)} engine=klein tiling={tiling}", flush=True)
    ok = failed = 0
    uploaded_cache = {}
    for idx, job in enumerate(planned):
        ref_path = refs_dir / job["anchor"]
        if not ref_path.is_file():
            failed += 1
            print(f"[{idx+1}/{len(planned)}] SKIP anchor tidak ada: {ref_path}", flush=True)
            continue
        if job["kind"] == "pano":
            workflow, tuned = make_pano_workflow(job["prompt"], job["seed"], batch_name, tiling)
        else:
            workflow = build_flux_workflow(
                prompt=job["prompt"], ref_image_name=job["anchor"], seed=job["seed"],
                filename_prefix=batch_name)
            tuned = False
        try:
            if job["anchor"] not in uploaded_cache:
                uploaded_cache[job["anchor"]] = comfy.upload_ref_image(ref_path)
            workflow["20"]["inputs"]["image"] = uploaded_cache[job["anchor"]]
            prompt_id = comfy.queue(workflow)
            png_bytes = comfy.wait_and_download(prompt_id)
        except Exception as exc:
            failed += 1
            print(f"[{idx+1}/{len(planned)}] GAGAL {job['output']}: {exc}", flush=True)
            continue

        file_4k = workdir / "4k" / job["output"]
        file_thumb = workdir / "thumbs" / job["output"]
        if job["kind"] == "pano":
            pano_postprocess(png_bytes, file_4k, file_thumb)
        else:
            wg.postprocess(png_bytes, file_4k, file_thumb)
        ok += 1
        print(f"[{idx+1}/{len(planned)}] OK {job['output']} "
              f"({file_4k.stat().st_size / 1024:.0f} KB)", flush=True)

        if uploader is not None:
            row = {
                "batch_name": batch_name,
                "category": job["category"],
                "status": "draft",
                "rating": None,
                "notes": None,  # khusus komentar user — script tidak mengisi
                "prompt": job["prompt"] + (" [seamless tiling X-only aktif]" if tuned else ""),
                "negative_prompt": None,
                "seed": job["seed"],
                "model_name": "flux-2-klein-4b-Q8_0.gguf",
                "ref_image": job["anchor"],
                "workflow_json": workflow,
                "hf_draft_path": f"{job['category']}/{batch_name}/{job['output']}",
                "hf_perm_path": None,
                "thumb_path": f"{job['category']}/{batch_name}/{job['output']}",
            }
            uploader.add({"row": row, "file_4k": str(file_4k),
                          "file_thumb": str(file_thumb)})

    if uploader is not None:
        print("[upload] menunggu background uploader selesai…", flush=True)
        uploader.finish()
    print(f"[selesai] batch={batch_name} berhasil={ok} gagal={failed}" +
          (f" terupload={uploader.done_count} gagal_upload={uploader.failed_count}"
           if uploader else " (no-upload)"), flush=True)


def compose(style, scene, time_desc, rules):
    return (
        f"Using the reference image only as a style reference — {style}. "
        f"Create a COMPLETELY NEW background scene with a different "
        f"composition and arrangement of objects; do not copy the reference "
        f"image's composition. New scene: {scene}. {time_desc}. {rules} "
        f"{DOOR_RULE} Wide 16:9 framing. No people, no characters, no text, "
        f"no watermarks."
    )


if __name__ == "__main__":
    main()
