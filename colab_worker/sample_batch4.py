#!/usr/bin/env python3
"""
sample_batch4.py — variasi dengan prinsip STYLE MENGIKUTI REFERENSI.

Feedback user: prompt sebelumnya selalu mengunci style ke "soft painterly
watercolor", hasilnya homogen dan mirip referensi. Padahal tiap anchor
punya gaya berbeda (watercolor muted, cel-shaded vibrant, webtoon flat).

Prinsip batch ini:
  - TIDAK ADA kata style di prompt default. Prompt hanya melarang
    mengubah style: "Keep the exact same art style, medium, linework,
    and color palette as the reference image — do not change the
    style at all." Style dibawa oleh latent referensi.
  - Prompt fokus ke perubahan ISI: susunan/penempatan objek berbeda,
    warna rumah/dinding berbeda, elemen digeser — bukan meniru layout.
  - Aturan hasil kurasi sebelumnya tetap: front-facing, tanpa pagar,
    tepat SATU pintu 1 daun tidak terhalang, kamar tanpa jendela,
    TV menghadap sofa.
  - 1 job eksperimen style-shift yang disengaja (label di filename)
    untuk menunjukkan perbedaan mode mengikuti vs mengganti style.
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

AWC = "BARU2susi_env_JALAN_GANG_RUMAH_PAK_SLAMET.jpg"
AAC = "AGEN1sahabatmukadua_env_JALAN_KAMPUNG_CERAH_PANORAMA.jpg"
ATERAS = "TERAS_DEPAN_RUMAH (1).jpeg"
AKM = "KAMAR (3).jpg"
ART = "RUANG_TAMU (2).jpg"
BARRU = "BARRU10_env_JALAN_RAYA_PANJANG_SIANG_PANO.jpg"
PROP = "prop_jalanan11.jpg"

STYLE_FOLLOW = (
    "Keep the exact same art style, medium, linework, and color palette "
    "as the reference image — do not change the style at all. "
)

DOOR_RULE = (
    "Exactly ONE single-panel door only (one door leaf — no double door, "
    "no multiple doors). The door is fully visible and completely "
    "unobstructed with a clear empty walkway/floor leading to it."
)
FRONT_RULES = (
    "Camera: straight-on front view at eye level facing the facade "
    "directly, at most a very slight side angle — NO diagonal view, NO "
    "tilted camera. Absolutely NO fence, NO gate, NO enclosing wall "
    "between the camera and the house."
)
ROOM_RULES = (
    "Camera: straight-on view facing the back wall at eye level, NO "
    "diagonal view, NO tilted camera, empty tiled floor foreground."
)

# (anchor, kind, kategori, label, scene baru/berbeda, waktu, aturan)
JOBS = [
    (AWC, "normal", "kampung", "followref_pagi",
     "a modest kampung house front with the single wooden door placed "
     "LEFT of center, a small porch on the RIGHT side, windows on the "
     "right wall instead, dusty blue-grey painted wall, potted plants "
     "flanking the porch only",
     "soft morning light, bright daytime", FRONT_RULES),
    (AAC, "normal", "perumahan", "followref_siang",
     "a white Indonesian house front with brown shutters, the single door "
     "on the RIGHT side, stone-clad lower wall, wide spacious framing "
     "with generous yard and sky around the house",
     "bright midday tropical sunlight, vivid daytime", FRONT_RULES),
    (ATERAS, "normal", "kampung", "followref_pagi",
     "an Indonesian house front with a small terrace, the single door on "
     "the LEFT side under the terrace, teal-green painted wall instead of "
     "orange, banana tree at the right edge, palm at the left edge, "
     "potted plants on the terrace corners far from the door",
     "fresh bright morning daylight, clear blue sky", FRONT_RULES),
    (AHM := AKM, "normal", "kamar", "followref_siang",
     "a bedroom interior facing the back wall: single bed on the LEFT, "
     "tall wooden wardrobe against the right wall, single wooden door in "
     "the right background fully visible, plain walls — NO window at all "
     "(windowless room, the door leads to an inner room, not outside)",
     "soft even indoor lighting, clearly readable", ROOM_RULES),
    (ART, "normal", "ruang_tamu", "followref_siang",
     "a living room: sofa in the near foreground with its back toward the "
     "camera facing a television on the far wall (TV screen clearly faces "
     "the sofa), single wooden door fully visible on the left side of the "
     "far wall, small shelf with books on the far wall",
     "bright soft daytime light, evenly readable", ROOM_RULES),
    (PROP, "pano", "jalan_panjang", "followref_sore",
     "the same continuous horizontal road strip, restyled to warm "
     "late-afternoon golden light, house wall colors shifted warmer, "
     "everything sharp and consistent from left edge to right edge",
     "golden afternoon sunlight, amber sky", FRONT_RULES),
    (BARRU, "pano", "jalan_panjang", "followref_pagi",
     "the same continuous horizontal road strip, restyled to fresh "
     "morning light, house colors slightly varied, everything sharp and "
     "consistent from left edge to right edge",
     "soft fresh morning light, pale blue sky", FRONT_RULES),
    # Eksperimen: SATU-SATUNYA job yang sengaja mengganti style.
    (AWC, "normal", "kampung", "stylewebtoon_siang",
     "a modest kampung house front, single wooden door centered, small "
     "porch with two pillars, potted plants beside the door — RESTYLE "
     "the entire scene into flat cel-shaded 2D webtoon animation "
     "background art with clean dark outlines and vivid colors, "
     "completely different from the reference image's style",
     "bright midday daylight", FRONT_RULES),
]


def build_flux01_workflow(*, prompt, ref_image_name, seed, width=1280, height=720,
                          anchor_megapixels=0.5,
                          unet_name="flux-2-klein-4b-Q8_0.gguf",
                          clip_name="qwen_3_4b.safetensors",
                          vae_name="flux2-vae.safetensors",
                          upscaler_name="RealESRGAN_x4plus.pth",
                          filename_prefix="bgbank"):
    """
    Mirror graf workflow LOKAL 01_TSB_BG_StyleRef_16x9 (dibaca, tidak diubah):
    latent kosong TETAP 1280x720, anchor di-encode hanya 0.5 MP agar layout
    tidak ikut (style yang diwariskan), ReferenceLatent di kedua conditioning.
    Ditambah rantai ESRGAN x4 -> crop 3840x2160 sebelum SaveImage agar
    deliverable 4K tajam (bukan Lanczos polos yang burem).
    """
    wf = {
        "1": {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": unet_name}},
        "2": {"class_type": "CLIPLoader",
              "inputs": {"clip_name": clip_name, "type": "flux2", "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": vae_name}},
        "20": {"class_type": "LoadImage", "inputs": {"image": ref_image_name}},
        "21": {"class_type": "ImageScaleToTotalPixels",
               "inputs": {"image": ["20", 0], "upscale_method": "lanczos",
                          "megapixels": anchor_megapixels, "resolution_steps": 16}},
        "22": {"class_type": "VAEEncode",
               "inputs": {"pixels": ["21", 0], "vae": ["3", 0]}},
        "23": {"class_type": "CLIPTextEncode",
               "inputs": {"text": prompt, "clip": ["2", 0]}},
        "24": {"class_type": "ConditioningZeroOut",
               "inputs": {"conditioning": ["23", 0]}},
        "25": {"class_type": "ReferenceLatent",
               "inputs": {"conditioning": ["23", 0], "latent": ["22", 0]}},
        "26": {"class_type": "ReferenceLatent",
               "inputs": {"conditioning": ["24", 0], "latent": ["22", 0]}},
        "10": {"class_type": "RandomNoise", "inputs": {"noise_seed": seed}},
        "11": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "euler"}},
        "12": {"class_type": "Flux2Scheduler",
               "inputs": {"steps": 4, "width": width, "height": height}},
        "13": {"class_type": "CFGGuider",
               "inputs": {"cfg": 1.0, "model": ["1", 0],
                          "positive": ["25", 0], "negative": ["26", 0]}},
        "14": {"class_type": "EmptyFlux2LatentImage",
               "inputs": {"width": width, "height": height, "batch_size": 1}},
        "15": {"class_type": "SamplerCustomAdvanced",
               "inputs": {"noise": ["10", 0], "guider": ["13", 0],
                          "sampler": ["11", 0], "sigmas": ["12", 0],
                          "latent_image": ["14", 0]}},
        "16": {"class_type": "VAEDecode",
               "inputs": {"samples": ["15", 0], "vae": ["3", 0]}},
    }
    last = ["16", 0]
    if upscaler_name:
        wf["40"] = {"class_type": "UpscaleModelLoader",
                    "inputs": {"model_name": upscaler_name}}
        wf["41"] = {"class_type": "ImageUpscaleWithModel",
                    "inputs": {"upscale_model": ["40", 0], "image": ["16", 0]}}
        wf["42"] = {"class_type": "ImageScale",
                    "inputs": {"image": ["41", 0], "upscale_method": "lanczos",
                               "width": 3840, "height": 2160, "crop": "center"}}
        last = ["42", 0]
    wf["17"] = {"class_type": "SaveImage",
                "inputs": {"filename_prefix": filename_prefix, "images": last}}
    return wf


def qc_check(png_bytes, kind):
    """QC otomatis sebelum upload: gambar gagal TIDAK boleh diserahkan."""
    import io as _io

    import numpy as np
    from PIL import Image

    img = Image.open(_io.BytesIO(png_bytes)).convert("RGB")
    gray = np.asarray(img.convert("L"), dtype=np.float64)
    mean = float(gray.mean())
    g = gray / 255.0
    lap = (-4 * g[1:-1, 1:-1] + g[:-2, 1:-1] + g[2:, 1:-1]
           + g[1:-1, :-2] + g[1:-1, 2:])
    lap_var = float(lap.var())
    reasons = []
    if mean < 35:
        reasons.append(f"terlalu gelap mean={mean:.0f}")
    if mean > 245:
        reasons.append(f"blown mean={mean:.0f}")
    if lap_var < 0.0015:
        reasons.append(f"terlalu buram lapvar={lap_var:.5f}")
    metrics = {"size": list(img.size), "mean": round(mean, 1),
               "lap_var": round(lap_var, 5)}
    if kind == "pano":
        w = gray.shape[1]
        left = float(gray[:, :w // 3].mean())
        right = float(gray[:, 2 * w // 3:].mean())
        metrics["left_mean"] = round(left, 1)
        metrics["right_mean"] = round(right, 1)
        if left > 0 and right < 0.7 * left:
            reasons.append(f"fade kanan left={left:.0f} right={right:.0f}")
    return (not reasons), metrics, reasons


def parse_args():
    ap = argparse.ArgumentParser(description="Batch4: style mengikuti referensi, isi scene divariasi.")
    ap.add_argument("--refs-dir", default="/content/BGbank/REFERENSI")
    ap.add_argument("--comfy-dir", default="/content/ComfyUI")
    ap.add_argument("--comfy-url", default="")
    ap.add_argument("--workdir", default="/content/bgbank_batch4_work")
    ap.add_argument("--batch-name", default="")
    ap.add_argument("--seed-start", type=int, default=4442026)
    ap.add_argument("--no-upload", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    return ap.parse_known_args()[0]


def main():
    args = parse_args()
    refs_dir = Path(args.refs_dir)
    batch_name = wg.slugify(
        args.batch_name or "batch4_" + datetime.now().strftime("%Y%m%d_%H%M%S"))
    comfy_url = args.comfy_url or wg.env("COMFYUI_URL", "http://127.0.0.1:8188")

    planned = []
    for i, (anchor, kind, category, variant, scene, time_desc, rules) in enumerate(JOBS):
        seed = args.seed_start + i * 101
        style_part = "" if variant.startswith("style") else STYLE_FOLLOW
        prompt = (
            f"{style_part}Create a NEW arrangement with different object "
            f"placement and different house/wall colors: {scene}. "
            f"{time_desc}. {rules} {DOOR_RULE} Wide framing. No people, "
            f"no characters, no readable text, no watermarks."
        )
        planned.append({
            "index": i, "anchor": anchor, "kind": kind, "category": category,
            "variant": variant, "seed": seed,
            "output": f"{batch_name}_{category}_{variant}_{seed}.webp",
            "prompt": prompt,
            "workflow": (build_flux_workflow(
                prompt=prompt, ref_image_name=anchor, seed=seed,
                megapixels=2.0, filename_prefix=batch_name)
                if kind == "pano" else build_flux01_workflow(
                prompt=prompt, ref_image_name=anchor, seed=seed,
                filename_prefix=batch_name)),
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

    print(f"[start] batch={batch_name} jobs={len(planned)} engine=klein workflow01+ESRGAN style=follow-reference", flush=True)

    def rebuild(job_, seed_):
        if job_["kind"] == "pano":
            return build_flux_workflow(
                prompt=job_["prompt"], ref_image_name=job_["anchor"], seed=seed_,
                megapixels=2.0, filename_prefix=batch_name)
        return build_flux01_workflow(
            prompt=job_["prompt"], ref_image_name=job_["anchor"], seed=seed_,
            filename_prefix=batch_name)

    ok = failed = 0
    uploaded_cache = {}
    for idx, job in enumerate(planned):
        ref_path = refs_dir / job["anchor"]
        if not ref_path.is_file():
            failed += 1
            print(f"[{idx+1}/{len(planned)}] SKIP anchor tidak ada: {ref_path}", flush=True)
            continue
        # QC gate: gambar gagal metrik TIDAK di-upload. Maks 2 percobaan.
        png_bytes = None
        qc_ok = False
        workflow_used = job["workflow"]
        for attempt in range(2):
            wf = job["workflow"] if attempt == 0 else rebuild(job, job["seed"] + 999983)
            workflow_used = wf
            try:
                if job["anchor"] not in uploaded_cache:
                    uploaded_cache[job["anchor"]] = comfy.upload_ref_image(ref_path)
                wf["20"]["inputs"]["image"] = uploaded_cache[job["anchor"]]
                prompt_id = comfy.queue(wf)
                png_bytes = comfy.wait_and_download(prompt_id)
            except Exception as exc:
                png_bytes = None
                print(f"[{idx+1}/{len(planned)}] GAGAL attempt{attempt+1} {job['output']}: {exc}", flush=True)
                break
            qc_ok, metrics, reasons = qc_check(png_bytes, job["kind"])
            print(f"[{idx+1}/{len(planned)}] QC attempt{attempt+1} pass={qc_ok} "
                  f"metrics={metrics} reasons={reasons}", flush=True)
            if qc_ok:
                break
            with open(workdir / "qc_failed.jsonl", "a", encoding="utf-8") as fh:
                fh.write(json.dumps({"output": job["output"], "attempt": attempt + 1,
                                     "metrics": metrics, "reasons": reasons},
                                    ensure_ascii=False) + "\n")
        if not qc_ok:
            failed += 1
            print(f"[{idx+1}/{len(planned)}] QC-GAGAL (tidak di-upload): {job['output']}", flush=True)
            continue
        file_4k = workdir / "4k" / job["output"]
        file_thumb = workdir / "thumbs" / job["output"]
        if job["kind"] == "pano":
            pano_postprocess(png_bytes, file_4k, file_thumb, target_w=3840)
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
                "notes": None,
                "prompt": job["prompt"],
                "negative_prompt": None,
                "seed": job["seed"],
                "model_name": "flux-2-klein-4b-Q8_0.gguf",
                "ref_image": job["anchor"],
                "workflow_json": workflow_used,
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
