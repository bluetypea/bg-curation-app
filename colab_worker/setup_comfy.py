#!/usr/bin/env python3
"""
setup_comfy.py — instalasi ComfyUI headless di Google Colab untuk BGbank.

Jalankan DI DALAM COLAB (bukan PC lokal):
    !python colab_worker/setup_comfy.py --start-server

Langkah:
  1. Clone/update ComfyUI ke /content/ComfyUI (git).
  2. pip install -r ComfyUI/requirements.txt
  3. Clone custom node comfyui_controlnet_aux (DepthAnything preprocessor).
  4. Download model (semua sudah diverifikasi ada di HF, tanpa gate):
       - Checkpoint SDXL photoreal : RealVisXL_V5.0_fp16.safetensors
       - ControlNet Depth SDXL     : SargeZT/controlnet-v1e-sdxl-depth
       - Upscaler ESRGAN x4        : RealESRGAN_x4plus.pth
     Nama file bisa dioverride lewat env BG_CKPT_NAME / BG_CONTROLNET_NAME /
     BG_UPSCALER_NAME (lihat .env.example).
  5. (--start-server) Jalankan ComfyUI di 127.0.0.1:8188 dan tunggu sampai
     server menjawab, agar worker_generate.py bisa langsung antre prompt.

Catatan: preprocessor DepthAnything mengunduh bobotnya sendiri
(depth_anything_vitl14.pth) saat pertama kali dipakai — normal.
"""
import argparse
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

COMFY_REPO = "https://github.com/comfyanonymous/ComfyUI.git"
AUX_REPO = "https://github.com/Fannovel16/comfyui_controlnet_aux.git"

# (repo_id, filename di repo, folder tujuan relatif terhadap ComfyUI/, nama lokal)
MODELS = [
    (
        os.environ.get("BG_CKPT_REPO", "SG161222/RealVisXL_V5.0"),
        os.environ.get("BG_CKPT_FILE", "RealVisXL_V5.0_fp16.safetensors"),
        "models/checkpoints",
        os.environ.get("BG_CKPT_NAME", "RealVisXL_V5.0_fp16.safetensors"),
    ),
    (
        os.environ.get("BG_CN_REPO", "SargeZT/controlnet-v1e-sdxl-depth"),
        os.environ.get("BG_CN_FILE", "diffusion_pytorch_model.safetensors"),
        "models/controlnet",
        os.environ.get("BG_CONTROLNET_NAME", "sdxl-depth.safetensors"),
    ),
    (
        os.environ.get("BG_UPSCALER_REPO", "schwgHao/RealESRGAN_x4plus"),
        os.environ.get("BG_UPSCALER_FILE", "RealESRGAN_x4plus.pth"),
        "models/upscale_models",
        os.environ.get("BG_UPSCALER_NAME", "RealESRGAN_x4plus.pth"),
    ),
]


def run(cmd, **kw):
    print("\n$ " + " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True, **kw)


def git_clone_or_update(url, dest):
    dest = Path(dest)
    if (dest / ".git").is_dir():
        print(f"[info] update {dest} ...")
        run(["git", "-C", str(dest), "pull", "--ff-only"])
    else:
        run(["git", "clone", "--depth", "1", url, str(dest)])


def download_models(comfy_dir, skip=False):
    comfy_dir = Path(comfy_dir)
    for repo_id, filename, subdir, local_name in MODELS:
        target_dir = comfy_dir / subdir
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / local_name
        if target.is_file() and target.stat().st_size > 0:
            size_mb = target.stat().st_size / 1e6
            print(f"[ok] sudah ada: {target} ({size_mb:.0f} MB)")
            continue
        if skip:
            print(f"[skip] --skip-download: {repo_id}/{filename}")
            continue
        from huggingface_hub import hf_hub_download

        print(f"[download] {repo_id}/{filename} → {target}")
        downloaded = hf_hub_download(
            repo_id=repo_id, filename=filename,
            token=os.environ.get("HF_TOKEN") or None,
        )
        shutil.copy2(downloaded, target)
        print(f"[ok] {target} ({target.stat().st_size / 1e6:.0f} MB)")


def wait_for_server(url, timeout_s=300):
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url + "/system_stats", timeout=5) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(3)
    return False


def main():
    ap = argparse.ArgumentParser(description="Setup ComfyUI headless untuk BGbank di Colab.")
    ap.add_argument("--comfy-dir", default="/content/ComfyUI")
    ap.add_argument("--skip-download", action="store_true", help="Lewati unduhan model.")
    ap.add_argument("--skip-pip", action="store_true", help="Lewati pip install ComfyUI.")
    ap.add_argument("--start-server", action="store_true",
                    help="Jalankan ComfyUI di 127.0.0.1:8188 setelah setup.")
    args = ap.parse_args()

    comfy_dir = Path(args.comfy_dir)
    is_colab = Path("/content").is_dir()
    if not is_colab:
        print("[peringatan] /content tidak ditemukan — script ini dirancang untuk "
              "Google Colab. Tetap lanjut dengan --comfy-dir yang diberikan.", flush=True)

    git_clone_or_update(COMFY_REPO, comfy_dir)

    if not args.skip_pip:
        run([sys.executable, "-m", "pip", "install", "-q", "-r",
             str(comfy_dir / "requirements.txt")])
        # comfyui_controlnet_aux butuh paket tambahan ini di Colab:
        run([sys.executable, "-m", "pip", "install", "-q", "controlnet-aux"])

    aux_dir = comfy_dir / "custom_nodes" / "comfyui_controlnet_aux"
    git_clone_or_update(AUX_REPO, aux_dir)

    download_models(comfy_dir, skip=args.skip_download)

    print("\n[selesai] ComfyUI siap di", comfy_dir)
    for repo_id, _fn, subdir, local_name in MODELS:
        p = comfy_dir / subdir / local_name
        print(f"  - {p}  {'OK' if p.is_file() else 'BELUM ADA'}")

    if args.start_server:
        print("\n[server] menjalankan ComfyUI headless di 127.0.0.1:8188 ...")
        proc = subprocess.Popen(
            [sys.executable, "main.py", "--listen", "127.0.0.1", "--port", "8188",
             "--disable-auto-launch"],
            cwd=str(comfy_dir),
        )
        if wait_for_server("http://127.0.0.1:8188"):
            print("[server] ComfyUI aktif. Jalankan worker_generate.py di terminal/cell SEBELAH.")
        else:
            print("[server] timeout menunggu ComfyUI — cek log di atas / jalankan manual:")
            print("  !python /content/ComfyUI/main.py --listen 127.0.0.1 --port 8188")
        # Server harus tetap hidup selama sesi Colab. Jangan tunggu di sini:
        # kembalikan kontrol; proses anak tetap berjalan di sesi yang sama.
        print(f"[server] PID={proc.pid} (biarkan cell ini selesai; server tetap jalan "
              "selama kernel Colab hidup)")
        return


if __name__ == "__main__":
    main()
