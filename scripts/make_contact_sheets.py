#!/usr/bin/env python3
"""
make_contact_sheets.py — susun thumbnail batch menjadi contact sheet
bernomor agar QC visual agent efisien (inspeksi semua gambar).

  python scripts/make_contact_sheets.py --thumbs-dir <folder> --out-dir <folder>

Menghasilkan mass_sheet1.jpg, mass_sheet2.jpg, ... (isi 15/sheet:
5 kolom x 3 baris) dan mass_index.json (nomor di sheet -> nama file).
Agent membaca sheet, mencatat nomor yang gagal kriteria, lalu
memindahkan statusnya ke 'ragu' (tab Meragukan) via REST.
"""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--thumbs-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--cols", type=int, default=5)
    ap.add_argument("--rows", type=int, default=3)
    ap.add_argument("--cell-w", type=int, default=320)
    ap.add_argument("--cell-h", type=int, default=180)
    args = ap.parse_args()

    thumbs_dir = Path(args.thumbs_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    files = sorted(p for p in thumbs_dir.iterdir()
                   if p.is_file() and p.suffix.lower() in {".webp", ".jpg", ".jpeg", ".png"})
    per_sheet = args.cols * args.rows
    try:
        font = ImageFont.load_default(size=30)
    except TypeError:
        font = ImageFont.load_default()
    index_map = {}
    for sheet_i in range((len(files) + per_sheet - 1) // per_sheet):
        sheet = Image.new("RGB", (args.cols * args.cell_w, args.rows * args.cell_h), "white")
        draw = ImageDraw.Draw(sheet)
        for slot in range(per_sheet):
            pos = sheet_i * per_sheet + slot
            if pos >= len(files):
                break
            f = files[pos]
            index_map[str(pos + 1)] = f.name
            col, row = slot % args.cols, slot // args.cols
            x0, y0 = col * args.cell_w, row * args.cell_h
            with Image.open(f) as im:
                im = im.convert("RGB")
                im.thumbnail((args.cell_w, args.cell_h))
                sheet.paste(im, (x0 + (args.cell_w - im.width) // 2,
                                 y0 + (args.cell_h - im.height) // 2))
            draw.rectangle([x0 + 4, y0 + 4, x0 + 52, y0 + 36], fill="black")
            draw.text((x0 + 10, y0 + 6), str(pos + 1), fill="yellow", font=font)
        out_path = out_dir / f"mass_sheet{sheet_i + 1}.jpg"
        sheet.save(str(out_path), quality=88)
        print("sheet:", out_path)
    (out_dir / "mass_index.json").write_text(
        json.dumps(index_map, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"total {len(files)} gambar -> {len(index_map)} terindeks")


if __name__ == "__main__":
    main()
