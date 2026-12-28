#!/usr/bin/env python3
"""
sample_pano3.py — panorama jalan panjang V3: ref-guided TANPA tiling.

Feedback user pada pano2 (pure T2I): hasilnya burik/burem dan tidak
konsisten memanjang ke samping. Penyebab: latent T2I 2560x720 lalu
di-upscale 2x ke 5120 + perspektif T2I mengada-ngada per gambar.
Pano batch-1 (ref-guided + tiling) sisi kanannya hancur karena patch
Seamless Tiling membungkus atensi antar tepian.

V3: edit i2i klein dari anchor panorama asli (strip-nya konsisten
dari referensi), TANPA patch tiling, generate mendekati resolusi
native anchor (±2 MP) lalu deliver lebar 3840 (upscale ringan 1.4x).
Anchor digilir 3 gambar panorama berbeda — ganti referensi tidak
memperlambat (model tetap loaded; hanya upload + VAE encode per job).

Filter job lewat env PANO_ONLY="0,1,2".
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
from sample_refs_flux import FluxClient, build_flux_workflow  # noqa: E402
from sample_batch3 import pano_postprocess  # noqa: E402
from setup_kontext import server_alive, start_server  # noqa: E402

BARRU = "BARRU10_env_JALAN_RAYA_PANJANG_SIANG_PANO.jpg"       # 2688x756 (32:9)
PROP = "prop_jalanan11.jpg"                                    # 4960x1984 (2.5:1)
KAMPUS = "jalan_panjang_dekatkampus _4_.jpeg"                  # 2816x1536 (1.83:1)

STYLE = (
    "soft painterly watercolor Indonesian background illustration, muted "
    "natural colors, gentle hand-painted shading, soft thin outlines, "
    "clean sharp details across the entire width"
)

# (anchor, label waktu, keterangan waktu + variasi warna/detail)
JOBS = [
    (BARRU, "pagi", "fresh morning light, pale blue sky, house wall colors "
     "slightly varied (cream, sage, soft blue), dewy green trees"),
    (PROP, "siang", "bright tropical midday, vivid blue sky, puffy white "
     "clouds, crisp sharp details along the whole road"),
    (KAMPUS, "sore", "warm golden afternoon sunlight, amber sky glow, long "
     "soft shadows, rooftops washed in warm light"),
    (BARRU, "siang", "clear bright midday, deep blue sky, houses with red "
     "tile roofs alternating heights, flowering trees"),
    (PROP, "pagi", "soft morning light with light mist in the far "
     "distance, fresh greens, calm atmosphere"),
    (BARRU, "sore", "golden hour, warm amber light, kampung rooftops in "
     "depth layers, palm trees"),
    (KAMPUS, "siang", "bright midday sun, clear sky, vivid natural colors"),
    (PROP, "sore", "warm sunset glow, peach-amber sky, cozy peaceful mood"),
    (BARRU, "pagi", "soft overcast bright morning, even light, neatly "
     "painted houses in soft tones"),
    (KAMPUS, "pagi", "fresh early morning, gentle sunlight, clear and "
     "cheerful atmosphere"),
]


def parse_args():
    ap = argparse.ArgumentParser(description="Panorama V3 ref-guided tanpa tiling (klein i2i).")
    ap.add_argument("--refs-dir", default="/content/BGbank/REFERENSI")
    ap.add_argument("--comfy-dir", default="/content/ComfyUI")
    ap.add_argument("--comfy-url", default="")
    ap.add_argument("--workdir", default="/content/bgbank_pano3_work")
    ap.add_argument("--batch-name", default="")
    ap.add_argument("--seed-start", type=int, default=7772026)
    ap.add_argument("--no-upload", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    return ap.parse_known_args()[0]


def main():
    args = parse_args()
    refs_dir = Path(args.refs_dir)
    batch_name = wg.slugify(
        args.batch_name or "pano3_" + datetime.now().strftime("%Y%m%d_%H%M%S"))
    comfy_url = args.comfy_url or wg.env("COMFYUI_URL", "http://127.0.0.1:8188")

    only_env = wg.env("PANO_ONLY", "")
    indices = {int(x) for x in only_env.split(",") if x.strip().isdigit()} if only_env else None

    planned = []
    for i, (anchor, variant, time_desc) in enumerate(JOBS):
        if indices is not None and i not in indices:
            continue
        seed = args.seed_start + i * 101
        prompt = (
            f"{STYLE}. Keep this long horizontal road panorama's exact "
            f"continuous strip layout: one level horizon, the road running "
            f"straight across the entire width, houses and trees in a "
            f"steady rhythm along the road, everything sharp and consistent "
            f"from the left edge to the right edge. Restyle only the "
            f"lighting and colors to {time_desc}. No people, no vehicles, "
            f"no readable text, no watermarks."
        )
        planned.append({
            "index": i, "anchor": anchor, "variant": variant, "seed": seed,
            "output": f"{batch_name}_jalanpanjang_{variant}_{seed}.webp",
            "prompt": prompt,
            "workflow": build_flux_workflow(
                prompt=prompt, ref_image_name=anchor, seed=seed,
                megapixels=2.0, filename_prefix=batch_name),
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

    print(f"[start] batch={batch_name} jobs={len(planned)} engine=klein-i2i pano-ref TANPA tiling", flush=True)
    ok = failed = 0
    uploaded_cache = {}
    for idx, job in enumerate(planned):
        ref_path = refs_dir / job["anchor"]
        if not ref_path.is_file():
            failed += 1
            print(f"[{idx+1}/{len(planned)}] SKIP anchor tidak ada: {ref_path}", flush=True)
            continue
        try:
            if job["anchor"] not in uploaded_cache:
                uploaded_cache[job["anchor"]] = comfy.upload_ref_image(ref_path)
            job["workflow"]["20"]["inputs"]["image"] = uploaded_cache[job["anchor"]]
            prompt_id = comfy.queue(job["workflow"])
            png_bytes = comfy.wait_and_download(prompt_id)
        except Exception as exc:
            failed += 1
            print(f"[{idx+1}/{len(planned)}] GAGAL {job['output']}: {exc}", flush=True)
            continue
        file_4k = workdir / "4k" / job["output"]
        file_thumb = workdir / "thumbs" / job["output"]
        pano_postprocess(png_bytes, file_4k, file_thumb, target_w=3840)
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
                "ref_image": job["anchor"],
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
