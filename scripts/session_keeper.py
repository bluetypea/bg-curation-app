#!/usr/bin/env python3
"""
session_keeper.py — penjaga sesi Colab BGbank yang berjalan mandiri di PC user.

Tanpa keeper ini, sesi Colab yang idle akan diputus otomatis Colab
(dan exec berikutnya mati di `Connection was lost`).
Keeper melakukan tiap --interval detik (default 240):
  1. Cek sesi `bgbank` masih ada (colab sessions).
  2. Ping kernel (exec skrip kecil) agar runtime tetap aktif.
  3. Bila sesi hilang/ping gagal: buat sesi baru (GPU premium → T4),
     sinkronkan file dari repo BGbank ke WSL, upload ke VM,
     jalankan setup_flux.py (ComfyUI + klein + ESRGAN), catat di log.

Jalankan (Windows PowerShell, dari folder BGbank):
  python scripts/session_keeper.py                # foreground
  # atau detached:
  Start-Process python -ArgumentList "scripts/session_keeper.py" -WindowStyle Hidden

Berhenti: buat file scripts/session_keeper.stop (keeper keluar rapi pada
siklus berikutnya) — keeper TIDAK mematikan sesi Colab; untuk mematikan
sesi gunakan: wsl ... colab stop -s bgbank

Log: scripts/session_keeper.log | PID: scripts/session_keeper.pid
"""
import argparse
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
LOG_PATH = Path(__file__).resolve().parent / "session_keeper.log"
PID_PATH = Path(__file__).resolve().parent / "session_keeper.pid"
STOP_PATH = Path(__file__).resolve().parent / "session_keeper.stop"
DISTRO = "GeminiAgent"
COLAB_BIN = "/home/agent/.local/bin/colab"
SESSION = "bgbank"
JOB_WSL = "/home/agent/bgbank_job"
JOB_UNC = Path(r"\\wsl.localhost\GeminiAgent\home\agent\bgbank_job")

SCRIPT_FILES = [
    "setup_flux.py", "setup_kontext.py", "sample_refs_flux.py",
    "sample_batch3.py", "sample_batch4.py", "sample_mass.py",
    "worker_generate.py", "prompts.py",
]


def log(msg):
    line = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    print(line, flush=True)
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except OSError:
        pass


def run_colab(args, timeout=300):
    cmd = ["wsl", "-d", DISTRO, "-e", COLAB_BIN] + args
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except subprocess.TimeoutExpired:
        return -1, "TIMEOUT"
    except OSError as exc:
        return -1, str(exc)


def session_exists():
    rc, out = run_colab(["sessions"], timeout=120)
    return rc == 0 and f"[{SESSION}]" in out


def ping():
    ping_path = JOB_UNC / "ping.py"
    try:
        JOB_UNC.mkdir(parents=True, exist_ok=True)
        if not ping_path.exists():
            ping_path.write_text(
                "print('pong')\n", encoding="utf-8")
    except OSError:
        pass
    rc, out = run_colab(
        ["exec", "-s", SESSION, "--timeout", "120", "-f", f"{JOB_WSL}/ping.py"],
        timeout=180)
    return rc == 0 and "pong" in out


def sync_files_to_wsl():
    job_cw = JOB_UNC / "colab_worker"
    job_ref = JOB_UNC / "REFERENSI"
    job_cw.mkdir(parents=True, exist_ok=True)
    job_ref.mkdir(parents=True, exist_ok=True)
    n = 0
    for name in SCRIPT_FILES:
        src = REPO / "colab_worker" / name
        if src.is_file():
            shutil.copy2(src, job_cw / name)
            n += 1
    refs = REPO / "REFERENSI"
    if refs.is_dir():
        for f in refs.iterdir():
            if f.is_file():
                shutil.copy2(f, job_ref / f.name)
                n += 1
    prep = JOB_UNC / "prep_dirs.py"
    prep.write_text(
        "import os\n"
        "for d in ('/content/BGbank/colab_worker', '/content/BGbank/REFERENSI'):\n"
        "    os.makedirs(d, exist_ok=True)\n"
        "print('dirs ok')\n", encoding="utf-8")
    log(f"sync ke WSL selesai ({n} file)")


def upload_all():
    pairs = []
    for name in SCRIPT_FILES:
        pairs.append((f"{JOB_WSL}/colab_worker/{name}",
                      f"/content/BGbank/colab_worker/{name}"))
    ref_dir = JOB_UNC / "REFERENSI"
    if ref_dir.is_dir():
        for f in sorted(ref_dir.iterdir()):
            if f.is_file():
                pairs.append((f"{JOB_WSL}/REFERENSI/{f.name}",
                              f"/content/BGbank/REFERENSI/{f.name}"))
    ok = fail = 0
    for src, dst in pairs:
        rc, _out = run_colab(["upload", "-s", SESSION, src, dst], timeout=300)
        if rc == 0:
            ok += 1
        else:
            fail += 1
    log(f"upload ke VM: {ok} ok, {fail} gagal")
    return fail == 0


def create_session():
    attempts = [("G4", []), ("A100", []), ("L4", []), ("H100", []),
                ("T4", ["--high-mem"]), ("T4", [])]
    for gpu, extra in attempts:
        label = gpu + ("-hm" if extra else "")
        log(f"mencoba sesi GPU {label} ...")
        rc, out = run_colab(["new", "-s", SESSION, "--gpu", gpu] + extra, timeout=600)
        if "READY" in out:
            log(f"sesi READY di {label}")
            return label
    log("semua GPU 503 — sesi gagal dibuat")
    return None


def recover():
    log("memulai recovery sesi ...")
    gpu = create_session()
    if not gpu:
        return False
    sync_files_to_wsl()
    rc, _ = run_colab(["exec", "-s", SESSION, "--timeout", "120",
                       "-f", f"{JOB_WSL}/prep_dirs.py"], timeout=180)
    if rc != 0:
        log("exec prep_dirs gagal")
        return False
    if not upload_all():
        log("ada upload gagal — lanjut setup sebisanya")
    rc, out = run_colab(
        ["exec", "-s", SESSION, "--timeout", "0",
         "-f", f"{JOB_WSL}/colab_worker/setup_flux.py"], timeout=1500)
    if "ComfyUI aktif" in out or "sudah aktif" in out:
        log(f"SETUP OK (GPU {gpu}) — sesi siap generate")
        return True
    log("setup belum terkonfirmasi aktif — cek manual")
    return False


def main():
    ap = argparse.ArgumentParser(description="Penjaga sesi Colab BGbank (mandiri di PC user).")
    ap.add_argument("--interval", type=int, default=240, help="Interval ping (detik).")
    ap.add_argument("--once", action="store_true", help="Satu siklus saja (cek/recover lalu keluar).")
    args = ap.parse_args()

    try:
        PID_PATH.write_text(str(__import__("os").getpid()), encoding="utf-8")
    except OSError:
        pass
    log(f"keeper start (interval {args.interval}s, pid file {PID_PATH.name})")
    while True:
        if STOP_PATH.exists():
            log("file STOP ditemukan — keeper berhenti (sesi TIDAK dimatikan).")
            break
        try:
            if session_exists():
                if ping():
                    log("ping OK — sesi aktif")
                else:
                    log("ping gagal — recovery ...")
                    recover()
            else:
                log("sesi tidak ada — recovery ...")
                recover()
        except Exception as exc:  # keeper tidak boleh mati karena error sesaat
            log(f"error siklus: {exc!r}")
        if args.once:
            break
        waited = 0
        while waited < args.interval and not STOP_PATH.exists():
            time.sleep(5)
            waited += 5
    try:
        PID_PATH.unlink(missing_ok=True)
    except OSError:
        pass
    log("keeper selesai")


if __name__ == "__main__":
    main()
