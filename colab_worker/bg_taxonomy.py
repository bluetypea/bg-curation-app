#!/usr/bin/env python3
"""
bg_taxonomy.py — isi kolom taksonomi (kind/theme/subtag/waktu/ukuran) untuk
baris assets baru, dari metadata yang sudah ada di row insert.

Dipanggil BatchUploader (worker_generate.py) sebelum INSERT, supaya semua
script colab_worker otomatis mengisi kolom baru tanpa diubah satu-satu.
Aturannya selaras dengan scripts/backfill_taxonomy.py (backfill data lama) —
jaga keduanya tetap sinkron bila taksonominya berubah.

Yang tidak bisa dipastikan dibiarkan kosong (None), tidak ditebak.
"""
import re
from pathlib import Path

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
JUNK_TOKEN_RE = re.compile(r"(rw\d+|v\d+|w\d+|prop|props|pair|\d+)")


def _tokens(text):
    return [t for t in re.split(r"[^a-z0-9]+", str(text or "").lower()) if t]


def _filename(row):
    return Path(row.get("hf_draft_path") or row.get("thumb_path") or "").name


def _workflow(row):
    wf = row.get("workflow_json")
    return wf if isinstance(wf, dict) else {}


def _category_kind(category):
    c = str(category or "").lower()
    if c == "jalan_panjang" or c.startswith("pano"):
        return "pano"
    if c.startswith("prop"):
        return "prop"
    return "normal"


def _extract_tag(row, wf):
    tag = str(wf.get("tag") or "").strip().lower()
    if tag:
        return tag
    pair_key = str(wf.get("pair_key") or "").strip().lower()
    if pair_key:
        return pair_key.replace("pair::", "")
    name = _filename(row)
    m = DRAMA_FILE_RE.search(name)
    if m:
        return m.group(2).lower()
    m = WAVE_TAG_RE.search(name)
    if m:
        parts = m.group(1).lower().split("_")
        if parts and parts[-1] in TIMES:
            parts = parts[:-1]
        return "_".join(parts) or None
    m = INDEXED_TAG_RE.search(name)
    if m:
        return m.group(1).lower()
    return None


def _pano_subtag(tag):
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
    parts = [p for p in t.split("_") if p and not JUNK_TOKEN_RE.fullmatch(p)]
    return parts[0] if parts else None


def _prop_subtag(tag, pair_key):
    raw = str(pair_key or tag or "").lower().replace("pair::", "")
    if not raw:
        return None
    parts = [p for p in raw.split("_") if p and not JUNK_TOKEN_RE.fullmatch(p)]
    return parts[0] if parts else None


def _theme(row, kind, tag):
    category = str(row.get("category") or "").lower()
    batch = str(row.get("batch_name") or "").lower()
    if kind == "normal":
        return NORMAL_THEME.get(category, "Lainnya")
    if kind == "prop":
        return "Pasangan Kantor & Kafe" if category == "prop_paired" else "Benda Harian"
    if "pano_drama" in batch:
        m = DRAMA_FILE_RE.search(_filename(row))
        if m:
            return PANO_WAVE_THEME[int(m.group(1))]
    if category.startswith("pano_"):
        suffix = category[len("pano_"):]
        for label, keys in PANO_THEME_KEYWORDS:
            if any(k in suffix for k in keys):
                return label
    for haystack in (tag or "", str(row.get("ref_image") or "")):
        h = haystack.lower()
        if not h:
            continue
        for label, keys in PANO_THEME_KEYWORDS:
            if any(k in h for k in keys):
                return label
    return "Lainnya"


def _time_of_day(row, wf, tag):
    wf_time = str(wf.get("time") or "").lower()
    if wf_time in TIMES:
        return wf_time
    for tok in _tokens(_filename(row)):
        if tok in TIMES:
            return tok
    for tok in _tokens(tag):
        if tok in TIMES:
            return tok
    prompt = str(row.get("prompt") or "").lower()
    for label, phrases in PROMPT_TIME_RULES:
        if any(p in prompt for p in phrases):
            return label
    if str(row.get("category") or "").lower() == "prop_paired":
        return "netral"
    return None


def _raw_workflow_dims(wf):
    found = []
    for node in (wf or {}).values():
        if not isinstance(node, dict) or "Latent" not in str(node.get("class_type") or ""):
            continue
        inputs = node.get("inputs") or {}
        w, h = inputs.get("width"), inputs.get("height")
        if isinstance(w, (int, float)) and isinstance(h, (int, float)) and w and h:
            found.append((int(w), int(h)))
    return found[0] if found else None


def _dimensions(row, kind, wf):
    if kind == "prop":
        return 2048, 2048
    if kind == "normal":
        return 3840, 2160
    batch = str(row.get("batch_name") or "").lower()
    if "pano_drama" in batch:
        return 3840, 1536
    if batch.startswith("pano2"):
        return 5120, 1440
    w = wf.get("w") if isinstance(wf.get("w"), (int, float)) else None
    h = wf.get("h") if isinstance(wf.get("h"), (int, float)) else None
    if not (w and h):
        dims = _raw_workflow_dims(wf)
        if dims:
            w, h = dims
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
    """Hitung kind/theme/subtag/time_of_day/width/height dari sebuah row insert."""
    wf = _workflow(row)
    wf_kind = str(wf.get("kind") or "").lower()
    kind = wf_kind if wf_kind in ("pano", "normal", "prop") else _category_kind(row.get("category"))
    tag = _extract_tag(row, wf)
    width, height = _dimensions(row, kind, wf)
    if kind == "normal":
        subtag = str(row.get("category") or "").lower() or None
    elif kind == "prop":
        subtag = _prop_subtag(tag, wf.get("pair_key"))
    else:
        subtag = _pano_subtag(tag)
    return {
        "kind": kind,
        "theme": _theme(row, kind, tag),
        "subtag": subtag,
        "time_of_day": _time_of_day(row, wf, tag),
        "width": width,
        "height": height,
    }


def enrich_row(row):
    """Isi kolom taksonomi yang masih kosong pada row (in-place). Mengembalikan row."""
    derived = derive_taxonomy(row)
    for field, value in derived.items():
        if value is not None and row.get(field) is None:
            row[field] = value
    return row
