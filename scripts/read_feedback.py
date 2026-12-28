#!/usr/bin/env python3
"""
read_feedback.py — ringkasan feedback kurasi dari Supabase untuk agent.

Yang dibaca OpenCode SEBELUM merancang batch berikutnya:
  - jumlah per status (draft/approved/rejected/promoted)
  - aset approved rating >= 4 (contoh yang "lulus" — tiru arahnya)
  - semua notes terbaru (instruksi langsung dari user)
  - kategori yang paling sering ditolak (hindari / variasikan)
  - kategori approved terbanyak (perkuat)

Contoh:
  python scripts/read_feedback.py                 # print JSON ke stdout
  python scripts/read_feedback.py --out scripts/feedback_latest.json
  python scripts/read_feedback.py --dry-run       # contoh struktur, tanpa network
"""
import argparse
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import Env  # noqa: E402


def summarize(env, limit_notes=50, limit_approved=100):
    sb = env.supabase()

    statuses = ["draft", "approved", "rejected", "promoted"]
    counts = {st: sb.count("assets", {"status": f"eq.{st}"}) for st in statuses}
    counts["total"] = sum(counts.values())

    approved_good = sb.select("assets", {
        "select": "id,category,batch_name,rating,notes,prompt,seed,ref_image,created_at",
        "status": "eq.approved",
        "rating": "gte.4",
        "order": "created_at.desc",
        "limit": limit_approved,
    })

    notes_rows = sb.select("assets", {
        "select": "id,category,batch_name,status,rating,notes,created_at",
        "notes": "not.is.null",
        "order": "created_at.desc",
        "limit": limit_notes,
    })
    # PostgREST: string kosong tetap lolos not.is.null → saring di Python.
    notes_rows = [r for r in notes_rows if (r.get("notes") or "").strip()]

    rejected_rows = sb.select("assets", {
        "select": "category", "status": "eq.rejected", "limit": 10000,
    })
    approved_rows = sb.select("assets", {
        "select": "category", "status": "eq.approved", "limit": 10000,
    })

    rejected_by_category = dict(Counter(r["category"] for r in rejected_rows))
    approved_by_category = dict(Counter(r["category"] for r in approved_rows))

    hints = []
    if rejected_by_category:
        worst = max(rejected_by_category, key=rejected_by_category.get)
        hints.append(
            f"Kategori paling sering ditolak: {worst} "
            f"({rejected_by_category[worst]} gambar) — variasikan prompt/seed "
            "atau turunkan porsi kategori ini sampai notes user jelas."
        )
    if approved_by_category:
        best = max(approved_by_category, key=approved_by_category.get)
        hints.append(
            f"Rating lulus terbanyak di kategori: {best} "
            f"({approved_by_category[best]} approved) — pertahankan arah "
            "prompt & pencahayaan kategori ini."
        )
    if not notes_rows:
        hints.append("Belum ada notes user. Tetap jalankan tes kecil 5–10 gambar "
                     "dulu sebelum batch besar.")
    if counts["draft"] > 0:
        hints.append(f"Masih ada {counts['draft']} draft menunggu kurasi — "
                     "pertimbangkan jeda generate sampai user selesai mereview.")

    for row in approved_good:
        if row.get("prompt"):
            row["prompt"] = row["prompt"][:300]

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "counts": counts,
        "approved_rating_gte4": approved_good,
        "recent_notes": notes_rows,
        "rejected_by_category": rejected_by_category,
        "approved_by_category": approved_by_category,
        "guidance_hints": hints,
    }


def dry_run_example():
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dry_run": True,
        "note": "Ini contoh struktur JSON. Jalankan tanpa --dry-run setelah .env terisi.",
        "counts": {"draft": 0, "approved": 0, "rejected": 0, "promoted": 0, "total": 0},
        "approved_rating_gte4": [],
        "recent_notes": [],
        "rejected_by_category": {},
        "approved_by_category": {},
        "guidance_hints": ["(contoh) Kategori paling sering ditolak: ruko — …"],
    }


def main():
    ap = argparse.ArgumentParser(description="Ringkasan feedback kurasi untuk agent.")
    ap.add_argument("--limit-notes", type=int, default=50)
    ap.add_argument("--limit-approved", type=int, default=100)
    ap.add_argument("--out", help="Tulis JSON juga ke file ini.")
    ap.add_argument("--dry-run", action="store_true", help="Tanpa network/.env; cetak contoh struktur.")
    args = ap.parse_args()

    if args.dry_run:
        result = dry_run_example()
    else:
        env = Env()
        result = summarize(env, args.limit_notes, args.limit_approved)

    text = json.dumps(result, ensure_ascii=False, indent=2)
    print(text)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
        print(f"\n[info] tersimpan ke {args.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
