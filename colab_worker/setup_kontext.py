#!/usr/bin/env python3
"""
setup_kontext.py — setup ComfyUI + FLUX.1 Kontext dev (12B) di Colab.

Model terbaik untuk edit BG ilustrasi (siang->malam pixel-aligned, gaya
dipertahankan) menurut tes playbook TSB & dokumentasi resmi ComfyUI.
File di bawah diverifikasi ada di HF (non-gated):

  diffusion_models/flux1-dev-kontext_fp8_scaled.safetensors  (11.09 GB)
      Comfy-Org/flux1-kontext-dev_ComfyUI, split_files/diffusion_models/
  text_encoders/clip_l.safetensors + t5xxl_fp8_e4m3fn_scaled.safetensors
      comfyanonymous/flux_text_encoders
  vae/ae.safetensors
      Comfy-Org/Lumina_Image_2.0_Repackaged, split_files/vae/

Tidak perlu ComfyUI-GGUF (model native safetensors) dan tidak perlu
custom node tambahan — FluxKontextImageScale/DualCLIPLoader/FluxGuidance
sudah core di ComfyUI terbaru.

Jalankan di Colab (google-colab-cli): colab exec --timeout 0 -f setup_kontext.py
Server otomatis dijalankan di 127.0.0.1:8188 kecuali --no-server.
"""
import argparse
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

COMFY_REPO = "https://github.com/Comfy-Org/ComfyUI.git"

# (repo_id, filename di repo HF, folder tujuan relatif ComfyUI, nama lokal)
MODELS = [
    ("Comfy-Org/flux1-kontext-dev_ComfyUI",
     "split_files/diffusion_models/flux1-dev-kontext_fp8_scaled.safetensors",
     "models/diffusion_models", "flux1-dev-kontext_fp8_scaled.safetensors"),
    ("comfyanonymous/flux_text_encoders", "clip_l.safetensors",
     "models/text_encoders", "clip_l.safetensors"),
    ("comfyanonymous/flux_text_encoders", "t5xxl_fp8_e4m3fn_scaled.safetensors",
     "models/text_encoders", "t5xxl_fp8_e4m3fn_scaled.safetensors"),
    ("Comfy-Org/Lumina_Image_2.0_Repackaged", "split_files/vae/ae.safetensors",
     "models/vae", "ae.safetensors"),
]


def run(cmd, **kw):
    print("\n$ " + " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True, **kw)


def git_clone_or_update(url, dest):
    dest = Path(dest)
    if (dest / ".git").is_dir():
        print(f"[info] update {dest} ...", flush=True)
        run(["git", "-C", str(dest), "pull", "--ff-only"])
    else:
        run(["git", "clone", "--depth", "1", url, str(dest)])


def download_one(repo_id, filename, dst):
    dst = Path(dst)
    if dst.is_file() and dst.stat().st_size > 10_000_000:
        print(f"[ok] sudah ada: {dst} ({dst.stat().st_size / 1e9:.2f} GB)", flush=True)
        return
    from huggingface_hub import hf_hub_download

    print(f"[download] {repo_id}/{filename} -> {dst}", flush=True)
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = hf_hub_download(repo_id=repo_id, filename=filename,
                          token=os.environ.get("HF_TOKEN") or None)
    shutil.copy2(tmp, dst)
    print(f"[ok] {dst} ({dst.stat().st_size / 1e9:.2f} GB)", flush=True)


def server_alive(url="http://127.0.0.1:8188"):
    try:
        with urllib.request.urlopen(url + "/system_stats", timeout=5) as r:
            return r.status == 200
    except Exception:
        return False


def start_server(comfy_dir, url="http://127.0.0.1:8188"):
    if server_alive(url):
        print("[server] ComfyUI sudah aktif.", flush=True)
        return None
    print("[server] menjalankan ComfyUI headless ...", flush=True)
    proc = subprocess.Popen(
        [sys.executable, "main.py", "--listen", "127.0.0.1", "--port", "8188",
         "--disable-auto-launch"],
        cwd=str(comfy_dir),
    )
    for _ in range(60):
        if server_alive(url):
            print(f"[server] ComfyUI aktif (PID={proc.pid}).", flush=True)
            return proc
        time.sleep(3)
    print("[server] belum menjawab — cek log ComfyUI di atas.", flush=True)
    return proc


def main():
    ap = argparse.ArgumentParser(description="Setup ComfyUI + FLUX.1 Kontext dev di Colab.")
    ap.add_argument("--comfy-dir", default="/content/ComfyUI")
    ap.add_argument("--skip-download", action="store_true")
    ap.add_argument("--no-server", action="store_true")
    # parse_known_args: colab exec menyisipkan arg kernel (-f kernel.json)
    args, _unknown = ap.parse_known_args()

    comfy_dir = Path(args.comfy_dir)
    git_clone_or_update(COMFY_REPO, comfy_dir)
    run([sys.executable, "-m", "pip", "install", "-q", "-r",
         str(comfy_dir / "requirements.txt")])

    for repo_id, filename, subdir, local_name in MODELS:
        target = comfy_dir / subdir / local_name
        if args.skip_download:
            print(f"[skip] {target}", flush=True)
        else:
            download_one(repo_id, filename, target)

    print("\n[selesai] ComfyUI + FLUX.1 Kontext dev siap di", comfy_dir, flush=True)
    for _repo, _fn, subdir, local_name in MODELS:
        p = comfy_dir / subdir / local_name
        print(f"  - {p}  {'OK' if p.is_file() else 'BELUM ADA'}", flush=True)

    if not args.no_server:
        start_server(comfy_dir)


if __name__ == "__main__":
    main()
