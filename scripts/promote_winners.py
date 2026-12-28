#!/usr/bin/env python3
"""
promote_winners.py — promosikan aset approved ke gudang permanen.

Alur (PRD §3E):
  1. Query Supabase: semua baris status='approved'.
  2. Download sementara 4K dari HF bg-drafts ke folder tmp
     (hanya di Colab / GitHub Actions — BUKAN PC lokal).
  3. Upload per kategori ke HF bg-assets (path: <category>/<batch>/<file>)
     dalam batch agar hemat commit.
  4. Update Supabase: status='promoted', isi hf_perm_path.
  5. Hapus thumbnail milik baris 'rejected' dari Supabase Storage
     agar kuota 1 GB free tetap lega.
  6. Hapus file tmp.

Contoh:
  python scripts/promote_winners.py --dry-run          # intip rencana
  python scripts/promote_winners.py --limit 50          # promosikan maks 50
  python scripts/promote_winners.py                     # semua approved
  python scripts/promote_winners.py --keep-rejected-thumbs
"""
import argparse
import json
import shutil
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import Env  # noqa: E402


def perm_path_for(row):
    """Path permanen di bg-assets: <category>/<batch>/<nama file draft>."""
    filename = Path(row["hf_draft_path"]).name
    return f"{row['category']}/{row['batch_name']}/{filename}"


def build_plan(env, limit=None):
    sb = env.supabase()
    query = {
        "select": "id,category,batch_name,status,hf_draft_path,thumb_path",
        "status": "eq.approved",
        "order": "created_at.asc",
    }
    if limit:
        query["limit"] = limit
    approved = sb.select("assets", query)

    rejected = sb.select("assets", {
        "select": "id,thumb_path", "status": "eq.rejected", "limit": 10000,
    })

    plan = {
        "to_promote": [
            {
                "id": r["id"],
                "category": r["category"],
                "from": r["hf_draft_path"],
                "to": perm_path_for(r),
            }
            for r in approved
        ],
        "rejected_thumbs_to_delete": [
            r["thumb_path"] for r in rejected if r.get("thumb_path")
        ],
        "draft_repo": env.hf_draft_repo,
        "assets_repo": env.hf_assets_repo,
        "thumb_bucket": env.thumb_bucket,
    }
    return plan


def execute(env, plan, keep_rejected_thumbs=False):
    from huggingface_hub import hf_hub_download

    sb = env.supabase()
    hf = env.hf_api()
    tmp_root = Path(tempfile.mkdtemp(prefix="bgbank_promote_"))
    print(f"[info] folder tmp: {tmp_root}")

    try:
        # --- download semua approved ke tmp/<category>/<batch>/<file> ---
        for item in plan["to_promote"]:
            local = hf_hub_download(
                repo_id=env.hf_draft_repo,
                repo_type="dataset",
                filename=item["from"],
                token=env.hf_token,
                cache_dir=str(tmp_root / "_hf_cache"),
            )
            dest = tmp_root / item["to"]
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(local, dest)
            print(f"[download] {item['from']} -> {item['to']}")

        # --- upload per kategori (1 commit per folder kategori) ---
        by_category = defaultdict(list)
        for item in plan["to_promote"]:
            by_category[item["category"]].append(item)

        for category, items in by_category.items():
            stage_dir = tmp_root / category
            hf.upload_folder(
                folder_path=str(stage_dir),
                path_in_repo=category,
                repo_id=env.hf_assets_repo,
                repo_type="dataset",
                commit_message=f"promote {len(items)} aset approved kategori {category}",
                create_pr=False,
            )
            print(f"[upload] {len(items)} file → {env.hf_assets_repo}:{category}/")

            # --- update status per baris setelah upload kategori sukses ---
            for item in items:
                sb.update("assets", item["id"], {
                    "status": "promoted",
                    "hf_perm_path": item["to"],
                })
            print(f"[promote] {len(items)} baris → promoted (kategori {category})")
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)
        print(f"[info] tmp dibersihkan: {tmp_root}")

    # --- bersihkan thumbnail rejected ---
    if not keep_rejected_thumbs and plan["rejected_thumbs_to_delete"]:
        paths = plan["rejected_thumbs_to_delete"]
        # Hapus bertahap agar request tidak terlalu besar.
        for i in range(0, len(paths), 100):
            sb.storage_remove(env.thumb_bucket, paths[i:i + 100])
        print(f"[cleanup] {len(paths)} thumbnail rejected dihapus dari bucket {env.thumb_bucket}")


def main():
    ap = argparse.ArgumentParser(description="Promosikan aset approved ke bg-assets.")
    ap.add_argument("--limit", type=int, help="Batasi jumlah yang dipromosikan (tes dulu).")
    ap.add_argument("--keep-rejected-thumbs", action="store_true",
                    help="Jangan hapus thumbnail rejected dari Supabase Storage.")
    ap.add_argument("--dry-run", action="store_true", help="Cetak rencana saja, tanpa download/upload.")
    args = ap.parse_args()

    env = Env()
    env.require("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY")
    if not args.dry_run:
        env.require("HF_TOKEN", "HF_USERNAME")

    plan = build_plan(env, limit=args.limit)
    print(json.dumps({
        "to_promote_count": len(plan["to_promote"]),
        "rejected_thumbs_to_delete_count": len(plan["rejected_thumbs_to_delete"]),
        "draft_repo": plan["draft_repo"],
        "assets_repo": plan["assets_repo"],
        "items_sample": plan["to_promote"][:5],
    }, ensure_ascii=False, indent=2))

    if args.dry_run:
        print("[dry-run] tidak ada file yang diunduh/di-upload/diubah.", file=sys.stderr)
        return
    if not plan["to_promote"] and not plan["rejected_thumbs_to_delete"]:
        print("[info] tidak ada yang perlu dipromosikan/dibersihkan.")
        return
    execute(env, plan, keep_rejected_thumbs=args.keep_rejected_thumbs)
    print("[selesai] promote_winners selesai.")


if __name__ == "__main__":
    main()
