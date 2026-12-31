#!/usr/bin/env python3
"""
recover_samples.py — pulihkan batch yang gagal di langkah Supabase.

Dipakai bila BatchUploader mencatat failed_manifest.jsonl tetapi file 4K
sudah ter-upload ke HF: skrip ini membaca manifest, lalu untuk setiap
baris yang BELUM ada di Supabase (cek hf_draft_path — idempotent):
  1. upload ulang thumbnail ke bucket thumbnails (x-upsert),
  2. insert baris assets (workflow_json dibangun ulang dari prompt/seed
     yang tersimpan di manifest).

Tidak men-generate ulang apa pun. Contoh di Colab:
  colab exec -s bgbank --timeout 0 --env HF_TOKEN=... -f recover_samples.py
"""
import argparse
import json
import sys
from pathlib import Path

try:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
except NameError:
    pass
for _cand in ("/content/BGbank/colab_worker", "/content/bgbank_job/colab_worker"):
    if _cand not in sys.path:
        sys.path.insert(0, _cand)

import requests  # noqa: E402
import worker_generate as wg  # noqa: E402
from sample_refs_flux import build_kontext_workflow  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default="/content/bgbank_samples_work/failed_manifest.jsonl")
    args, _unknown = ap.parse_known_args()  # toleran arg kernel colab exec

    wg.load_env_file()
    base_url = wg.env("SUPABASE_URL").rstrip("/")
    service_key = wg.env("SUPABASE_SERVICE_ROLE_KEY")
    bucket = wg.env("SUPABASE_THUMB_BUCKET", "thumbnails")
    if not base_url or not service_key:
        raise SystemExit("ERROR: SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY belum diset (--env).")
    sb = wg.SupabaseAdmin(base_url, service_key, bucket)
    headers = {"apikey": service_key, "Authorization": f"Bearer {service_key}"}

    manifest = Path(args.manifest)
    if not manifest.is_file():
        raise SystemExit(f"ERROR: manifest tidak ditemukan: {manifest}")
    lines = [l for l in manifest.read_text(encoding="utf-8").splitlines() if l.strip()]
    print(f"[recover] {len(lines)} entri di {manifest}", flush=True)

    done = skipped = failed = 0
    for line in lines:
        entry = json.loads(line)
        row = dict(entry["row"])
        # idempotent: sudah ada di Supabase? lewati.
        r = requests.get(f"{base_url}/rest/v1/assets",
                         params={"select": "id", "hf_draft_path": f"eq.{row['hf_draft_path']}"},
                         headers=headers, timeout=60)
        r.raise_for_status()
        if r.json():
            skipped += 1
            print(f"[skip] sudah ada: {row['hf_draft_path']}", flush=True)
            continue
        try:
            thumb_bytes = Path(entry["file_thumb"]).read_bytes()
            sb.storage_upload(row["thumb_path"], thumb_bytes)
            row["workflow_json"] = build_kontext_workflow(
                prompt=row["prompt"], ref_image_name=row.get("ref_image") or "ref.jpg",
                seed=row["seed"], filename_prefix=row["batch_name"])
            try:
                from bg_taxonomy import enrich_row
                enrich_row(row)
            except Exception as exc:
                print(f"[taxonomy] gagal mengisi kolom taksonomi: {exc}", flush=True)
            sb.insert_asset(row)
            done += 1
            print(f"[ok] dipulihkan: {row['hf_draft_path']}", flush=True)
        except Exception as exc:
            failed += 1
            import traceback
            print(f"[gagal] {row.get('hf_draft_path')}: {exc}", flush=True)
            traceback.print_exc()

    print(f"[selesai] recovered={done} skipped={skipped} failed={failed}", flush=True)


if __name__ == "__main__":
    main()
