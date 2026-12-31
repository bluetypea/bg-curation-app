#!/usr/bin/env python3
"""
worker_generate.py — generator BG 4K di Google Colab (ComfyUI headless API).

Alur per gambar (PRD §3D):
  1. Antre prompt ke ComfyUI lokal (127.0.0.1:8188).
     - Mode ref  : foto refs/ → DepthAnything preprocessor → ControlNet Depth
                   (proporsi rumah Indonesia tetap realistis).
     - Mode t2i  : EmptyLatent langsung (tanpa referensi).
  2. Base generate 1344x768 (16:9) → ESRGAN x4 (opsional) → crop 3840x2160.
  3. Post-process Pillow: 4K WebP q95 + Thumbnail 480px WebP q75.
     Progress di-print setiap 1 gambar selesai (flush) — penting agar
     tidak kena timeout CLI 30 detik.
  4. Background thread: setiap --upload-every gambar (default 25),
     upload folder 4K ke HF bg-drafts (commit per kategori/batch),
     upload thumbnail ke Supabase Storage, lalu INSERT baris `assets`.
     Kegagalan upload dicatat ke failed_manifest.jsonl — file lokal
     TIDAK dihapus supaya bisa di-retry manual.

File ini sengaja self-contained (hanya butuh folder colab_worker/ +
prompt.py + env) supaya mudah dijalankan/di-upload ke Colab.

Contoh:
  # di Colab, setelah setup_comfy.py --start-server:
  !python colab_worker/worker_generate.py --dry-run
  !python colab_worker/worker_generate.py --count 5 --mode ref        # tes awal
  !python colab_worker/worker_generate.py --count 100 --categories ruko,warung --times malam,sore
"""
import argparse
import io
import json
import os
import queue
import random
import re
import shutil
import sys
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import prompts as prompt_bank  # noqa: E402

TARGET_W, TARGET_H = 3840, 2160  # 4K UHD 16:9
SAVE_NODE_ID = "10"


# ----------------------------------------------------------------------
# Env kecil (tanpa dependensi): cari .env di root repo / cwd / /content
# ----------------------------------------------------------------------
def load_env_file():
    candidates = [
        Path(__file__).resolve().parent.parent / ".env",
        Path.cwd() / ".env",
        Path("/content/BGbank/.env"),
    ]
    for path in candidates:
        if path.is_file():
            for raw in path.read_text(encoding="utf-8").splitlines():
                line = raw.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                if line.startswith("export "):
                    line = line[len("export "):].lstrip()
                key, _, val = line.partition("=")
                os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))
            return path
    return None


def env(name, default=""):
    return os.environ.get(name, default)


# ----------------------------------------------------------------------
# Workflow builder (murni, tanpa network — bisa dites & di-dry-run)
# ----------------------------------------------------------------------
def build_workflow(*, prompt, negative_prompt, seed, model_name,
                   ref_image_name=None, controlnet_name="sdxl-depth.safetensors",
                   controlnet_strength=0.8, width=1344, height=768,
                   steps=30, cfg=6.5, upscaler_name=None,
                   filename_prefix="bgbank"):
    """Bangun workflow ComfyUI API-format untuk satu gambar."""
    wf = {
        "1": {"class_type": "CheckpointLoaderSimple",
              "inputs": {"ckpt_name": model_name}},
        "2": {"class_type": "CLIPTextEncode",
              "inputs": {"text": prompt, "clip": ["1", 1]}},
        "3": {"class_type": "CLIPTextEncode",
              "inputs": {"text": negative_prompt, "clip": ["1", 1]}},
        "4": {"class_type": "EmptyLatentImage",
              "inputs": {"width": width, "height": height, "batch_size": 1}},
    }

    positive, negative = ["2", 0], ["3", 0]
    if ref_image_name:
        wf["11"] = {"class_type": "LoadImage",
                    "inputs": {"image": ref_image_name}}
        wf["12"] = {"class_type": "DepthAnythingPreprocessor",
                    "inputs": {"image": ["11", 0],
                               "ckpt_name": "depth_anything_vitl14.pth",
                               "resolution": 512}}
        wf["13"] = {"class_type": "ControlNetLoader",
                    "inputs": {"controlnet_name": controlnet_name}}
        wf["14"] = {"class_type": "ControlNetApplyAdvanced",
                    "inputs": {"positive": positive, "negative": negative,
                               "control_net": ["13", 0], "image": ["12", 0],
                               "strength": controlnet_strength,
                               "start_percent": 0.0, "end_percent": 1.0}}
        positive, negative = ["14", 0], ["14", 1]

    wf["5"] = {"class_type": "KSampler",
               "inputs": {"seed": seed, "steps": steps, "cfg": cfg,
                          "sampler_name": "dpmpp_2m", "scheduler": "karras",
                          "denoise": 1.0, "model": ["1", 0],
                          "positive": positive, "negative": negative,
                          "latent_image": ["4", 0]}}
    wf["6"] = {"class_type": "VAEDecode",
               "inputs": {"samples": ["5", 0], "vae": ["1", 2]}}

    last_image = ["6", 0]
    if upscaler_name:
        wf["7"] = {"class_type": "UpscaleModelLoader",
                   "inputs": {"model_name": upscaler_name}}
        wf["8"] = {"class_type": "ImageUpscaleWithModel",
                   "inputs": {"upscale_model": ["7", 0], "image": ["6", 0]}}
        wf["9"] = {"class_type": "ImageScale",
                   "inputs": {"image": ["8", 0], "upscale_method": "lanczos",
                              "width": TARGET_W, "height": TARGET_H,
                              "crop": "center"}}
        last_image = ["9", 0]

    wf[SAVE_NODE_ID] = {"class_type": "SaveImage",
                        "inputs": {"filename_prefix": filename_prefix,
                                   "images": last_image}}
    return wf


# ----------------------------------------------------------------------
# Klien ComfyUI HTTP
# ----------------------------------------------------------------------
class ComfyClient:
    def __init__(self, base_url):
        import requests

        self.base = base_url.rstrip("/")
        self.http = requests.Session()
        self.client_id = str(uuid.uuid4())

    def is_alive(self):
        try:
            r = self.http.get(self.base + "/system_stats", timeout=5)
            return r.status_code == 200
        except Exception:
            return False

    def queue(self, workflow):
        r = self.http.post(
            self.base + "/prompt",
            json={"prompt": workflow, "client_id": self.client_id},
            timeout=30,
        )
        r.raise_for_status()
        return r.json()["prompt_id"]

    def wait_and_download(self, prompt_id, timeout_s=900):
        deadline = time.time() + timeout_s
        while time.time() < deadline:
            r = self.http.get(f"{self.base}/history/{prompt_id}", timeout=30)
            r.raise_for_status()
            hist = r.json().get(prompt_id)
            if hist:
                outputs = hist.get("outputs", {}).get(SAVE_NODE_ID, {})
                images = outputs.get("images") or []
                if images:
                    meta = images[0]
                    params = {
                        "filename": meta["filename"],
                        "subfolder": meta.get("subfolder", ""),
                        "type": meta.get("type", "output"),
                    }
                    img = self.http.get(self.base + "/view", params=params, timeout=120)
                    img.raise_for_status()
                    return img.content
                status = hist.get("status", {})
                if status.get("status_str") == "error":
                    raise RuntimeError(f"ComfyUI error: {json.dumps(status)[:500]}")
            time.sleep(2)
        raise TimeoutError(f"menunggu prompt {prompt_id} > {timeout_s}s")

    def upload_ref_image(self, path):
        """Upload foto referensi ke folder input ComfyUI; kembalikan namanya."""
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


# ----------------------------------------------------------------------
# Post-process: PNG → 4K WebP q95 + thumbnail 480px WebP q75
# ----------------------------------------------------------------------
def postprocess(png_bytes, out_4k_path, out_thumb_path):
    from PIL import Image, ImageFilter

    img = Image.open(io.BytesIO(png_bytes)).convert("RGB")

    # center-crop ke rasio 16:9 lalu resize 3840x2160
    target_ratio = TARGET_W / TARGET_H
    w, h = img.size
    ratio = w / h
    if ratio > target_ratio:
        new_w = int(h * target_ratio)
        left = (w - new_w) // 2
        img = img.crop((left, 0, left + new_w, h))
    else:
        new_h = int(w / target_ratio)
        top = (h - new_h) // 2
        img = img.crop((0, top, w, top + new_h))
    if img.size != (TARGET_W, TARGET_H):
        img = img.resize((TARGET_W, TARGET_H), Image.LANCZOS)

    out_4k_path = Path(out_4k_path)
    out_4k_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(out_4k_path), "WEBP", quality=95, method=4)

    thumb = img.resize((480, 270), Image.LANCZOS)
    thumb = thumb.filter(ImageFilter.UnsharpMask(radius=2, percent=60, threshold=3))
    out_thumb_path = Path(out_thumb_path)
    out_thumb_path.parent.mkdir(parents=True, exist_ok=True)
    thumb.save(str(out_thumb_path), "WEBP", quality=75, method=4)


# ----------------------------------------------------------------------
# Supabase REST mini (service_role) — hanya untuk worker
# ----------------------------------------------------------------------
class SupabaseAdmin:
    def __init__(self, base_url, service_key, bucket):
        self.base = base_url.rstrip("/")
        self.key = service_key
        self.bucket = bucket

    def _headers(self, extra=None):
        h = {"apikey": self.key, "Authorization": f"Bearer {self.key}"}
        if extra:
            h.update(extra)
        return h

    def storage_upload(self, path, data_bytes):
        import requests

        r = requests.post(
            f"{self.base}/storage/v1/object/{self.bucket}/{path}",
            data=data_bytes,
            headers=self._headers({"Content-Type": "image/webp", "x-upsert": "true"}),
            timeout=120,
        )
        r.raise_for_status()

    def insert_asset(self, row):
        import requests

        r = requests.post(
            f"{self.base}/rest/v1/assets",
            json=row,
            headers=self._headers({
                "Content-Type": "application/json",
                # Tanpa Prefer ini PostgREST membalas body KOSONG (201) —
                # .json() akan crash "Expecting value: line 1 column 1".
                "Prefer": "return=representation",
            }),
            timeout=60,
        )
        r.raise_for_status()
        text = r.text.strip()
        if not text:
            return None
        try:
            return r.json()
        except Exception:
            # RequestsJSONDecodeError (simplejson) tidak selalu subclass ValueError;
            # respons non-JSON dari gateway: insert sudah sukses bila status 2xx.
            return None


# ----------------------------------------------------------------------
# Background uploader: batch 20–30 → HF bg-drafts + Supabase
# ----------------------------------------------------------------------
class BatchUploader(threading.Thread):
    def __init__(self, *, env_values, upload_every, workdir):
        super().__init__(daemon=True, name="bgbank-uploader")
        self.q = queue.Queue()
        self.upload_every = upload_every
        self.workdir = Path(workdir)
        self.hf_token = env_values["HF_TOKEN"]
        self.draft_repo = env_values["HF_DRAFT_REPO"]
        self.sb = SupabaseAdmin(
            env_values["SUPABASE_URL"],
            env_values["SUPABASE_SERVICE_ROLE_KEY"],
            env_values.get("SUPABASE_THUMB_BUCKET", "thumbnails"),
        )
        self.done_count = 0
        self.failed_count = 0
        self._batch = []

    def add(self, job):
        # Isi kolom taksonomi (kind/theme/subtag/waktu/ukuran) bila belum ada,
        # supaya semua script yang lewat BatchUploader otomatis terisi.
        try:
            from bg_taxonomy import enrich_row
            enrich_row(job["row"])
        except Exception as exc:  # jangan gagalkan generate gara-gara taksonomi
            print(f"[taxonomy] gagal mengisi kolom taksonomi: {exc}", flush=True)
        self.q.put(job)

    def finish(self):
        self.q.put(None)
        self.join()

    def run(self):
        from huggingface_hub import HfApi

        self.hf = HfApi(token=self.hf_token)
        while True:
            item = self.q.get()
            if item is None:
                break
            self._batch.append(item)
            if len(self._batch) >= self.upload_every:
                self._flush()
        if self._batch:
            self._flush()

    def _flush(self):
        batch, self._batch = self._batch, []
        if not batch:
            return
        batch_name = batch[0]["row"]["batch_name"]
        staging = self.workdir / "staging" / batch_name
        try:
            categories = {}
            for job in batch:
                row = job["row"]
                # Staging harus langsung berisi file di folder kategori:
                # path_in_repo di upload_folder menambahkan <category>/<batch>,
                # jadi dest cukup staging/<category>/<filename> agar tidak dobel.
                dest = staging / row["category"] / Path(row["hf_draft_path"]).name
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(job["file_4k"], dest)
                categories.setdefault(row["category"], []).append(job)

            for category, jobs in categories.items():
                self.hf.upload_folder(
                    folder_path=str(staging / category),
                    path_in_repo=f"{category}/{batch_name}",
                    repo_id=self.draft_repo,
                    repo_type="dataset",
                    commit_message=f"{batch_name}: {len(jobs)} gambar kategori {category}",
                    create_pr=False,
                )
                print(f"[upload] {len(jobs)} file → {self.draft_repo}:{category}/{batch_name}",
                      flush=True)

            for job in batch:
                row = job["row"]
                thumb_bytes = Path(job["file_thumb"]).read_bytes()
                self.sb.storage_upload(row["thumb_path"], thumb_bytes)
                self.sb.insert_asset(row)
                self.done_count += 1
            print(f"[upload] batch {batch_name} selesai: {len(batch)} aset masuk Supabase",
                  flush=True)
            shutil.rmtree(staging, ignore_errors=True)
        except Exception as exc:  # guardrail: jangan hilangkan batch
            import traceback
            traceback.print_exc()
            self.failed_count += len(batch)
            manifest = self.workdir / "failed_manifest.jsonl"
            self.workdir.mkdir(parents=True, exist_ok=True)
            with open(manifest, "a", encoding="utf-8") as fh:
                for job in batch:
                    fh.write(json.dumps({
                        "error": str(exc),
                        "row": {k: v for k, v in job["row"].items() if k != "workflow_json"},
                        "file_4k": str(job["file_4k"]),
                        "file_thumb": str(job["file_thumb"]),
                    }, ensure_ascii=False) + "\n")
            print(f"[upload][ERROR] batch {batch_name} gagal: {exc}\n"
                  f"  file lokal dipertahankan, tercatat di {manifest}", flush=True)


# ----------------------------------------------------------------------
# Referensi
# ----------------------------------------------------------------------
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}


def collect_refs(refs_dir):
    """dict kategori → list[Path] foto di refs/<kategori>/."""
    refs_dir = Path(refs_dir)
    result = {}
    if refs_dir.is_dir():
        for cat_dir in sorted(p for p in refs_dir.iterdir() if p.is_dir()):
            files = [p for p in sorted(cat_dir.iterdir())
                     if p.is_file() and p.suffix.lower() in IMAGE_EXTS]
            if files:
                result[cat_dir.name] = files
    return result


def download_refs(refs_dir, repo_id, token):
    from huggingface_hub import snapshot_download

    print(f"[refs] mengunduh {repo_id} → {refs_dir}")
    snapshot_download(
        repo_id=repo_id, repo_type="dataset",
        local_dir=str(refs_dir), token=token or None,
        allow_patterns=["**/*.jpg", "**/*.jpeg", "**/*.png", "**/*.webp"],
    )


# ----------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------
def parse_args():
    ap = argparse.ArgumentParser(description="Generate BG Indonesia 4K via ComfyUI Colab.")
    ap.add_argument("--count", type=int, default=5, help="Jumlah gambar (tes awal: 5).")
    ap.add_argument("--categories", default="kampung,perumahan,ruko,warung")
    ap.add_argument("--times", default="siang,sore,malam")
    ap.add_argument("--mode", choices=["ref", "t2i"], default="ref")
    ap.add_argument("--batch-name", default="",
                    help="Default: batch_YYYYMMDD_HHMMSS")
    ap.add_argument("--seed-start", type=int, default=None,
                    help="Seed awal (default acak). Dipakai ulang untuk reproduksi.")
    ap.add_argument("--width", type=int, default=1344)
    ap.add_argument("--height", type=int, default=768)
    ap.add_argument("--steps", type=int, default=30)
    ap.add_argument("--cfg", type=float, default=6.5)
    ap.add_argument("--controlnet-strength", type=float, default=0.8)
    ap.add_argument("--no-upscaler", action="store_true", help="Lewati ESRGAN (Pillow saja).")
    ap.add_argument("--comfy-url", default="")
    ap.add_argument("--refs-dir", default="")
    ap.add_argument("--workdir", default="")
    ap.add_argument("--upload-every", type=int, default=25)
    ap.add_argument("--timeout-per-image", type=int, default=900)
    ap.add_argument("--download-refs", action="store_true",
                    help="Unduh refs dari HF bg-refs dulu (jika refs/ lokal kosong).")
    ap.add_argument("--no-upload", action="store_true",
                    help="Generate saja, tanpa upload HF/Supabase (tes lokal Colab).")
    ap.add_argument("--dry-run", action="store_true",
                    help="Cetak rencana job + contoh workflow, tanpa network.")
    return ap.parse_args()


def slugify(text):
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", text).strip("_") or "bgbank"


def main():
    args = parse_args()
    here = Path(__file__).resolve().parent
    repo_root = here.parent

    categories = [c.strip() for c in args.categories.split(",") if c.strip()]
    times = [t.strip() for t in args.times.split(",") if t.strip()]
    batch_name = slugify(args.batch_name or datetime.now().strftime("batch_%Y%m%d_%H%M%S"))
    base_seed = args.seed_start if args.seed_start is not None else random.randrange(0, 2**31)

    plan = prompt_bank.build_plan(categories, times, args.count, mode=args.mode)
    for i, job in enumerate(plan):
        job["seed"] = base_seed + i

    model_name = env("BG_CKPT_NAME", "RealVisXL_V5.0_fp16.safetensors")
    controlnet_name = env("BG_CONTROLNET_NAME", "sdxl-depth.safetensors")
    upscaler_name = None if args.no_upscaler else env("BG_UPSCALER_NAME", "RealESRGAN_x4plus.pth")

    filename0 = f"{batch_name}_{plan[0]['category']}_{plan[0]['time']}_{plan[0]['seed']:08d}.webp"
    example_wf = build_workflow(
        prompt=plan[0]["prompt"], negative_prompt=plan[0]["negative_prompt"],
        seed=plan[0]["seed"], model_name=model_name,
        ref_image_name="CONTOH_REF.jpg" if args.mode == "ref" else None,
        controlnet_name=controlnet_name, controlnet_strength=args.controlnet_strength,
        width=args.width, height=args.height, steps=args.steps, cfg=args.cfg,
        upscaler_name=upscaler_name, filename_prefix=batch_name,
    )

    if args.dry_run:
        print(json.dumps({
            "dry_run": True,
            "batch_name": batch_name,
            "count": len(plan),
            "mode": args.mode,
            "model_name": model_name,
            "jobs": [
                {
                    "category": j["category"], "time": j["time"],
                    "variant": j["variant"], "seed": j["seed"],
                    "prompt": j["prompt"][:160] + "…",
                    "output_4k": f"{j['category']}/{batch_name}/"
                                 f"{batch_name}_{j['category']}_{j['time']}_{j['seed']:08d}.webp",
                }
                for j in plan
            ],
            "example_workflow_nodes": sorted(example_wf.keys(), key=lambda x: int(x)),
            "example_workflow_first_job": example_wf,
        }, ensure_ascii=False, indent=2))
        print("[dry-run] tidak ada network, tidak ada upload.", file=sys.stderr)
        return

    # ---------------- mode sungguhan ----------------
    load_env_file()
    comfy_url = args.comfy_url or env("COMFYUI_URL", "http://127.0.0.1:8188")
    refs_dir = args.refs_dir or str(repo_root / "refs")
    workdir = Path(args.workdir or ("/content/bgbank_work" if Path("/content").is_dir()
                                     else str(here / "output")))
    out4k_dir = workdir / "4k"
    thumb_dir = workdir / "thumbs"
    out4k_dir.mkdir(parents=True, exist_ok=True)
    thumb_dir.mkdir(parents=True, exist_ok=True)

    env_values = {
        "HF_TOKEN": env("HF_TOKEN"),
        "HF_USERNAME": env("HF_USERNAME"),
        "SUPABASE_URL": env("SUPABASE_URL"),
        "SUPABASE_SERVICE_ROLE_KEY": env("SUPABASE_SERVICE_ROLE_KEY"),
        "SUPABASE_THUMB_BUCKET": env("SUPABASE_THUMB_BUCKET", "thumbnails"),
    }
    draft_repo = env("HF_DRAFT_REPO") or (
        f"{env_values['HF_USERNAME']}/bg-drafts" if env_values["HF_USERNAME"] else "")
    env_values["HF_DRAFT_REPO"] = draft_repo

    refs_by_cat = collect_refs(refs_dir)
    if args.download_refs and not refs_by_cat:
        refs_repo = env("HF_REFS_REPO") or (
            f"{env_values['HF_USERNAME']}/bg-refs" if env_values["HF_USERNAME"] else "")
        if refs_repo:
            download_refs(refs_dir, refs_repo, env_values["HF_TOKEN"])
            refs_by_cat = collect_refs(refs_dir)

    comfy = ComfyClient(comfy_url)
    if not comfy.is_alive():
        raise SystemExit(
            f"ERROR: ComfyUI tidak menjawab di {comfy_url}.\n"
            "Jalankan dulu di Colab:  !python colab_worker/setup_comfy.py --start-server"
        )

    uploader = None
    if not args.no_upload:
        missing = [k for k in ("HF_TOKEN", "HF_USERNAME", "SUPABASE_URL",
                               "SUPABASE_SERVICE_ROLE_KEY") if not env_values.get(k)]
        if missing:
            raise SystemExit(
                "ERROR: env belum lengkap: " + ", ".join(missing) +
                " — isi .env / Colab Secrets, atau pakai --no-upload untuk tes generate."
            )
        uploader = BatchUploader(env_values=env_values,
                                 upload_every=args.upload_every, workdir=workdir)
        uploader.start()

    print(f"[start] batch={batch_name} count={len(plan)} mode={args.mode} "
          f"seed_start={base_seed}", flush=True)
    uploaded_refs = {}
    ok = 0
    failed = 0

    for idx, job in enumerate(plan):
        category, time_of_day, seed = job["category"], job["time"], job["seed"]
        filename = f"{batch_name}_{category}_{time_of_day}_{seed:08d}.webp"

        # tentukan foto referensi (mode ref)
        ref_path = None
        ref_name_for_wf = None
        if args.mode == "ref":
            candidates = refs_by_cat.get(category) or [
                p for files in refs_by_cat.values() for p in files
            ]
            if candidates:
                ref_path = candidates[idx % len(candidates)]
                if str(ref_path) not in uploaded_refs:
                    uploaded_refs[str(ref_path)] = comfy.upload_ref_image(ref_path)
                ref_name_for_wf = uploaded_refs[str(ref_path)]
            else:
                print(f"[ref] tidak ada foto di {refs_dir}/{category} — "
                      "job ini fallback ke T2I.", flush=True)

        workflow = build_workflow(
            prompt=job["prompt"], negative_prompt=job["negative_prompt"],
            seed=seed, model_name=model_name, ref_image_name=ref_name_for_wf,
            controlnet_name=controlnet_name,
            controlnet_strength=args.controlnet_strength,
            width=args.width, height=args.height, steps=args.steps, cfg=args.cfg,
            upscaler_name=upscaler_name, filename_prefix=batch_name,
        )

        try:
            prompt_id = comfy.queue(workflow)
            png_bytes = comfy.wait_and_download(prompt_id, args.timeout_per_image)
        except Exception as exc:
            failed += 1
            print(f"[{idx + 1}/{len(plan)}] GAGAL {filename}: {exc}", flush=True)
            continue

        file_4k = out4k_dir / filename
        file_thumb = thumb_dir / filename
        postprocess(png_bytes, file_4k, file_thumb)
        ok += 1
        print(f"[{idx + 1}/{len(plan)}] OK {filename} "
              f"({file_4k.stat().st_size / 1024:.0f} KB)",
              flush=True)

        if uploader is not None:
            row = {
                "batch_name": batch_name,
                "category": category,
                "status": "draft",
                "rating": None,
                "notes": None,
                "prompt": job["prompt"],
                "negative_prompt": job["negative_prompt"],
                "seed": seed,
                "model_name": model_name,
                "ref_image": ref_path.name if ref_path else None,
                "workflow_json": workflow,
                "hf_draft_path": f"{category}/{batch_name}/{filename}",
                "hf_perm_path": None,
                "thumb_path": f"{category}/{batch_name}/{filename}",
            }
            uploader.add({"row": row, "file_4k": str(file_4k),
                          "file_thumb": str(file_thumb)})

    if uploader is not None:
        print("[upload] menunggu background uploader selesai…", flush=True)
        uploader.finish()

    print(f"[selesai] batch={batch_name} berhasil={ok} gagal={failed}" +
          (f" terupload={uploader.done_count} gagal_upload={uploader.failed_count}"
           if uploader else " (no-upload)") +
          f" workdir={workdir}", flush=True)
    print("[catatan] Hemat CU: hentikan runtime Colab sekarang "
          "(colab stop / Runtime → Disconnect).", flush=True)


if __name__ == "__main__":
    main()
