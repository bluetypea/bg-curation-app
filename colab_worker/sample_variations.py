#!/usr/bin/env python3
"""
sample_variations.py — variasi SIANG dari gaya REFERENSI (batch 2).

Feedback user batch sebelumnya:
  - semua view harus dari DEPAN lurus atau sedikit menyamping saja,
    JANGAN diagonal/miring parah
  - rumah/pagar tidak boleh menghalangi / menutupi pintu — lebih baik
    TANPA pagar sama sekali
  - hasil siang terang (bukan malam), buat agak banyak, prompt divariasi

Batch ini: 14 scene baru (10 eksterior front-facing tanpa pagar,
4 interior straight-on), waktu pagi/siang/sore terang, komposisi &
elemen berbeda-beda. Gambar REFERENSI hanya dipakai sebagai style
anchor (FLUX.1 Kontext, guidance 3.5, 24 steps).
"""
import argparse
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

import worker_generate as wg  # noqa: E402
from sample_refs_flux import FluxClient, build_flux_workflow, build_kontext_workflow  # noqa: E402
from setup_kontext import server_alive, start_server  # noqa: E402

STYLE_WATERCOLOR = (
    "soft painterly watercolor Indonesian background illustration, muted "
    "natural colors, gentle hand-painted shading, soft thin outlines"
)
STYLE_WEBTOON = (
    "flat 2D semi-realistic webtoon background illustration, soft thin "
    "dark-brown ink outlines, muted natural warm-neutral colors, gentle "
    "cel shading"
)

AWC = "BARU2susi_env_JALAN_GANG_RUMAH_PAK_SLAMET.jpg"          # watercolor gang
AAC = "AGEN1sahabatmukadua_env_JALAN_KAMPUNG_CERAH_PANORAMA.jpg"  # watercolor cerah
AKM = "KAMAR (3).jpg"                                            # webtoon interior
ART = "RUANG_TAMU (2).jpg"                                       # webtoon interior

# (anchor, gaya, eksterior?, kategori, label waktu, scene, keterangan waktu)
SCENES = [
    (AWC, STYLE_WATERCOLOR, True, "kampung", "pagi",
     "a single modest Indonesian house facade facing straight toward the "
     "camera, clay tile roof, cream plaster wall, centered wooden door "
     "fully visible with a clear unobstructed stone walkway leading to it, "
     "small porch with two pillars, potted plants beside the porch (not in "
     "front of the door), windows with curtains on both sides",
     "soft fresh morning light, bright and airy daytime"),
    (AWC, STYLE_WATERCOLOR, True, "kampung", "siang",
     "straight-on front view of two different kampung houses side by side, "
     "one with sage-green walls and one with warm cream walls, both with "
     "terracotta tile roofs, both wooden doors fully visible and "
     "unobstructed, small garden shrubs only at the far left and right edges",
     "bright tropical midday daylight, vivid natural colors"),
    (AAC, STYLE_WATERCOLOR, True, "perumahan", "pagi",
     "straight-on front view of one neat Indonesian suburban house, red "
     "tile roof, pale yellow wall, door in the center with a clear stone "
     "path leading straight to it, trimmed lawn, flowering shrubs at both "
     "far corners, one big shade tree at the far right edge of the frame "
     "not blocking the house",
     "fresh bright morning daylight, clear blue sky with soft white clouds"),
    (AAC, STYLE_WATERCOLOR, True, "perumahan", "siang",
     "front view of an Indonesian house with a small covered front terrace, "
     "camera only slightly to the left (about 15 degrees), hanging plants "
     "at the terrace corners far from the door, the wooden door fully "
     "visible under the terrace roof, windows with light curtains, empty "
     "tiled terrace floor",
     "bright midday tropical sunlight, cheerful daytime mood"),
    (AWC, STYLE_WATERCOLOR, True, "jalan", "pagi",
     "camera facing straight down the end of a narrow kampung alley toward "
     "a house facade at the end, its wooden door centered in the distance "
     "and clearly visible, house walls framing the left and right edges of "
     "the frame, overhead power lines above, empty paved alley floor in the "
     "foreground",
     "soft morning light, calm bright daytime atmosphere"),
    (AAC, STYLE_WATERCOLOR, True, "perumahan", "sore",
     "straight-on front facade of a white Indonesian house with brown "
     "wooden window shutters, door on the right side fully visible and "
     "unobstructed, narrow garden beds with green plants along the base of "
     "the wall, a banana tree at the far left edge of the frame",
     "warm golden afternoon sunlight, still bright daytime, peach-amber sky"),
    (AWC, STYLE_WATERCOLOR, True, "ruko", "siang",
     "straight-on front view of a small Indonesian shop-house ground floor: "
     "a closed metal roller shutter on the left and an open wooden doorway "
     "clearly visible on the right, a plain blank signboard above without "
     "any text, a simple awning, empty sidewalk in the foreground, second "
     "floor windows above",
     "bright midday daylight, clean and quiet commercial street"),
    (AAC, STYLE_WATERCOLOR, True, "perumahan", "siang",
     "symmetrical straight-on front view of an Indonesian house with a "
     "small front terrace, a clothesline with plain laundry hanging on the "
     "far left side (never in front of the door), potted plants at the "
     "terrace corners, the centered door fully unobstructed",
     "bright tropical midday sunlight, vivid daytime colors"),
    (AWC, STYLE_WATERCOLOR, True, "kampung", "pagi",
     "straight-on front view of a simple village house with a mixed zinc-"
     "and-tile roof, exposed brick lower wall, centered wooden door fully "
     "visible with a clear dirt-and-stone path to it, a simple wooden bench "
     "against the wall far to the right of the door, tropical shrubs only "
     "at the frame edges",
     "soft overcast bright morning light, evenly lit, no harsh shadows"),
    (AAC, STYLE_WATERCOLOR, True, "perumahan", "sore",
     "straight-on facade view of a modern minimalist Indonesian house, "
     "large wooden door right of center fully unobstructed, dark stone-"
     "clad wall section on the left, flat tiled roof accent, small manicured "
     "garden with a clear walkway to the door",
     "warm late-afternoon sunlight, bright and calm daytime"),
    (AKM, STYLE_WEBTOON, False, "kamar", "siang",
     "a simple Indonesian bedroom interior in straight-on back-wall view: "
     "single bed on the right side with a teal blanket, wooden door on the "
     "left background wall fully visible and closed, small window with "
     "daylight curtains in the center, small wall calendar, empty tiled "
     "floor foreground",
     "bright daytime sunlight through the window, evenly lit"),
    (AKM, STYLE_WEBTOON, False, "kamar", "pagi",
     "a simple Indonesian bedroom interior facing the back wall straight-on: "
     "single bed on the left, tall wooden wardrobe on the right wall, "
     "wooden door in the center-right background fully visible, bright "
     "window with curtains on the left background wall, plain cream walls, "
     "empty tiled floor foreground",
     "soft fresh morning daylight, calm and bright"),
    (ART, STYLE_WEBTOON, False, "ruang_tamu", "siang",
     "a modest Indonesian living room in straight-on back-wall view: simple "
     "sofa against the center background wall below a framed picture, small "
     "television on a low wooden cabinet to the right of the sofa, wooden "
     "door fully visible on the right background wall, empty tiled floor "
     "foreground",
     "bright soft daytime light, evenly readable, warm neutral colors"),
    (ART, STYLE_WEBTOON, False, "ruang_tamu", "sore",
     "a modest Indonesian living room facing straight toward the back wall: "
     "a small dining table with four chairs against the right background "
     "wall, wooden door fully visible on the left background wall, window "
     "with curtains on the right wall letting in daylight, a small shelf "
     "with books, empty tiled floor foreground",
     "warm late-afternoon daylight, still bright and clearly readable"),
]

EXTERIOR_RULES = (
    "Camera: straight-on front view at eye level facing the house facade "
    "directly, at most a very slight side angle of about 15 degrees — NO "
    "diagonal view, NO steep perspective, NO tilted camera. The main door "
    "is fully visible and completely unobstructed, with a clear empty "
    "walkway leading to it. Absolutely NO fence, NO gate, and NO enclosing "
    "wall between the camera and the house."
)
INTERIOR_RULES = (
    "Camera: straight-on view facing the back wall at eye level, NO "
    "diagonal view and NO tilted camera. Every door in the room is fully "
    "visible and completely unobstructed, with empty tiled floor in the "
    "foreground."
)


def compose_prompt(style, exterior, scene, time_desc):
    rules = EXTERIOR_RULES if exterior else INTERIOR_RULES
    return (
        f"Using the reference image only as a style reference — {style}. "
        f"Create a COMPLETELY NEW background scene with a different "
        f"composition and arrangement of objects; do not copy the reference "
        f"image's composition. New scene: {scene}. {time_desc}. {rules} "
        f"Wide 16:9 framing. No people, no characters, no text, no watermarks."
    )


def parse_args():
    ap = argparse.ArgumentParser(description="Variasi siang front-facing tanpa pagar (Kontext).")
    ap.add_argument("--refs-dir", default="/content/BGbank/REFERENSI")
    ap.add_argument("--comfy-dir", default="/content/ComfyUI")
    ap.add_argument("--comfy-url", default="")
    ap.add_argument("--workdir", default="/content/bgbank_variasi2_work")
    ap.add_argument("--batch-name", default="")
    ap.add_argument("--seed-start", type=int, default=8812026)
    ap.add_argument("--steps", type=int, default=20, help="Khusus engine kontext (klein selalu 4 distilled).")
    ap.add_argument("--guidance", type=float, default=3.5, help="Khusus engine kontext.")
    ap.add_argument("--engine", choices=["klein", "kontext"], default="klein",
                    help="klein = FLUX.2 klein 4B 4 steps resep lokal playbook (default, cepat); "
                         "kontext = FLUX.1 Kontext dev 12B 20 steps (lambat di T4).")
    ap.add_argument("--megapixels", type=float, default=0.92, help="Khusus engine klein.")
    ap.add_argument("--no-upload", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    # parse_known_args: colab exec menyisipkan arg kernel (-f kernel.json)
    return ap.parse_known_args()[0]


def main():
    args = parse_args()
    refs_dir = Path(args.refs_dir)
    batch_name = wg.slugify(
        args.batch_name or "variasi2_" + datetime.now().strftime("%Y%m%d_%H%M%S"))
    comfy_url = args.comfy_url or wg.env("COMFYUI_URL", "http://127.0.0.1:8188")

    # Engine boleh dioverride lewat env BG_ENGINE (colab exec --env):
    # GPU premium -> kontext (cepat di sana), T4 -> klein (cepat di sana).
    args.engine = wg.env("BG_ENGINE", args.engine)

    def make_workflow(prompt, anchor, seed):
        if args.engine == "kontext":
            return build_kontext_workflow(
                prompt=prompt, ref_image_name=anchor, seed=seed,
                steps=args.steps, guidance=args.guidance,
                filename_prefix=batch_name)
        return build_flux_workflow(
            prompt=prompt, ref_image_name=anchor, seed=seed,
            megapixels=args.megapixels, filename_prefix=batch_name)

    model_label = ("flux1-dev-kontext_fp8_scaled.safetensors" if args.engine == "kontext"
                   else "flux-2-klein-4b-Q8_0.gguf")

    planned = []
    for i, (anchor, style, exterior, category, variant, scene, time_desc) in enumerate(SCENES):
        seed = args.seed_start + i * 101
        prompt = compose_prompt(style, exterior, scene, time_desc)
        filename = f"{batch_name}_{category}_{variant}_{seed}.webp"
        planned.append({
            "anchor": anchor, "category": category, "variant": variant,
            "seed": seed, "output": filename, "prompt": prompt,
            "model_name": model_label,
            "workflow": make_workflow(prompt, anchor, seed),
        })

    if args.dry_run:
        print(json.dumps({
            "dry_run": True, "batch_name": batch_name, "jobs": [
                {k: v for k, v in p.items() if k != "workflow"} for p in planned],
        }, ensure_ascii=False, indent=2))
        print("[dry-run] tidak ada network, tidak ada upload.", file=sys.stderr)
        return

    wg.load_env_file()
    workdir = Path(args.workdir)
    out4k = workdir / "4k"
    thumbs = workdir / "thumbs"
    out4k.mkdir(parents=True, exist_ok=True)
    thumbs.mkdir(parents=True, exist_ok=True)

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
        print("[server] ComfyUI belum aktif — menjalankan via setup_kontext...", flush=True)
        start_server(Path(args.comfy_dir), comfy_url)
    comfy = FluxClient(comfy_url)
    if not comfy.is_alive():
        raise SystemExit("ERROR: ComfyUI tidak menjawab. Jalankan dulu setup_kontext.py di Colab.")

    uploader = None
    if not args.no_upload:
        missing = [k for k in ("HF_TOKEN", "HF_USERNAME", "SUPABASE_URL",
                               "SUPABASE_SERVICE_ROLE_KEY") if not env_values.get(k)]
        if missing:
            raise SystemExit("ERROR: env belum lengkap: " + ", ".join(missing))
        uploader = wg.BatchUploader(env_values=env_values,
                                    upload_every=max(1, len(planned)), workdir=workdir)
        uploader.start()

    print(f"[start] batch={batch_name} jobs={len(planned)} engine={args.engine} "
          f"model={model_label} steps={args.steps if args.engine == 'kontext' else 4}", flush=True)
    ok = failed = 0
    for idx, job in enumerate(planned):
        ref_path = refs_dir / job["anchor"]
        if not ref_path.is_file():
            failed += 1
            print(f"[{idx+1}/{len(planned)}] SKIP anchor tidak ada: {ref_path}", flush=True)
            continue
        try:
            uploaded_name = comfy.upload_ref_image(ref_path)
            job["workflow"]["20"]["inputs"]["image"] = uploaded_name
            prompt_id = comfy.queue(job["workflow"])
            png_bytes = comfy.wait_and_download(prompt_id)
        except Exception as exc:
            failed += 1
            print(f"[{idx+1}/{len(planned)}] GAGAL {job['anchor']}: {exc}", flush=True)
            continue

        file_4k = out4k / job["output"]
        file_thumb = thumbs / job["output"]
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
                "notes": (f"Variasi {job['variant'].upper()} front-facing TANPA pagar dari gaya "
                          f"REFERENSI {job['anchor']} — pintu harus terlihat jelas tidak terhalang."),
                "prompt": job["prompt"],
                "negative_prompt": None,
                "seed": job["seed"],
                "model_name": job["model_name"],
                "ref_image": job["anchor"],
                "workflow_json": job["workflow"],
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


if __name__ == "__main__":
    main()
