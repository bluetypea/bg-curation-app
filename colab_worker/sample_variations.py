#!/usr/bin/env python3
"""
sample_variations.py — variasi SIANG baru dari gaya REFERENSI (bukan edit
pixel-identical, bukan malam).

Pelajaran dari batch sebelumnya: user menolak hasil yang terlalu mirip
referensi dan terlalu gelap (malam). Batch ini memakai gambar REFERENSI
hanya sebagai STYLE REFERENCE (gaya watercolor/webtoon Indonesia), lalu
prompt mendeskripsikan SCENE BARU dengan komposisi, sudut kamera, dan
layout yang berbeda — semuanya waktu siang/sore yang terang.

  1. gaya gang BARU2susi  -> gang kampung dari dalam gang (pagi)
  2. gaya gang BARU2susi  -> sudut warung + pos ronda (siang)
  3. gaya AGEN1 cerah     -> jalan perumahan diagonal (sore)
  4. gaya AGEN1 cerah     -> close-up satu rumah (pagi)
  5. gaya KAMAR webtoon   -> kamar layout terbalik (siang)
  6. gaya RUANG_TAMU      -> ruang tamu layout baru (siang)

Engine: FLUX.1 Kontext dev (build_kontext_workflow dari sample_refs_flux),
guidance 3.5 agar deskripsi scene baru diikuti kuat, 24 steps.
Output diproses sama (4K WebP + thumb) dan ter-upload sebagai draft baru.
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
from sample_refs_flux import FluxClient, build_kontext_workflow  # noqa: E402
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

# (file anchor, gaya, kategori, label waktu, deskripsi scene baru, keterangan waktu)
SCENES = [
    ("BARU2susi_env_JALAN_GANG_RUMAH_PAK_SLAMET.jpg", STYLE_WATERCOLOR,
     "kampung", "pagi",
     "a narrow kampung alley receding into the distance between modest "
     "houses with clay tile roofs on both sides, banana leaves in the near "
     "foreground corner, overhead power lines crisscrossing above, plain "
     "laundry hanging on a line, quiet empty paved path",
     "soft fresh morning light, long gentle shadows, pale blue sky, bright "
     "and airy daytime atmosphere"),
    ("BARU2susi_env_JALAN_GANG_RUMAH_PAK_SLAMET.jpg", STYLE_WATERCOLOR,
     "warung", "siang",
     "a kampung street corner with a small empty wooden food stall with a "
     "tarpaulin canopy and a tiny pos ronda guard post beside it, modest "
     "houses behind, viewed from across the street at a three-quarter angle",
     "bright tropical midday daylight, vivid colors, big open sky, cheerful "
     "daytime atmosphere"),
    ("AGEN1sahabatmukadua_env_JALAN_KAMPUNG_CERAH_PANORAMA.jpg", STYLE_WATERCOLOR,
     "perumahan", "sore",
     "a quiet residential street seen diagonally along the road, a row of "
     "varied Indonesian houses with red tile roofs and small gated front "
     "yards on the right side receding into the distance, tropical trees",
     "warm golden afternoon sunlight, long soft shadows across the empty "
     "asphalt, peach-amber sky, still bright daytime"),
    ("AGEN1sahabatmukadua_env_JALAN_KAMPUNG_CERAH_PANORAMA.jpg", STYLE_WATERCOLOR,
     "perumahan", "pagi",
     "a closer eye-level view of a single charming Indonesian house front "
     "with a terracotta tile roof, flowering bougainvillea climbing the "
     "fence, potted plants along the sidewalk, a large frangipani tree "
     "beside the house",
     "fresh bright morning daylight, clear blue sky with soft white clouds, "
     "vivid natural colors"),
    ("KAMAR (3).jpg", STYLE_WEBTOON,
     "kamar", "siang",
     "a simple Indonesian bedroom interior with the single bed on the LEFT "
     "side of the room, a bright window with light curtains in the center "
     "background wall, a wooden wardrobe against the right wall, plain cream "
     "walls, tiled floor — a completely different room layout",
     "bright daytime sunlight streaming through the window, evenly lit and "
     "clearly readable, calm cheerful mood"),
    ("RUANG_TAMU (2).jpg", STYLE_WEBTOON,
     "ruang_tamu", "siang",
     "a modest Indonesian living room interior with a simple sofa along the "
     "left wall facing a small television on a low wooden cabinet, a wooden "
     "door on the right background wall, a framed picture above the sofa, "
     "tiled floor — a completely different room layout",
     "bright soft daytime window light, evenly lit, warm neutral colors, "
     "clearly readable details"),
]


def compose_prompt(style, scene, time_desc):
    return (
        f"Using the reference image only as a style reference — {style}. "
        f"Create a COMPLETELY NEW background scene with a different "
        f"composition, camera angle, and layout; do not copy the reference "
        f"image's composition or arrangement of objects. New scene: {scene}. "
        f"{time_desc}. Wide 16:9 eye-level framing with a calm empty "
        f"foreground. No people, no characters, no text, no watermarks."
    )


def parse_args():
    ap = argparse.ArgumentParser(description="Variasi siang baru dari gaya REFERENSI (Kontext).")
    ap.add_argument("--refs-dir", default="/content/BGbank/REFERENSI")
    ap.add_argument("--comfy-dir", default="/content/ComfyUI")
    ap.add_argument("--comfy-url", default="")
    ap.add_argument("--workdir", default="/content/bgbank_variasi_work")
    ap.add_argument("--batch-name", default="")
    ap.add_argument("--seed-start", type=int, default=7712026)
    ap.add_argument("--steps", type=int, default=24)
    ap.add_argument("--guidance", type=float, default=3.5)
    ap.add_argument("--no-upload", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    # parse_known_args: colab exec menyisipkan arg kernel (-f kernel.json)
    return ap.parse_known_args()[0]


def main():
    args = parse_args()
    refs_dir = Path(args.refs_dir)
    batch_name = wg.slugify(
        args.batch_name or "variasi_" + datetime.now().strftime("%Y%m%d_%H%M%S"))
    comfy_url = args.comfy_url or wg.env("COMFYUI_URL", "http://127.0.0.1:8188")

    planned = []
    for i, (anchor, style, category, variant, scene, time_desc) in enumerate(SCENES):
        seed = args.seed_start + i * 101
        prompt = compose_prompt(style, scene, time_desc)
        filename = f"{batch_name}_{category}_{variant}_{seed}.webp"
        planned.append({
            "anchor": anchor, "category": category, "variant": variant,
            "seed": seed, "output": filename, "prompt": prompt,
            "workflow": build_kontext_workflow(
                prompt=prompt, ref_image_name=anchor, seed=seed,
                steps=args.steps, guidance=args.guidance,
                filename_prefix=batch_name),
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

    print(f"[start] batch={batch_name} jobs={len(planned)} engine=kontext "
          f"steps={args.steps} guidance={args.guidance}", flush=True)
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
                "notes": (f"Variasi {job['variant'].upper()} BARU dari gaya REFERENSI "
                          f"{job['anchor']} — komposisi berbeda, bukan edit pixel-aligned."),
                "prompt": job["prompt"],
                "negative_prompt": None,
                "seed": job["seed"],
                "model_name": "flux1-dev-kontext_fp8_scaled.safetensors",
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
