#!/usr/bin/env python3
"""
upload_refs.py — upload folder refs/ lokal ke HF dataset private bg-refs.

Struktur folder lokal (lihat refs/README.md):
  refs/kampung/*.jpg, refs/perumahan/*.jpg, refs/ruko/*.jpg, refs/warung/*.jpg

Contoh:
  python scripts/upload_refs.py --dry-run   # daftar file saja
  python scripts/upload_refs.py              # upload sungguhan
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import REPO_ROOT, Env  # noqa: E402

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
SKIP_NAMES = {".gitkeep", "README.md"}


def collect(refs_dir):
    refs_dir = Path(refs_dir)
    files = []
    if not refs_dir.is_dir():
        return files
    for p in sorted(refs_dir.rglob("*")):
        if p.is_file() and p.name not in SKIP_NAMES and p.suffix.lower() in IMAGE_EXTS:
            files.append(p.relative_to(refs_dir))
    return files


def main():
    ap = argparse.ArgumentParser(description="Upload refs/ ke HF bg-refs.")
    ap.add_argument("--refs-dir", default=str(REPO_ROOT / "refs"))
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    files = collect(args.refs_dir)
    print(f"[info] {len(files)} file gambar di {args.refs_dir}")
    for rel in files:
        print(f"  {rel}")

    if not files:
        print("[info] tidak ada foto — isi refs/<kategori>/ dulu (lihat refs/README.md).")
        return
    if args.dry_run:
        print("[dry-run] tidak ada yang diupload.")
        return

    env = Env()
    env.require("HF_TOKEN", "HF_USERNAME")
    hf = env.hf_api()
    repo = env.hf_refs_repo
    print(f"[upload] {args.refs_dir} → {repo} (dataset private)")
    hf.upload_folder(
        folder_path=args.refs_dir,
        path_in_repo="",
        repo_id=repo,
        repo_type="dataset",
        commit_message=f"upload {len(files)} foto referensi",
        allow_patterns=["**/*.jpg", "**/*.jpeg", "**/*.png", "**/*.webp"],
    )
    print("[selesai] upload refs selesai.")


if __name__ == "__main__":
    main()
