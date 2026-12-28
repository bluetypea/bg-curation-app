#!/usr/bin/env python3
"""
sample_pano2.py — panorama jalan panjang V2 (pure T2I, TANPA referensi).

Feedback user pada batch pano sebelumnya: sisi kanan hancur/fade dan
tengahnya meniru referensi mentah-mentah. Penyebab: patch Seamless
Tiling membuat atensi membungkus tepian (konten kanan terduplikasi
dari kiri) dan mode edit i2i mempertahankan layout anchor.

V2 ini murni text-to-image FLUX.2 klein (4 steps, latent langsung
2560x720 32:9): tidak ada gambar yang ditiru, tidak ada tiling.
Setiap prompt mendeskripsikan susunan scene yang berbeda-beda.
Output diperlebar ke 5120px mengikuti aspek (32:9 -> ~1440).
Filter job lewat env PANO_ONLY="0,1,2" (index daftar di bawah).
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
from sample_refs_flux import FluxClient  # noqa: E402
from sample_batch3 import pano_postprocess  # noqa: E402
from setup_kontext import server_alive, start_server  # noqa: E402

STYLE = (
    "Indonesian soft painterly watercolor background illustration, muted "
    "natural colors, gentle hand-painted shading, soft thin outlines"
)

# (label waktu, deskripsi waktu, susunan scene yang berbeda-beda)
VARIANTS = [
    ("pagi", "soft fresh morning light, pale blue sky with gentle clouds",
     "a long straight village road across the whole frame, modest houses "
     "with varied pastel walls (cream, sage green, soft blue) and "
     "terracotta roofs set back behind small gardens, banana trees between "
     "houses, utility poles with sagging cables, faded center road markings"),
    ("siang", "bright tropical midday sunlight, vivid blue sky, puffy white clouds",
     "a neat suburban street panorama, houses with red tile roofs of "
     "alternating heights, flamboyant trees with dense canopies, "
     "sidewalk and street lamps in a regular rhythm along the road"),
    ("sore", "warm golden afternoon sunlight, amber sky glow, long soft shadows",
     "a kampung main road at golden hour, houses with mixed zinc and tile "
     "roofs layered in depth, palm clusters, warm light washing the rooftops"),
    ("pagi", "soft overcast bright morning, even light, no harsh shadows",
     "a quiet village main road, simple painted houses, lush tropical "
     "shrubs between homes, a hazy tree line in the far distance"),
    ("siang", "clear bright midday, deep blue sky, crisp air",
     "a mixed street of two-story and one-story houses, small shops with "
     "blank signboards (no text) among the homes, power lines rhythm"),
    ("pagi", "gentle early sunlight after rain, wet road sheen, fresh greens",
     "a village road with reflective wet asphalt in the foreground, "
     "bright-walled houses, banana groves between the houses, puddles "
     "reflecting the sky"),
    ("sore", "warm sunset light, peach-amber sky, cozy neighborhood mood",
     "houses of varied shapes along the road with a small building with a "
     "dome far on the right side in the distance, big tropical trees "
     "scattered among the homes"),
    ("siang", "bright midday tropical sun, readable shadows, vivid colors",
     "a modern housing street, minimalist houses with flat roof accents, "
     "young trees in planters at regular intervals, clean sidewalks"),
    ("pagi", "fresh morning light, long gentle shadows, clear sky",
     "a kampung lane widening into a main road, dense modest houses, "
     "clotheslines with plain laundry strung between houses high above "
     "the road, no people"),
    ("sore", "golden hour, warm amber light, calm atmosphere",
     "larger garden houses with big yards on the right half of the frame "
     "and simpler village homes on the left half, palm trees mixed in, "
     "sunset glow behind the rooftops"),
]


def build_pano_t2i(prompt, seed, width=2560, height=720, filename_prefix="pano"):
    return {
        "1": {"class_type": "UnetLoaderGGUF",
              "inputs": {"unet_name": "flux-2-klein-4b-Q8_0.gguf"}},
        "2": {"class_type": "CLIPLoader",
              "inputs": {"clip_name": "qwen_3_4b.safetensors", "type": "flux2",
                         "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": "flux2-vae.safetensors"}},
        "23": {"class_type": "CLIPTextEncode",
               "inputs": {"text": prompt, "clip": ["2", 0]}},
        "24": {"class_type": "ConditioningZeroOut",
               "inputs": {"conditioning": ["23", 0]}},
        "10": {"class_type": "RandomNoise", "inputs": {"noise_seed": seed}},
        "11": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "euler"}},
        "12": {"class_type": "Flux2Scheduler",
               "inputs": {"steps": 4, "width": width, "height": height}},
        "13": {"class_type": "CFGGuider",
               "inputs": {"cfg": 1.0, "model": ["1", 0],
                          "positive": ["23", 0], "negative": ["24", 0]}},
        "14": {"class_type": "EmptyFlux2LatentImage",
               "inputs": {"width": width, "height": height, "batch_size": 1}},
        "15": {"class_type": "SamplerCustomAdvanced",
               "inputs": {"noise": ["10", 0], "guider": ["13", 0],
                          "sampler": ["11", 0], "sigmas": ["12", 0],
                          "latent_image": ["14", 0]}},
        "16": {"class_type": "VAEDecode",
               "inputs": {"samples": ["15", 0], "vae": ["3", 0]}},
        "17": {"class_type": "SaveImage",
               "inputs": {"filename_prefix": filename_prefix, "images": ["16", 0]}},
    }


def parse_args():
    ap = argparse.ArgumentParser(description="Panorama jalan panjang V2 (pure T2I 32:9).")
    ap.add_argument("--comfy-dir", default="/content/ComfyUI")
    ap.add_argument("--comfy-url", default="")
    ap.add_argument("--workdir", default="/content/bgbank_pano2_work")
    ap.add_argument("--batch-name", default="")
    ap.add_argument("--seed-start", type=int, default=5552026)
    ap.add_argument("--no-upload", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    return ap.parse_known_args()[0]


def main():
    args = parse_args()
    batch_name = wg.slugify(
        args.batch_name or "pano2_" + datetime.now().strftime("%Y%m%d_%H%M%S"))
    comfy_url = args.comfy_url or wg.env("COMFYUI_URL", "http://127.0.0.1:8188")

    only_env = wg.env("PANO_ONLY", "")
    indices = None
    if only_env:
        indices = {int(x) for x in only_env.split(",") if x.strip().isdigit()}

    planned = []
    for i, (variant, time_desc, scene) in enumerate(VARIANTS):
        if indices is not None and i not in indices:
            continue
        seed = args.seed_start + i * 101
        prompt = (
            f"{STYLE}. Ultra-wide seamless panorama background, 32:9 "
            f"composition: {scene}. {time_desc}. One continuous level "
            f"horizon, road along the bottom edge, sky along the top. "
            f"Scene elements at the far left and right edges are cut off "
            f"naturally. No people, no vehicles, no readable text, no "
            f"watermarks."
        )
        planned.append({
            "index": i, "variant": variant, "seed": seed,
            "output": f"{batch_name}_jalanpanjang_{variant}_{seed}.webp",
            "prompt": prompt,
            "workflow": build_pano_t2i(prompt, seed, filename_prefix=batch_name),
        })

    if args.dry_run:
        print(json.dumps({
            "dry_run": True, "batch_name": batch_name, "jobs": [
                {k: v for k, v in p.items() if k != "workflow"} for p in planned],
        }, ensure_ascii=False, indent=2))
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
        print("[server] ComfyUI belum aktif — menjalankan...", flush=True)
        start_server(Path(args.comfy_dir), comfy_url)
    comfy = FluxClient(comfy_url)
    if not comfy.is_alive():
        raise SystemExit("ERROR: ComfyUI tidak menjawab.")

    uploader = None
    if not args.no_upload:
        missing = [k for k in ("HF_TOKEN", "HF_USERNAME", "SUPABASE_URL",
                               "SUPABASE_SERVICE_ROLE_KEY") if not env_values.get(k)]
        if missing:
            raise SystemExit("ERROR: env belum lengkap: " + ", ".join(missing))
        uploader = wg.BatchUploader(env_values=env_values, upload_every=5, workdir=workdir)
        uploader.start()

    print(f"[start] batch={batch_name} jobs={len(planned)} engine=klein-T2I pano 2560x720", flush=True)
    ok = failed = 0
    for idx, job in enumerate(planned):
        try:
            prompt_id = comfy.queue(job["workflow"])
            png_bytes = comfy.wait_and_download(prompt_id)
        except Exception as exc:
            failed += 1
            print(f"[{idx+1}/{len(planned)}] GAGAL idx={job['index']}: {exc}", flush=True)
            continue
        file_4k = workdir / "4k" / job["output"]
        file_thumb = workdir / "thumbs" / job["output"]
        pano_postprocess(png_bytes, file_4k, file_thumb)
        ok += 1
        print(f"[{idx+1}/{len(planned)}] OK {job['output']} "
              f"({file_4k.stat().st_size / 1024:.0f} KB)", flush=True)
        if uploader is not None:
            row = {
                "batch_name": batch_name,
                "category": "jalan_panjang",
                "status": "draft",
                "rating": None,
                "notes": None,
                "prompt": job["prompt"],
                "negative_prompt": None,
                "seed": job["seed"],
                "model_name": "flux-2-klein-4b-Q8_0.gguf",
                "ref_image": None,
                "workflow_json": job["workflow"],
                "hf_draft_path": f"jalan_panjang/{batch_name}/{job['output']}",
                "hf_perm_path": None,
                "thumb_path": f"jalan_panjang/{batch_name}/{job['output']}",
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
