#!/usr/bin/env python3
"""
setup_flux_v2.py — Setup ComfyUI + FLUX.2 [klein] 4B ringan untuk Colab T4/L4.

Perbaikan dari setup_flux.py lama:
  1. Text encoder RINGAN: `qwen_3_4b_fp4_flux2.safetensors` (3.58 GiB, sama
     dengan PC lokal RX 6700 XT FAST) menggantikan `qwen_3_4b.safetensors`
     (8.04 GB BF16 yang memicu swap VRAM di T4).
  2. Upscaler RINGAN & CEPAT: `realesr-animevideov3.pth` (2.4 MB, SRVGGNetCompact)
     menggantikan `RealESRGAN_x4plus.pth` (33.4 MB, RRDBNet). Upscale dijalankan
     sebagai BATCH PASS terpisah di luar loop ComfyUI (tidak berebut VRAM!).
  3. Flag ComfyUI ramah T4: `--highvram --disable-auto-launch` (plus opsi
     `--fp16-unet` / `--fp16-vae` / `--fallback-q4-gguf` jika fp4 bermasalah).
  4. Log server disimpan ke `/content/comfy_v2.log` agar dtype & VRAM nyata
     bisa diverifikasi langsung.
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

MODELS_CORE = [
    ("unsloth/FLUX.2-klein-4B-GGUF", "flux-2-klein-4b-Q8_0.gguf",
     "models/diffusion_models", "flux-2-klein-4b-Q8_0.gguf"),
    ("Comfy-Org/flux2-klein", "split_files/text_encoders/qwen_3_4b_fp4_flux2.safetensors",
     "models/text_encoders", "qwen_3_4b_fp4_flux2.safetensors"),
    ("Comfy-Org/flux2-dev", "split_files/vae/flux2-vae.safetensors",
     "models/vae", "flux2-vae.safetensors"),
]

FALLBACK_CLIP_GGUF = (
    "unsloth/Qwen3-4B-GGUF", "Qwen3-4B-Q4_K_M.gguf",
    "models/text_encoders", "Qwen3-4B-Q4_K_M.gguf",
)

ANIME_UPSCALER_URL = (
    "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/"
    "realesr-animevideov3.pth"
)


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


def download_hf(repo_id, filename, dst):
    dst = Path(dst)
    if dst.is_file() and dst.stat().st_size > 10_000_000:
        print(f"[ok] sudah ada: {dst} ({dst.stat().st_size / 1e9:.2f} GB)", flush=True)
        return
    from huggingface_hub import hf_hub_download

    print(f"[download] {repo_id}/{filename} -> {dst}", flush=True)
    dst.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    tmp = hf_hub_download(repo_id=repo_id, filename=filename,
                          token=os.environ.get("HF_TOKEN") or None)
    shutil.copy2(tmp, dst)
    print(f"[ok] {dst} ({dst.stat().st_size / 1e9:.2f} GB, {time.time()-t0:.1f}s)", flush=True)


def download_url(url, dst):
    dst = Path(dst)
    if dst.is_file() and dst.stat().st_size > 1_000_000:
        print(f"[ok] sudah ada: {dst} ({dst.stat().st_size / 1e6:.2f} MB)", flush=True)
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    print(f"[download] {url} -> {dst}", flush=True)
    urllib.request.urlretrieve(url, str(dst))
    print(f"[ok] {dst} ({dst.stat().st_size / 1e6:.2f} MB)", flush=True)


def server_alive(url="http://127.0.0.1:8188"):
    try:
        with urllib.request.urlopen(url + "/system_stats", timeout=5) as r:
            return r.status == 200
    except Exception:
        return False


def detect_gpu_flags():
    try:
        import torch
        if not torch.cuda.is_available():
            return [], "CPU"
        name = torch.cuda.get_device_name(0)
        major, minor = torch.cuda.get_device_capability(0)
        vram_gb = torch.cuda.get_device_properties(0).total_memory / (1024 ** 3)
        print(f"[gpu] {name} (sm_{major}{minor}, {vram_gb:.1f} GB VRAM)", flush=True)
        flags = ["--highvram"] if vram_gb >= 12.0 else ["--normalvram"]
        if major < 8:
            # Turing (T4): tidak punya BF16 hardware native; pakai FP16 untuk VAE/UNet
            flags.extend(["--fp16-vae", "--fp16-unet"])
        return flags, name
    except Exception as exc:
        print(f"[gpu] gagal deteksi ({exc}) — pakai --normalvram", flush=True)
        return ["--normalvram"], "UNKNOWN"


def stop_existing_server():
    subprocess.run(["pkill", "-f", "ComfyUI/main.py"], check=False)
    subprocess.run(["pkill", "-f", "main.py --listen 127.0.0.1"], check=False)
    time.sleep(2)


def start_server(comfy_dir, url="http://127.0.0.1:8188", restart=False,
                 log_path="/content/comfy_v2.log", extra_args=None):
    if server_alive(url) and not restart:
        print("[server] ComfyUI sudah aktif.", flush=True)
        return None
    if restart:
        stop_existing_server()
    gpu_flags, gpu_name = detect_gpu_flags()
    cmd = [
        sys.executable, "main.py",
        "--listen", "127.0.0.1", "--port", "8188",
        "--disable-auto-launch",
    ] + gpu_flags + (extra_args or [])
    print(f"[server] start ({gpu_name}): {' '.join(cmd)}", flush=True)
    log_fh = open(log_path, "w", encoding="utf-8")
    proc = subprocess.Popen(cmd, cwd=str(comfy_dir), stdout=log_fh, stderr=subprocess.STDOUT)
    for _ in range(90):
        if server_alive(url):
            print(f"[server] ComfyUI aktif (PID={proc.pid}, log={log_path}).", flush=True)
            return proc
        if proc.poll() is not None:
            print(f"[server] ComfyUI exited early rc={proc.returncode}!", flush=True)
            break
        time.sleep(2)
    print(f"[server] belum menjawab — tail {log_path}:", flush=True)
    try:
        lines = Path(log_path).read_text(encoding="utf-8", errors="replace").splitlines()
        print("\n".join(lines[-40:]), flush=True)
    except Exception:
        pass
    return proc


def main():
    ap = argparse.ArgumentParser(description="Setup ComfyUI v2 (ringan, cepat) di Colab.")
    ap.add_argument("--comfy-dir", default="/content/ComfyUI")
    ap.add_argument("--fallback-q4-gguf", action="store_true",
                    help="Unduh juga Qwen3-4B-Q4_K_M.gguf untuk fallback jika fp4 lambat/gagal di T4.")
    ap.add_argument("--skip-download", action="store_true")
    ap.add_argument("--no-server", action="store_true")
    ap.add_argument("--restart-server", action="store_true")
    ap.add_argument("--no-fp16-unet", action="store_true")
    args, _ = ap.parse_known_args()

    comfy_dir = Path(args.comfy_dir)
    t_start = time.time()
    git_clone_or_update(COMFY_REPO, comfy_dir)
    run([sys.executable, "-m", "pip", "install", "-q", "-r",
         str(comfy_dir / "requirements.txt")])

    gguf_dir = comfy_dir / "custom_nodes" / "ComfyUI-GGUF"
    git_clone_or_update(GGUF_REPO, gguf_dir)
    run([sys.executable, "-m", "pip", "install", "-q", "-r",
         str(gguf_dir / "requirements.txt")])

    if not args.skip_download:
        for repo_id, filename, subdir, local_name in MODELS_CORE:
            download_hf(repo_id, filename, comfy_dir / subdir / local_name)
        if args.fallback_q4_gguf:
            repo_id, filename, subdir, local_name = FALLBACK_CLIP_GGUF
            download_hf(repo_id, filename, comfy_dir / subdir / local_name)
        download_url(ANIME_UPSCALER_URL, comfy_dir / "models/upscale_models/realesr-animevideov3.pth")

    print(f"\n[selesai] setup_flux_v2 total={time.time()-t_start:.1f}s", flush=True)
    for _r, _f, subdir, local_name in MODELS_CORE:
        p = comfy_dir / subdir / local_name
        print(f"  - {p}  {'OK' if p.is_file() else 'MISSING'}", flush=True)
    up_p = comfy_dir / "models/upscale_models/realesr-animevideov3.pth"
    print(f"  - {up_p}  {'OK' if up_p.is_file() else 'MISSING'}", flush=True)

    if not args.no_server:
        extra = []
        if args.no_fp16_unet:
            pass
        start_server(comfy_dir, restart=args.restart_server, extra_args=extra)


if __name__ == "__main__":
    main()
