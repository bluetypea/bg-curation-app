#!/usr/bin/env python3
"""
setup_flux.py — setup ComfyUI + FLUX.2 [klein] 4B di Colab untuk sample BGbank.

Mengikuti resep notebook TSB yang sudah terbukti (ComfyUI_TSB_Agent1_Colab.ipynb,
preset gguf_q8_resmi_clip, tanpa token HF):

  1. Clone ComfyUI (Comfy-Org) + pip install requirements.
  2. Clone custom node ComfyUI-GGUF (city96) + requirements-nya.
  3. Download model (semua non-gated):
       diffusion_models/flux-2-klein-4b-Q8_0.gguf   (unsloth/FLUX.2-klein-4B-GGUF)
       text_encoders/qwen_3_4b.safetensors          (Comfy-Org/flux2-klein)
       vae/flux2-vae.safetensors                    (Comfy-Org/flux2-dev)
  4. Jalankan server headless di 127.0.0.1:8188 (default AKTIF; --no-server
     untuk melewati). Server adalah proses anak sesi Colab yang sama,
     jadi tetap hidup selama sesi/runtime-nya hidup.

Jalankan di Colab (via google-colab-cli: colab exec --timeout 0 -f setup_flux.py).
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
GGUF_REPO = "https://github.com/city96/ComfyUI-GGUF.git"

# (repo_id, filename di repo HF, folder tujuan relatif ComfyUI, nama lokal)
MODELS = [
    ("unsloth/FLUX.2-klein-4B-GGUF", "flux-2-klein-4b-Q8_0.gguf",
     "models/diffusion_models", "flux-2-klein-4b-Q8_0.gguf"),
    ("Comfy-Org/flux2-klein", "split_files/text_encoders/qwen_3_4b.safetensors",
     "models/text_encoders", "qwen_3_4b.safetensors"),
    ("Comfy-Org/flux2-dev", "split_files/vae/flux2-vae.safetensors",
     "models/vae", "flux2-vae.safetensors"),
    # Upscaler untuk deliverable 4K yang tajam (bukan Lanczos polos):
    ("schwgHao/RealESRGAN_x4plus", "RealESRGAN_x4plus.pth",
     "models/upscale_models", "RealESRGAN_x4plus.pth"),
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
    ap = argparse.ArgumentParser(description="Setup ComfyUI + FLUX.2 klein di Colab.")
    ap.add_argument("--comfy-dir", default="/content/ComfyUI")
    ap.add_argument("--skip-download", action="store_true")
    ap.add_argument("--no-server", action="store_true",
                    help="Jangan jalankan server ComfyUI setelah setup.")
    args, _unknown = ap.parse_known_args()  # toleran arg kernel colab exec (-f kernel.json)

    comfy_dir = Path(args.comfy_dir)
    git_clone_or_update(COMFY_REPO, comfy_dir)
    run([sys.executable, "-m", "pip", "install", "-q", "-r",
         str(comfy_dir / "requirements.txt")])

    gguf_dir = comfy_dir / "custom_nodes" / "ComfyUI-GGUF"
    git_clone_or_update(GGUF_REPO, gguf_dir)
    run([sys.executable, "-m", "pip", "install", "-q", "-r",
         str(gguf_dir / "requirements.txt")])

    for repo_id, filename, subdir, local_name in MODELS:
        target = comfy_dir / subdir / local_name
        if args.skip_download:
            print(f"[skip] {target}", flush=True)
        else:
            download_one(repo_id, filename, target)

    print("\n[selesai] ComfyUI + FLUX.2 klein siap di", comfy_dir, flush=True)
    for _repo, _fn, subdir, local_name in MODELS:
        p = comfy_dir / subdir / local_name
        print(f"  - {p}  {'OK' if p.is_file() else 'BELUM ADA'}", flush=True)

    if not args.no_server:
        start_server(comfy_dir)


if __name__ == "__main__":
    main()
