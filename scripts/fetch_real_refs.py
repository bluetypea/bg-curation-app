import json
import time
import urllib.error
import urllib.request
from pathlib import Path

OUT = Path(r"F:\COLAB_GOOGLE\BGbank\colab_worker\output\real_refs\candidates2")
OUT.mkdir(parents=True, exist_ok=True)
HDR = {"User-Agent": "BGbank-realref-research/1.0 (personal project, contact via github bluetypea)"}
API = "https://commons.wikimedia.org/w/api.php"
OV = "https://api.openverse.org/v1/images/"


def get_json(url, tries=4):
    for t in range(tries):
        try:
            req = urllib.request.Request(url, headers=HDR)
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429 and t < tries - 1:
                time.sleep(20 * (t + 1))
                continue
            raise
    return {}


def commons_search(query, want=5):
    qs = "&".join(f"{k}={urllib.request.quote(str(v))}" for k, v in {
        "action": "query", "format": "json", "generator": "search",
        "gsrsearch": query, "gsrnamespace": 6, "gsrlimit": 40,
        "prop": "imageinfo", "iiprop": "url|size|mime", "iiurlwidth": 1000,
    }.items())
    data = get_json(f"{API}?{qs}")
    pages = (data.get("query") or {}).get("pages") or {}
    out, bad = [], ("map", "diagram", "poster", "logo", "plan ", "peta", "lokasi", "locator")
    for p in pages.values():
        ii = (p.get("imageinfo") or [{}])[0]
        w, h = ii.get("width") or 0, ii.get("height") or 0
        if ii.get("mime") != "image/jpeg" or w < 900 or h < 400:
            continue
        if not (1.15 <= w / max(h, 1) <= 2.4):
            continue
        if any(b in (p.get("title") or "").lower() for b in bad):
            continue
        out.append({"title": p.get("title"), "thumburl": ii.get("thumburl"),
                    "descurl": ii.get("descriptionurl"), "w": w, "h": h, "src": "commons"})
        if len(out) >= want:
            break
    return out


def commons_category(cat, want=5):
    qs = "&".join(f"{k}={urllib.request.quote(str(v))}" for k, v in {
        "action": "query", "format": "json", "generator": "categorymembers",
        "gcmtitle": cat, "gcmtype": "file", "gcmlimit": 60,
        "prop": "imageinfo", "iiprop": "url|size|mime", "iiurlwidth": 1000,
    }.items())
    data = get_json(f"{API}?{qs}")
    pages = (data.get("query") or {}).get("pages") or {}
    out = []
    for p in pages.values():
        ii = (p.get("imageinfo") or [{}])[0]
        w, h = ii.get("width") or 0, ii.get("height") or 0
        if ii.get("mime") != "image/jpeg" or w < 900 or h < 400:
            continue
        if not (1.15 <= w / max(h, 1) <= 2.4):
            continue
        out.append({"title": p.get("title"), "thumburl": ii.get("thumburl"),
                    "descurl": ii.get("descriptionurl"), "w": w, "h": h, "src": "commons-cat"})
        if len(out) >= want:
            break
    return out


def openverse(query, want=4):
    qs = "&".join(f"{k}={urllib.request.quote(str(v))}" for k, v in {
        "q": query, "page_size": 20, "license_type": "all",
        "fields": "url,title,foreign_landing_url,width,height",
    }.items())
    data = get_json(f"{OV}?{qs}")
    out = []
    for r in data.get("results") or []:
        url = r.get("url") or ""
        w, h = r.get("width") or 0, r.get("height") or 0
        if not url.lower().endswith((".jpg", ".jpeg")) or w < 900 or h < 400:
            continue
        if not (1.15 <= w / max(h, 1) <= 2.4):
            continue
        out.append({"title": r.get("title"), "thumburl": url,
                    "descurl": r.get("foreign_landing_url"), "w": w, "h": h, "src": "openverse"})
        if len(out) >= want:
            break
    return out


def download(url, dest):
    req = urllib.request.Request(url, headers=HDR)
    with urllib.request.urlopen(req, timeout=40) as r:
        dest.write_bytes(r.read())


SOURCES = []
for slug, q in [
    ("house_village", "Indonesian village house"),
    ("house_stilt", "stilt house Indonesia"),
    ("house_traditional", "traditional house Indonesia exterior"),
    ("house_java", "house Java Indonesia village"),
    ("cart_bakso", "bakso cart street food Indonesia"),
    ("cart_sate", "sate stall Indonesia street food"),
    ("cart_streetfood", "street food cart Indonesia"),
    ("stall_market", "market stall Indonesia traditional market"),
    ("shop_small", "small shop Indonesia street"),
    ("warung_food", "warung Indonesia food stall"),
]:
    SOURCES.append((slug, "commons", q))
for slug, cat in [
    ("cat_streetfood", "Category:Street food in Indonesia"),
    ("cat_houses", "Category:Houses in Indonesia"),
    ("cat_markets", "Category:Markets in Indonesia"),
]:
    SOURCES.append((slug, "category", cat))
for slug, q in [
    ("ov_bakso", "gerobak bakso"),
    ("ov_warung", "warung Indonesia"),
    ("ov_rumah", "rumah desa Indonesia"),
    ("ov_angkringan", "angkringan"),
    ("ov_gorengan", "gorengan pedagang"),
    ("ov_bengkel", "bengkel motor Indonesia"),
]:
    SOURCES.append((slug, "openverse", q))

manifest = {}
for slug, kind, q in SOURCES:
    time.sleep(1.5)
    try:
        if kind == "commons":
            cands = commons_search(q)
        elif kind == "category":
            cands = commons_category(q)
        else:
            cands = openverse(q)
    except Exception as e:
        print(f"{slug}: ERROR {e}")
        manifest[slug] = []
        continue
    manifest[slug] = []
    for i, c in enumerate(cands, 1):
        dest = OUT / f"{slug}_{i}.jpg"
        try:
            download(c["thumburl"], dest)
            c["file"] = dest.name
            manifest[slug].append(c)
            print(f"{slug}_{i}: {str(c['title'])[:75]}")
        except Exception as e:
            print(f"{slug}_{i}: gagal download {e}")
        time.sleep(0.6)
    if not manifest[slug]:
        print(f"{slug}: NIHIL ({kind} '{q}')")

(OUT.parent / "candidates2.json").write_text(
    json.dumps(manifest, indent=1, ensure_ascii=False), encoding="utf-8")
total = sum(len(v) for v in manifest.values())
print(f"DONE total={total} -> {OUT}")
