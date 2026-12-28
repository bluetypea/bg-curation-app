#!/usr/bin/env python3
"""
sample_refs_flux.py — buat sample BGbank dari gambar REFERENSI memakai
FLUX.2 [klein] 4B i2i (workflow 02 TSB: edit pixel-aligned), dengan prompt
dari PROMPT_PLAYBOOK_TSB_COMFY.md.

Kenapa FLUX.2 klein (bukan RealVisXL fotorealistik)?
  Gambar REFERENSI adalah ilustrasi (watercolor/webtoon 2D) yang sudah
  diverifikasi user. Workflow i2i playbook menjaga komposisi, framing,
  DAN gaya gambar tetap pixel-aligned sambil hanya mengubah cahaya —
  persis yang dibutuhkan untuk versi siang->malam. RealVisXL fotoreal
  akan mengubah gaya menjadi foto (alternatif bila versi foto diinginkan,
  memakai worker_generate.py --mode ref).

Sample default (4 job):
  1. BARU2susi jalan gang        -> MALAM (template B playbook, pre-grading)
  2. KAMAR (3)                   -> MALAM (template A playbook, indoor)
  3. AGEN1 jalan kampung cerah   -> SIANG (enhance bersih, gaya dipertahankan)
  4. TERAS_DEPAN_RUMAH_KONTRAKAN -> MALAM (template C playbook, teras)

Output: generate ~0.92 MP -> postprocess Pillow ke 4K WebP q95 + thumb
480px -> background upload ke HF bg-drafts + Supabase (draft di web kurasi),
sama seperti worker_generate.py. Nama model/catatan template disimpan di
baris assets agar mudah dikurasi.

Prasyarat di Colab: setup_flux.py sudah dijalankan (ComfyUI + GGUF + model).
Contoh (via google-colab-cli):
  colab exec -s bgbank --timeout 0 --env HF_TOKEN=... -f sample_refs_flux.py
"""
import argparse
import json
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

try:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
except NameError:
    pass  # colab exec via kernel: __file__ bisa tidak tersedia
for _cand in ("/content/BGbank/colab_worker", "/content/bgbank_job/colab_worker"):
    if _cand not in sys.path:
        sys.path.insert(0, _cand)
import worker_generate as wg  # postprocess, BatchUploader, load_env_file, slugify
from setup_kontext import server_alive, start_server  # noqa: E402

SAVE_NODE = "17"

# ----------------------------------------------------------------------
# Prompt template (PROMPT_PLAYBOOK_TSB_COMFY.md) — disalin persis
# ----------------------------------------------------------------------
TEMPLATE_A_INDOOR_MALAM = (
    "Edit ONLY the lighting and window sky of image 1 to calm, cozy evening "
    "indoor lighting with the overhead room light ON gently. Keep every wall, "
    "door, window, floor tile, furniture, painting, and camera framing 100% "
    "unchanged and pixel-aligned. Outside the window is a dark blue night sky. "
    "Inside the room is evenly and comfortably lit with soft, muted "
    "warm-neutral light — NO harsh glare, NO overexposed white hotspot, NO "
    "blinding lamp halo. All walls, door, painting, cabinet, and floor remain "
    "clearly readable with gentle natural shadows and soft painterly 2D "
    "webtoon colors. No people, no text watermarks. "
    "Keep the overall room brightness almost as bright and readable as the "
    "original daytime image — this is a bright cozy evening interior, NOT a "
    "dark underexposed night scene; lift all shadows so the door, bed, and "
    "floor tiles stay clearly visible."
)

TEMPLATE_B_OUTDOOR_MALAM = (
    "Edit ONLY the lighting, sky, and practical lamps of image 1 to an evenly "
    "lit early-night blue-hour base (pre-grading background for a 2D animation "
    "app that will apply dark night color grading later). Keep every house, "
    "wall, roof, fence, utility pole, road, tree, and camera framing 100% "
    "unchanged and pixel-aligned. Change the sky to calm medium-dark indigo "
    "twilight blue. Turn on soft warm-yellow porch lamps, subtle streetlights, "
    "and warm glowing windows. IMPORTANT: keep the overall exposure BRIGHT and "
    "clearly readable across the entire image — use light soft slate-blue "
    "ambient fill on ALL unlit roofs, brick walls, fences, and road surface. "
    "NO dark crushed shadows, NO pitch-black areas, NO harsh glare or white "
    "hotspots. Soft painterly 2D webtoon illustration style, no people, no "
    "vehicles, no text watermarks. "
    "Keep the overall exposure at almost the same brightness as the original "
    "daytime image, only color-shifted into blue-hour: every roof tile, wall, "
    "fence, and road stays clearly readable in soft slate-blue fill. NOT a "
    "dark underexposed night scene."
)

TEMPLATE_C_TERAS_MALAM = (
    "Edit ONLY the lighting, sky, and porch light of image 1 to an evenly lit "
    "early-night blue-hour base (pre-grading background for a 2D animation app "
    "that will apply dark night color grading later). Keep the exact same "
    "porch, walls, door, window, roof, pillars, floor, plants, and camera "
    "framing 100% unchanged and pixel-aligned. Change the sky to calm "
    "medium-dark indigo blue. Turn on a soft warm-yellow porch lamp under the "
    "roof casting gentle even warm light without glare or overexposed "
    "hotspots. IMPORTANT: keep the overall exposure BRIGHT and clearly "
    "readable across the entire porch, door, right-side wall, floor tiles, and "
    "bushes using soft cool slate-blue ambient fill — NO dark crushed shadows, "
    "NO black corners. Soft painterly 2D webtoon style, no people, no text "
    "watermarks. "
    "Keep the overall exposure at almost the same brightness as the original "
    "daytime image, only color-shifted into blue-hour, with the porch lamp and "
    "windows glowing warm and clearly visible. NOT a dark underexposed night "
    "scene; the door, walls, and floor remain clearly readable."
)

# Enhance siang: turunan template F playbook (Outdoor Publik) sebagai edit.
PROMPT_SIANG_ENHANCE = (
    "Edit ONLY the quality, colors, and daylight cleanliness of image 1. Keep "
    "every house, roof tile, fence, gate, tree, road, and camera framing 100% "
    "unchanged and pixel-aligned. Restyle it as a clean, bright, high-quality "
    "Indonesian daytime background: soft bright midday daylight, fresh vibrant "
    "but natural colors, clear blue sky with soft white clouds, gentle painted "
    "watercolor texture with soft thin outlines, evenly readable details, no "
    "harsh glare. No people, no vehicles, no text watermarks."
)

# (file di REFERENSI, nama template, teks prompt, kategori DB, label varian)
JOBS = [
    ("BARU2susi_env_JALAN_GANG_RUMAH_PAK_SLAMET.jpg", "B_outdoor_malam",
     TEMPLATE_B_OUTDOOR_MALAM, "jalan", "malam"),
    ("KAMAR (3).jpg", "A_indoor_malam",
     TEMPLATE_A_INDOOR_MALAM, "kamar", "malam"),
    ("AGEN1sahabatmukadua_env_JALAN_KAMPUNG_CERAH_PANORAMA.jpg", "F_siang_enhance",
     PROMPT_SIANG_ENHANCE, "kampung", "siang"),
    ("TERAS_DEPAN_RUMAH_KONTRAKAN.jpg", "C_teras_malam",
     TEMPLATE_C_TERAS_MALAM, "teras_depan", "malam"),
]


def build_flux_workflow(*, prompt, ref_image_name, seed, megapixels=0.92,
                        unet_name="flux-2-klein-4b-Q8_0.gguf",
                        clip_name="qwen_3_4b.safetensors",
                        vae_name="flux2-vae.safetensors",
                        filename_prefix="bgbank_sample"):
    """Mirror API-format dari workflows/02_TSB_BG_Edit_SiangKeMalam_i2i.json."""
    return {
        "1": {"class_type": "UnetLoaderGGUF",
              "inputs": {"unet_name": unet_name}},
        "2": {"class_type": "CLIPLoader",
              "inputs": {"clip_name": clip_name, "type": "flux2",
                         "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": vae_name}},
        "20": {"class_type": "LoadImage", "inputs": {"image": ref_image_name}},
        "21": {"class_type": "ImageScaleToTotalPixels",
               "inputs": {"image": ["20", 0], "upscale_method": "lanczos",
                          "megapixels": megapixels, "resolution_steps": 16}},
        "27": {"class_type": "GetImageSize", "inputs": {"image": ["21", 0]}},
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
               "inputs": {"steps": 4, "width": ["27", 0], "height": ["27", 1]}},
        "13": {"class_type": "CFGGuider",
               "inputs": {"cfg": 1.0, "model": ["1", 0],
                          "positive": ["25", 0], "negative": ["26", 0]}},
        "14": {"class_type": "EmptyFlux2LatentImage",
               "inputs": {"width": ["27", 0], "height": ["27", 1],
                          "batch_size": 1}},
        "15": {"class_type": "SamplerCustomAdvanced",
               "inputs": {"noise": ["10", 0], "guider": ["13", 0],
                          "sampler": ["11", 0], "sigmas": ["12", 0],
                          "latent_image": ["14", 0]}},
        "16": {"class_type": "VAEDecode",
               "inputs": {"samples": ["15", 0], "vae": ["3", 0]}},
        "17": {"class_type": "SaveImage",
               "inputs": {"filename_prefix": filename_prefix,
                          "images": ["16", 0]}},
    }


def build_kontext_workflow(*, prompt, ref_image_name, seed,
                           unet_name="flux1-dev-kontext_fp8_scaled.safetensors",
                           clip1="clip_l.safetensors",
                           clip2="t5xxl_fp8_e4m3fn_scaled.safetensors",
                           vae_name="ae.safetensors",
                           steps=20, guidance=2.5, cfg=1.0,
                           filename_prefix="bgbank_sample"):
    """
    Mirror API-format dari template resmi ComfyUI flux_kontext_dev_basic
    (subgraph 'Image Edit (Flux.1 Kontext Dev)'), versi single-image:
    LoadImage -> FluxKontextImageScale -> VAEEncode -> ReferenceLatent
    -> FluxGuidance(2.5) -> KSampler(20 steps, cfg 1, euler/simple),
    negative = ConditioningZeroOut. latent KSampler = hasil VAEEncode.
    """
    return {
        "1": {"class_type": "UNETLoader",
              "inputs": {"unet_name": unet_name, "weight_dtype": "default"}},
        "2": {"class_type": "DualCLIPLoader",
              "inputs": {"clip_name1": clip1, "clip_name2": clip2,
                         "type": "flux", "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": vae_name}},
        "20": {"class_type": "LoadImage", "inputs": {"image": ref_image_name}},
        "42": {"class_type": "FluxKontextImageScale",
               "inputs": {"image": ["20", 0]}},
        "22": {"class_type": "VAEEncode",
               "inputs": {"pixels": ["42", 0], "vae": ["3", 0]}},
        "23": {"class_type": "CLIPTextEncode",
               "inputs": {"text": prompt, "clip": ["2", 0]}},
        "25": {"class_type": "ReferenceLatent",
               "inputs": {"conditioning": ["23", 0], "latent": ["22", 0]}},
        "35": {"class_type": "FluxGuidance",
               "inputs": {"conditioning": ["25", 0], "guidance": guidance}},
        "24": {"class_type": "ConditioningZeroOut",
               "inputs": {"conditioning": ["23", 0]}},
        "31": {"class_type": "KSampler",
               "inputs": {"seed": seed, "steps": steps, "cfg": cfg,
                          "sampler_name": "euler", "scheduler": "simple",
                          "denoise": 1.0, "model": ["1", 0],
                          "positive": ["35", 0], "negative": ["24", 0],
                          "latent_image": ["22", 0]}},
        "16": {"class_type": "VAEDecode",
               "inputs": {"samples": ["31", 0], "vae": ["3", 0]}},
        "17": {"class_type": "SaveImage",
               "inputs": {"filename_prefix": filename_prefix,
                          "images": ["16", 0]}},
    }


class FluxClient:
    """Klien ComfyUI minimal untuk workflow FLUX di atas (SaveImage node 17)."""

    def __init__(self, base_url):
        import requests

        self.base = base_url.rstrip("/")
        self.http = requests.Session()
        self.client_id = str(uuid.uuid4())

    def is_alive(self):
        return server_alive(self.base)

    def upload_ref_image(self, path):
        path = Path(path)
        with open(path, "rb") as fh:
            r = self.http.post(
                self.base + "/upload/image",
                files={"image": (path.name, fh, "image/jpeg")},
                data={"type": "input", "overwrite": "true"},
                timeout=120,
            )
        r.raise_for_status()
        return r.json().get("name", path.name)

    def queue(self, workflow):
        r = self.http.post(self.base + "/prompt",
                           json={"prompt": workflow, "client_id": self.client_id},
                           timeout=30)
        r.raise_for_status()
        return r.json()["prompt_id"]

    def wait_and_download(self, prompt_id, timeout_s=900):
        deadline = time.time() + timeout_s
        while time.time() < deadline:
            r = self.http.get(f"{self.base}/history/{prompt_id}", timeout=30)
            r.raise_for_status()
            hist = r.json().get(prompt_id)
            if hist:
                images = hist.get("outputs", {}).get(SAVE_NODE, {}).get("images") or []
                if images:
                    meta = images[0]
                    img = self.http.get(self.base + "/view", params={
                        "filename": meta["filename"],
                        "subfolder": meta.get("subfolder", ""),
                        "type": meta.get("type", "output"),
                    }, timeout=120)
                    img.raise_for_status()
                    return img.content
                if hist.get("status", {}).get("status_str") == "error":
                    raise RuntimeError(f"ComfyUI error: {json.dumps(hist.get('status'))[:500]}")
            time.sleep(2)
        raise TimeoutError(f"menunggu prompt {prompt_id} > {timeout_s}s")


def parse_args():
    ap = argparse.ArgumentParser(description="Sample BGbank dari REFERENSI via FLUX.2 klein i2i.")
    ap.add_argument("--refs-dir", default="/content/BGbank/REFERENSI")
    ap.add_argument("--comfy-dir", default="/content/ComfyUI")
    ap.add_argument("--comfy-url", default="")
    ap.add_argument("--workdir", default="/content/bgbank_samples_work")
    ap.add_argument("--batch-name", default="")
    ap.add_argument("--seed-start", type=int, default=20261228)
    ap.add_argument("--megapixels", type=float, default=0.92,
                    help="Hanya untuk engine klein (FluxKontextImageScale mengatur sendiri untuk kontext).")
    ap.add_argument("--engine", choices=["kontext", "klein"], default="kontext",
                    help="kontext = FLUX.1 Kontext dev 12B (default, terbaik); klein = FLUX.2 klein 4B ringan.")
    ap.add_argument("--steps", type=int, default=20, help="Khusus engine kontext.")
    ap.add_argument("--guidance", type=float, default=3.5, help="FluxGuidance, khusus kontext.")
    ap.add_argument("--only", default="", help="Substring nama file (pisah koma) untuk memfilter job.")
    ap.add_argument("--no-upload", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    # parse_known_args: colab exec menyisipkan arg kernel (-f kernel.json)
    return ap.parse_known_args()[0]


def main():
    args = parse_args()
    refs_dir = Path(args.refs_dir)
    batch_name = wg.slugify(
        args.batch_name or datetime.now().strftime("sample_refs_%Y%m%d_%H%M%S"))
    comfy_url = args.comfy_url or wg.env("COMFYUI_URL", "http://127.0.0.1:8188")
    unet_name = wg.env("BG_FLUX_UNET", "flux-2-klein-4b-Q8_0.gguf")
    clip_name = wg.env("BG_FLUX_CLIP", "qwen_3_4b.safetensors")
    vae_name = wg.env("BG_FLUX_VAE", "flux2-vae.safetensors")

    jobs = JOBS
    only_arg = args.only or wg.env("SAMPLE_ONLY", "")
    if only_arg:
        keys = [k.strip().lower() for k in only_arg.split(",") if k.strip()]
        jobs = [j for j in jobs if any(k in j[0].lower() for k in keys)]

    def make_workflow(prompt, fname, seed):
        if args.engine == "kontext":
            return build_kontext_workflow(
                prompt=prompt, ref_image_name=fname, seed=seed,
                unet_name=wg.env("BG_KONTEXT_UNET", "flux1-dev-kontext_fp8_scaled.safetensors"),
                clip1=wg.env("BG_KONTEXT_CLIP1", "clip_l.safetensors"),
                clip2=wg.env("BG_KONTEXT_CLIP2", "t5xxl_fp8_e4m3fn_scaled.safetensors"),
                vae_name=wg.env("BG_KONTEXT_VAE", "ae.safetensors"),
                steps=args.steps, guidance=args.guidance,
                filename_prefix=batch_name)
        return build_flux_workflow(
            prompt=prompt, ref_image_name=fname, seed=seed,
            megapixels=args.megapixels, unet_name=unet_name,
            clip_name=clip_name, vae_name=vae_name,
            filename_prefix=batch_name)

    model_label = (wg.env("BG_KONTEXT_UNET", "flux1-dev-kontext_fp8_scaled.safetensors")
                   if args.engine == "kontext" else unet_name)

    planned = []
    for i, (fname, template_name, prompt, category, variant) in enumerate(jobs):
        seed = args.seed_start + i
        ref_slug = wg.slugify(Path(fname).stem)[:44]
        filename = f"{batch_name}_{ref_slug}_{variant}_{seed}.webp"
        planned.append({
            "file": fname, "template": template_name, "category": category,
            "variant": variant, "seed": seed, "output": filename,
            "model_name": model_label,
            "workflow": make_workflow(prompt, fname, seed),
            "prompt": prompt,
        })

    if args.dry_run:
        print(json.dumps({
            "dry_run": True, "batch_name": batch_name, "jobs": [
                {k: v for k, v in p.items() if k != "workflow"} for p in planned],
            "workflow_nodes": sorted(planned[0]["workflow"], key=int) if planned else [],
            "first_workflow": planned[0]["workflow"] if planned else None,
        }, ensure_ascii=False, indent=2))
        print("[dry-run] tidak ada network, tidak ada upload.", file=sys.stderr)
        return

    # ---------------- mode sungguhan ----------------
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
        print("[server] ComfyUI belum aktif — menjalankan via setup_flux...", flush=True)
        start_server(Path(args.comfy_dir), comfy_url)
    comfy = FluxClient(comfy_url)
    if not comfy.is_alive():
        raise SystemExit(
            "ERROR: ComfyUI tidak menjawab. Jalankan dulu: setup_flux.py (di Colab).")

    uploader = None
    if not args.no_upload:
        missing = [k for k in ("HF_TOKEN", "HF_USERNAME", "SUPABASE_URL",
                               "SUPABASE_SERVICE_ROLE_KEY") if not env_values.get(k)]
        if missing:
            raise SystemExit("ERROR: env belum lengkap: " + ", ".join(missing) +
                             " — isi via --env colab exec atau .env, atau pakai --no-upload.")
        uploader = wg.BatchUploader(env_values=env_values,
                                    upload_every=max(1, len(planned)), workdir=workdir)
        uploader.start()

    print(f"[start] batch={batch_name} jobs={len(planned)} engine={args.engine} model={model_label}", flush=True)
    ok = failed = 0
    for idx, job in enumerate(planned):
        ref_path = refs_dir / job["file"]
        if not ref_path.is_file():
            failed += 1
            print(f"[{idx+1}/{len(planned)}] SKIP file tidak ada: {ref_path}", flush=True)
            continue
        try:
            uploaded_name = comfy.upload_ref_image(ref_path)
            job["workflow"]["20"]["inputs"]["image"] = uploaded_name
            prompt_id = comfy.queue(job["workflow"])
            png_bytes = comfy.wait_and_download(prompt_id)
        except Exception as exc:
            failed += 1
            print(f"[{idx+1}/{len(planned)}] GAGAL {job['file']}: {exc}", flush=True)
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
                "notes": (f"Sample {args.engine} i2i dari REFERENSI {job['file']} "
                          f"— template {job['template']} (playbook TSB)."),
                "prompt": job["prompt"],
                "negative_prompt": None,
                "seed": job["seed"],
                "model_name": job["model_name"],
                "ref_image": job["file"],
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
