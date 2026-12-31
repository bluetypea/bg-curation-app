"""Lembar banding REAL (kiri) vs AI (kanan) batch realworld2 koreksi.
Sheet1: 9 rumah warga. Sheet2: 11 gerobak prop putih (kanan contain-fit
agar gerobak persegi tak terpotong)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "colab_worker"))
from PIL import Image, ImageDraw  # noqa: E402

import sample_realworld2 as rw  # noqa: E402

BASE = Path(__file__).resolve().parent.parent
THUMBS = BASE / "colab_worker/output/inspect/qc_realworld2/thumbs"
OUT = BASE / "colab_worker/output/report_realworld2"
OUT.mkdir(parents=True, exist_ok=True)

HOUSES = [2, 4, 6, 7, 8, 10, 11, 12, 13]
PROPS = [15, 16, 17, 18, 20, 21, 23, 24, 25, 26, 27]

index_map = json.load(open(
    BASE / "colab_worker/output/inspect/qc_realworld2/mass_index.json", encoding="utf-8"))


def resolve_real(ref):
    if ref.startswith("PROPS/"):
        return Path(r"D:\PyProject\TSB_SEQUENCER\PROPS") / ref[6:]
    if ref.startswith("candidates1/"):
        return BASE / "colab_worker/output/real_refs/candidates" / ref[12:]
    if ref.startswith("candidates2/"):
        return BASE / "colab_worker/output/real_refs/candidates2" / ref[12:]
    return BASE / ref


def cover(im, w, h):
    im = im.convert("RGB")
    s = max(w / im.width, h / im.height)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    x, y = (im.width - w) // 2, (im.height - h) // 2
    return im.crop((x, y, x + w, y + h))


def contain_white(im, w, h):
    im = im.convert("RGB")
    s = min(w / im.width, h / im.height)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    canvas = Image.new("RGB", (w, h), (255, 255, 255))
    canvas.paste(im, ((w - im.width) // 2, (h - im.height) // 2))
    return canvas


CELL_W, CELL_H, LABEL_H, HEAD_H = 790, 445, 34, 44
PAIR_W = CELL_W * 2 + 12


def build_sheet(indices, out_name, gen_contain):
    sheet = Image.new("RGB", (PAIR_W, HEAD_H + len(indices) * (CELL_H + LABEL_H)), (22, 22, 22))
    d = ImageDraw.Draw(sheet)
    d.text((14, 14), f"REAL WORLD (kiri) vs BGbank AI koreksi (kanan) — {out_name}", fill=(255, 230, 120))
    for r, idx in enumerate(indices):
        spec = rw.SEQ[idx - 1]
        tag, real_ref = spec[0], spec[1]
        y = HEAD_H + r * (CELL_H + LABEL_H)
        real_path = resolve_real(real_ref)
        gen_path = THUMBS / index_map[str(idx)]
        for side, (path, lbl, fn) in enumerate([
            (real_path, f"REAL #{idx} {tag}  [{real_ref}]", cover),
            (gen_path, f"AI #{idx} {tag}", contain_white if gen_contain else cover),
        ]):
            x = side * (CELL_W + 12)
            try:
                sheet.paste(fn(Image.open(path), CELL_W, CELL_H), (x, y))
            except Exception as e:
                d.rectangle([x, y, x + CELL_W, y + CELL_H], outline=(255, 80, 80))
                d.text((x + 10, y + 10), f"gagal baca: {path.name} ({e})", fill=(255, 120, 120))
            d.text((x + 8, y + CELL_H + 9), lbl, fill=(255, 255, 160))
        print(f"#{idx} {tag}: real={real_path.name} exists={real_path.exists()}")
    out = OUT / out_name
    sheet.save(out, quality=88)
    print("sheet:", out)


build_sheet(HOUSES, "pairs2_sheet1_rumah9.jpg", gen_contain=False)
build_sheet(PROPS, "pairs2_sheet2_prop11.jpg", gen_contain=True)
print("done ->", OUT)
