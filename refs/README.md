# Folder Foto Referensi (`refs/`)

Isi folder ini dengan foto rumah / jalanan / ruko Indonesia buatan Anda sendiri,
dikelompokkan per kategori:

```text
refs/
  kampung/     gang kampung, rumah sederhana, atap seng, jemuran, pohon pisang
  perumahan/   kompleks perumahan, rumah tapak rapi, taman depan kecil
  ruko/        ruko 2–3 lantai, rolling door, kanopi (papan nama dikosongkan)
  warung/      warung makan/kopi kaki lima, terpal, bangku plastik kosong
```

## Aturan

- Foto **tidak di-commit ke Git** (sudah di-`.gitignore`) — volumenya besar dan
  bersifat pribadi.
- Upload folder ini ke Hugging Face dataset **private** `<username>/bg-refs`
  memakai script bantu:

  ```bash
  python scripts/upload_refs.py --dry-run   # intip dulu daftar file
  python scripts/upload_refs.py             # upload sungguhan
  ```

- Di Colab, foto referensi dipakai mode **Reference-Guided**
  (ControlNet Depth) supaya proporsi bangunan Indonesia tetap realistis.
  Lihat `colab_worker/worker_generate.py` (`--mode ref`).
- Kualitas referensi yang baik: resolusi ≥1280px, lensa wajar (hindari
  ultra-wide ekstrem), tidak ada orang menonjol di foreground, hindari
  foto malam yang terlalu gelap untuk referensi depth.
