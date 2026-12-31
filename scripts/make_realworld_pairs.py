"""Buat lembar banding REAL (kiri) vs AI (kanan) untuk 20 terbaik batch
realworld. Real dari pool Wikimedia/Openverse + PROPS; AI dari thumbs QC."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "colab_worker"))
from PIL import Image, ImageDraw  # noqa: E402

import sample_realworld as rw  # noqa: E402

BASE = Path(__file__).resolve().parent.parent
THUMBS = BASE / "colab_worker/output/inspect/qc_realworld/thumbs"
OUT = BASE / "colab_worker/output/report_realworld"
OUT.mkdir(parents=True, exist_ok=True)

BEST20 = [3, 4, 5, 6, 7, 9, 10, 12, 13, 16, 17, 18, 20, 21, 23, 24, 25, 26, 28, 30]

index_map = json.load(open(
    BASE / "colab_worker/output/inspect/qc_realworld/mass_index.json", encoding="utf-8"))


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
    scale = max(w / im.width, h / im.height)
    im = im.resize((round(im.width * scale), round(im.height * scale)), Image.LANCZOS)
    x = (im.width - w) // 2
    y = (im.height - h) // 2
    return im.crop((x, y, x + w, y + h))


CELL_W, CELL_H, LABEL_H, HEAD_H = 790, 445, 34, 44
PAIR_W = CELL_W * 2 + 12


def build_sheet(indices, out_name):
    rows = len(indices)
    sheet = Image.new("RGB", (PAIR_W, HEAD_H + rows * (CELL_H + LABEL_H)), (22, 22, 22))
    d = ImageDraw.Draw(sheet)
    d.text((14, 14), f"REAL WORLD (kiri) vs BGbank AI (kanan) — {out_name}", fill=(255, 230, 120))
    for r, idx in enumerate(indices):
        tag, _cat, real_ref, _subj = rw.SPECS[idx - 1]
        y = HEAD_H + r * (CELL_H + LABEL_H)
        real_path = resolve_real(real_ref)
        gen_path = THUMBS / index_map[str(idx)]
        for side, (path, lbl) in enumerate([
            (real_path, f"REAL #{idx} {tag}  [{real_ref}]"),
            (gen_path, f"AI #{idx} {tag}"),
        ]):
            x = side * (CELL_W + 12)
            try:
                sheet.paste(cover(Image.open(path), CELL_W, CELL_H), (x, y))
            except Exception as e:
                d.rectangle([x, y, x + CELL_W, y + CELL_H], outline=(255, 80, 80))
                d.text((x + 10, y + 10), f"gagal baca: {path.name} ({e})", fill=(255, 120, 120))
            d.text((x + 8, y + CELL_H + 9), lbl, fill=(255, 255, 160))
        print(f"#{idx} {tag}: real={real_path.name} exists={real_path.exists()}")
    out = OUT / out_name
    sheet.save(out, quality=88)
    print("sheet:", out)


build_sheet(BEST20[:10], "pairs_sheet1_top10.jpg")
build_sheet(BEST20[10:], "pairs_sheet2_top10.jpg")
print("done ->", OUT)
