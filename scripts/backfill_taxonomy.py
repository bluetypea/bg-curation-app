#!/usr/bin/env python3
"""
backfill_taxonomy.py — isi kolom taksonomi baru (kind/theme/subtag/waktu/ukuran).

Sumber kebenaran per baris, berurutan:
  1. workflow_json (script baru menyimpan kind/tag/w/h di sana)
  2. kategori lama + pola nama file (script lama)

Aturan aman:
  - Default adalah dry-run: baca database, hitung pemetaan, cetak laporan,
    TIDAK menulis apa pun. Menulis hanya terjadi dengan --apply.
  - Nilai yang tidak bisa dipastikan dibiarkan kosong (None), tidak ditebak.
  - Idempoten: baris yang hasil hitungannya sama dengan isi sekarang dilewati.

Contoh:
  python scripts/backfill_taxonomy.py --dry-run
  python scripts/backfill_taxonomy.py --dry-run --out scripts/backfill_report.json
  python scripts/backfill_taxonomy.py --apply
"""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import Env  # noqa: E402

TIMES = {"pagi", "siang", "sore", "malam", "netral"}

NORMAL_THEME = {
    "kampung": "Jalan, Kampung & Warga",
    "jalan": "Jalan, Kampung & Warga",
    "jalan_gang": "Jalan, Kampung & Warga",
    "pos_ronda": "Jalan, Kampung & Warga",
    "taman_warga": "Jalan, Kampung & Warga",
    "perumahan": "Perumahan & Teras",
    "kontrakan": "Perumahan & Teras",
    "teras_depan": "Perumahan & Teras",
    "halaman_belakang": "Perumahan & Teras",
    "ruko": "Komersial",
    "warung": "Komersial",
    "kamar": "Interior Rumah",
    "ruang_tamu": "Interior Rumah",
    "dapur": "Interior Rumah",
    "koridor_kos": "Interior Rumah",
    "kantor": "Kantor & Kafe",
    "kafe_modern": "Kantor & Kafe",
}

PANO_WAVE_THEME = {
    1: "Kampung & Hunian",
    2: "Komersial & Jalan",
    3: "Layanan Publik",
    4: "Alam & Tepi Air",
    5: "Kota",
    6: "Desa & Pesisir",
    7: "Perumahan & Fasilitas Modern",
    8: "Kuliner & Alam",
}

# Keyword tema untuk BG panjang non-pano_drama (fallback, setelah wave).
PANO_THEME_KEYWORDS = [
    ("Layanan Publik", ("sekolah", "masjid", "gereja", "puskesmas", "klinik",
                        "balai_warga", "perpustakaan", "taman_baca", "halte",
                        "terminal", "stasiun")),
    ("Komersial & Jalan", ("ruko", "pasar", "warung", "kios", "toko", "minimarket",
                           "bengkel", "kafe", "konter", "gudang", "plaza",
                           "sentra_kuliner", "kuliner")),
    ("Kampung & Hunian", ("gang", "kontrakan", "kampung", "rusunawa", "kos",
                          "rumah_panggung", "flat")),
    ("Alam & Tepi Air", ("sawah", "pantai", "danau", "sungai", "kebun", "hutan",
                         "jembatan", "kanal", "muara", "tambak", "pesisir",
                         "nelayan", "bambu", "jati", "karet")),
    ("Desa & Pesisir", ("desa", "joglo")),
    ("Perumahan & Fasilitas Modern", ("perumahan", "perum", "cluster", "townhouse",
                                      "gedung_serbaguna")),
    ("Kota", ("kota", "boulevard", "kampus", "perkantoran", "apartemen",
              "trotoar", "jogging")),
]

# Urutan penting: cek yang lebih spesifik dulu.
PROMPT_TIME_RULES = [
    ("malam", ("blue-hour dusk", "street lamps switched on", "early evening")),
    ("sore", ("golden hour", "late-afternoon golden", "warm golden afternoon",
              "soft warm-tinted overcast")),
    ("siang", ("soft bright overcast cloudy-day", "midday")),
    ("pagi", ("uniform flat overcast", "morning")),
]

DRAMA_FILE_RE = re.compile(
    r"_w([1-8])_\d{3}_([a-z0-9_]+)_(pagi|siang|sore|malam)_\d+", re.IGNORECASE)
WAVE_TAG_RE = re.compile(r"_w[1-8]_\d{3}_(.+?)_\d+(?:_\d+)?\.webp$", re.IGNORECASE)
INDEXED_TAG_RE = re.compile(
    r"_\d{1,3}_([a-z0-9_]+?)_(pagi|siang|sore|malam|netral)_\d+\.webp$", re.IGNORECASE)


def tokens(text):
    return [t for t in re.split(r"[^a-z0-9]+", str(text or "").lower()) if t]


def filename_of(row):
    return Path(row.get("hf_draft_path") or row.get("thumb_path") or "").name


def workflow_dict(row):
    wf = row.get("workflow_json")
    return wf if isinstance(wf, dict) else {}


def category_kind(category):
    c = str(category or "").lower()
    if c == "jalan_panjang" or c.startswith("pano"):
        return "pano"
    if c.startswith("prop"):
        return "prop"
    return "normal"


def raw_workflow_dims(wf):
    """Ambil dimensi latent dari workflow ComfyUI mentah (script lama), bila ada."""
    found = []
    for node in (wf or {}).values():
        if not isinstance(node, dict):
            continue
        if "Latent" not in str(node.get("class_type") or ""):
            continue
        inputs = node.get("inputs") or {}
        w, h = inputs.get("width"), inputs.get("height")
        if isinstance(w, (int, float)) and isinstance(h, (int, float)) and w and h:
            found.append((int(w), int(h)))
    return found[0] if found else None


def extract_tag(row, wf):
    tag = str(wf.get("tag") or "").strip().lower()
    if tag:
        return tag
    pair_key = str(wf.get("pair_key") or "").strip().lower()
    if pair_key:
        return pair_key.replace("pair::", "")
    name = filename_of(row)
    m = DRAMA_FILE_RE.search(name)
    if m:
        return m.group(2).lower()
    m = WAVE_TAG_RE.search(name)
    if m:
        tag = m.group(1).lower()
        parts = tag.split("_")
        if parts and parts[-1] in TIMES:
            parts = parts[:-1]
        return "_".join(parts) or None
    m = INDEXED_TAG_RE.search(name)
    if m:
        return m.group(1).lower()
    return None


def pano_subtag(tag):
    if not tag:
        return None
    t = re.sub(r"^pano_", "", tag.lower())
    rules = [
        ("tempat_ibadah", ("masjid", "gereja")),
        ("kesehatan", ("puskesmas", "klinik", "apotek")),
        ("transportasi", ("terminal", "stasiun", "halte")),
        ("gang", ("gang",)),
        ("kontrakan", ("kontrakan",)),
        ("rusunawa_flat", ("rusunawa", "flat_")),
        ("sekolah", ("sekolah",)),
        ("pasar", ("pasar",)),
        ("taman_lapangan", ("taman", "lapangan", "alun_alun")),
        ("pesisir", ("pantai", "nelayan", "pesisir", "tambak")),
        ("tepi_air", ("sungai", "danau", "kanal", "muara", "jembatan")),
        ("kos", ("kos_",)),
        ("kampung", ("kampung",)),
        ("desa", ("desa",)),
        ("sawah", ("sawah",)),
        ("warung", ("warung",)),
        ("kios_toko", ("kios", "toko", "minimarket", "kelontong", "konter")),
        ("ruko", ("ruko",)),
        ("perumahan", ("perumahan", "perum", "cluster", "townhouse")),
        ("kota", ("kota",)),
        ("jalan", ("jalan",)),
    ]
    for label, keys in rules:
        if any(k in t for k in keys):
            return label
    parts = [p for p in t.split("_")
             if p and not re.fullmatch(r"(rw\d+|v\d+|w\d+|prop|props|pair|\d+)", p)]
    return parts[0] if parts else None


def prop_subtag(tag, pair_key):
    raw = str(pair_key or tag or "").lower().replace("pair::", "")
    if not raw:
        return None
    parts = [p for p in raw.split("_")
             if p and not re.fullmatch(r"(rw\d+|v\d+|w\d+|prop|props|pair|\d+)", p)]
    return parts[0] if parts else None


def derive_theme(row, kind, tag):
    category = str(row.get("category") or "").lower()
    batch = str(row.get("batch_name") or "").lower()
    name = filename_of(row)
    if kind == "normal":
        return NORMAL_THEME.get(category, "Lainnya")
    if kind == "prop":
        return "Pasangan Kantor & Kafe" if category == "prop_paired" else "Benda Harian"
    # pano
    if "pano_drama" in batch:
        m = DRAMA_FILE_RE.search(name)
        if m:
            return PANO_WAVE_THEME[int(m.group(1))]
    if category.startswith("pano_"):
        suffix = category[len("pano_"):]
        for label, keys in PANO_THEME_KEYWORDS:
            if any(k in suffix for k in keys):
                return label
    # Tag adegan didahulukan; nama file referensi hanya cadangan terakhir,
    # supaya anchor "JALAN_KAMPUNG..." tidak menyeret semua pano ke tema kampung.
    for haystack in (tag or "", str(row.get("ref_image") or "")):
        h = haystack.lower()
        if not h:
            continue
        for label, keys in PANO_THEME_KEYWORDS:
            if any(k in h for k in keys):
                return label
    return "Lainnya"


def derive_time(row, wf, tag):
    wf_time = str(wf.get("time") or "").lower()
    if wf_time in TIMES:
        return wf_time
    for tok in tokens(filename_of(row)):
        if tok in TIMES:
            return tok
    for tok in tokens(tag):
        if tok in TIMES:
            return tok
    prompt = str(row.get("prompt") or "").lower()
    for label, phrases in PROMPT_TIME_RULES:
        if any(p in prompt for p in phrases):
            return label
    if str(row.get("category") or "").lower() == "prop_paired":
        return "netral"
    return None


def derive_dimensions(row, kind, wf):
    if kind == "prop":
        return 2048, 2048
    if kind == "normal":
        return 3840, 2160
    # pano: lebar akhir mengikuti script sumbernya; tinggi dari aspek generasi.
    batch = str(row.get("batch_name") or "").lower()
    name = filename_of(row)
    w = wf.get("w") if isinstance(wf.get("w"), (int, float)) else None
    h = wf.get("h") if isinstance(wf.get("h"), (int, float)) else None
    if not (w and h):
        dims = raw_workflow_dims(wf)
        if dims:
            w, h = dims
    if "pano_drama" in batch:
        return 3840, 1536
    if batch.startswith("pano2"):
        return 5120, 1440
    if w and h:
        if batch.startswith("pano3"):
            target = 3840
        elif batch.startswith("batch3") or batch.startswith("mass"):
            target = 5120
        else:
            target = 3840
        return target, max(1, round(target * int(h) / int(w)))
    return None, None


def derive_taxonomy(row):
    wf = workflow_dict(row)
    category = str(row.get("category") or "")
    wf_kind = str(wf.get("kind") or "").lower()
    if wf_kind not in ("pano", "normal", "prop"):
        wf_kind = None
    kind = wf_kind or category_kind(category)
    conflict = bool(wf_kind and category_kind(category) != wf_kind)
    tag = extract_tag(row, wf)
    theme = derive_theme(row, kind, tag)
    if kind == "normal":
        subtag = category.lower() or None
    elif kind == "prop":
        subtag = prop_subtag(tag, wf.get("pair_key"))
    else:
        subtag = pano_subtag(tag)
    width, height = derive_dimensions(row, kind, wf)
    values = {
        "kind": kind,
        "theme": theme,
        "subtag": subtag,
        "time_of_day": derive_time(row, wf, tag),
        "width": width,
        "height": height,
    }
    notes = {"tag": tag, "kind_conflict": conflict}
    return values, notes


def fetch_all(sb):
    rows, page, size = [], 0, 1000
    while True:
        batch = sb.select("assets", {
            "select": ("id,category,batch_name,status,hf_draft_path,thumb_path,"
                       "prompt,ref_image,workflow_json,kind,theme,subtag,"
                       "time_of_day,width,height"),
            "order": "created_at.asc",
            "limit": size,
            "offset": page * size,
        })
        rows.extend(batch)
        if len(batch) < size:
            return rows
        page += 1


def build_report(rows, derived):
    by_kind = Counter(v["kind"] for v, _ in derived.values())
    by_theme = {}
    for v, _ in derived.values():
        by_theme.setdefault(v["kind"], Counter())[v["theme"]] += 1
    subtag_groups = Counter()
    for v, _ in derived.values():
        if v["subtag"]:
            subtag_groups[(v["kind"], v["theme"], v["subtag"])] += 1
    coverage = {}
    for field in ("kind", "theme", "subtag", "time_of_day", "width", "height"):
        filled = sum(1 for v, _ in derived.values() if v[field] is not None)
        coverage[field] = {"filled": filled, "empty": len(derived) - filled}
    unknowns = []
    for row in rows:
        values, _ = derived[row["id"]]
        if values["theme"] == "Lainnya" or values["kind"] is None:
            unknowns.append({
                "id": row["id"], "category": row.get("category"),
                "batch_name": row.get("batch_name"),
                "file": filename_of(row),
            })
    conflicts = [
        {"id": r["id"], "category": r.get("category"),
         "batch_name": r.get("batch_name"), "file": filename_of(r)}
        for r in rows if derived[r["id"]][1]["kind_conflict"]
    ]
    samples = []
    per_kind = Counter()
    for row in rows:
        values, notes = derived[row["id"]]
        if per_kind[values["kind"]] >= 4:
            continue
        per_kind[values["kind"]] += 1
        samples.append({
            "category": row.get("category"), "batch_name": row.get("batch_name"),
            "file": filename_of(row), "tag": notes["tag"], "derived": values,
        })
    return {
        "total_rows": len(rows),
        "by_kind": dict(by_kind),
        "by_theme": {k: dict(sorted(c.items())) for k, c in sorted(by_theme.items())},
        "subtag_groups_gt5": [
            {"kind": k, "theme": t, "subtag": s, "count": n}
            for (k, t, s), n in sorted(subtag_groups.items()) if n > 5
        ],
        "coverage": coverage,
        "unknown_theme_count": len(unknowns),
        "unknown_theme_samples": unknowns[:20],
        "kind_conflicts": conflicts[:20],
        "samples": samples,
    }


def main():
    ap = argparse.ArgumentParser(description="Isi kolom taksonomi assets (default dry-run).")
    ap.add_argument("--dry-run", action="store_true",
                    help="Hitung & cetak laporan saja, tanpa menulis (mode default).")
    ap.add_argument("--apply", action="store_true",
                    help="Tulis hasil perhitungan ke database.")
    ap.add_argument("--limit", type=int, help="Batasi jumlah baris (tes kecil).")
    ap.add_argument("--out", help="Tulis laporan JSON ke file ini.")
    args = ap.parse_args()

    env = Env()
    env.require("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY")
    sb = env.supabase()
    rows = fetch_all(sb)
    if args.limit:
        rows = rows[:args.limit]
    derived = {r["id"]: derive_taxonomy(r) for r in rows}
    report = build_report(rows, derived)
    report["mode"] = "apply" if args.apply else "dry-run"

    if args.apply:
        applied = skipped = 0
        for row in rows:
            values, _ = derived[row["id"]]
            patch = {
                k: v for k, v in values.items()
                if v is not None and row.get(k) != v
            }
            if not patch:
                skipped += 1
                continue
            sb.update("assets", row["id"], patch)
            applied += 1
            if applied % 100 == 0:
                print(f"[apply] {applied} baris ter-update...", file=sys.stderr)
        report["applied"] = applied
        report["skipped_unchanged"] = skipped

    text = json.dumps(report, ensure_ascii=False, indent=2)
    print(text)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
        print(f"\n[info] tersimpan ke {args.out}", file=sys.stderr)
    if not args.apply:
        print("[dry-run] tidak ada yang ditulis ke database.", file=sys.stderr)


if __name__ == "__main__":
    main()
