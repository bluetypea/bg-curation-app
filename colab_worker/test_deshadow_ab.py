#!/usr/bin/env python3
"""
test_deshadow_ab.py — Uji empiris A/B menghilangkan bayangan tegas / kotak cahaya jendela
sambil mempertahankan detail & gaya ilustrasi Indonesia.

Membandingkan 3 kolom pada 4 gambar nyata dari v3_preview (yang disukai user tapi bayangan tegas):
  - BEFORE : file asli v3_preview dari HF `aimaniubi/bg-drafts`
  - MODE B : Edit i2i pixel-aligned (`wf02` FLUX.2 klein 4B) — RELIGHT ke cahaya overcast
             merata / flat ambient tanpa mengubah garis, objek, atau tekstur.
  - MODE A : Generate segar (`wf01`) dengan kosakata *diffused flat overcast ambient*
             (NOL kata trigger arah cahaya: sunlight/golden/clear blue sky/morning/afternoon).
"""
import io
import json
import os
import sys
import time
from pathlib import Path

try:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
except NameError:
    pass
for _cand in ("/content/BGbank/colab_worker", "/content/bgbank_job/colab_worker"):
    if _cand not in sys.path:
        sys.path.insert(0, _cand)

from sample_v2 import FastComfyClient, build_workflow_01, build_workflow_pano  # noqa: E402
import worker_generate as wg  # noqa: E402

FLAT_INDOOR = (
    "uniform flat overcast ambient lighting spreading evenly across the whole room, "
    "completely diffused wrap-around illumination from a cloudy pale sky outside the window, "
    "every wall, door, sofa, ceiling, and floor tile softly and evenly lit with gentle "
    "low-contrast matte illustration colors and faint subtle crevice shading only"
)
FLAT_OUTDOOR = (
    "soft bright overcast cloudy-day ambient lighting, completely diffused wrap-around "
    "skylight from a uniform pale hazy white-grey sky, flat even low-contrast exposure "
    "across every wall, roof, door, tree, and road surface, gentle matte illustration "
    "colors with only very faint soft ambient shading right under edges"
)

NO_PEOPLE = "NO people, NO characters, NO crowds, NO readable text, NO logos, NO watermarks."

EDIT_DESHADOW_INDOOR = (
    "Keep every single wall, door, window, curtain, furniture piece, decor item, ink outline, "
    "paint texture, and camera framing 100% identical and pixel-aligned. Change ONLY the "
    "lighting to flat, even, diffused overcast ambient interior light: soften and fade away "
    "every bright rectangular patch on the wall and floor, every diagonal light beam, and every "
    "sharp dark shadow edge so every surface across the room shares one calm, soft, uniform "
    "brightness with low-contrast matte pastel tones. Calm bright even indoor visibility, "
    "milky pale overcast sky outside the window."
)
EDIT_DESHADOW_OUTDOOR = (
    "Keep every house, wall, roof tile, door, window, plant, utility pole, road, ink outline, "
    "texture, and camera framing 100% identical and pixel-aligned. Change ONLY the lighting to "
    "soft, flat, even overcast cloudy-day ambient light: replace the harsh directional contrast "
    "with a pale hazy overcast sky and lift/soften every dark shadow cast on walls, porches, "
    "and asphalt road so the entire scene has calm, uniform, low-contrast diffused brightness."
)

CASES = [
    {
        "tag": "rt7_sore",
        "kind": "normal",
        "w": 1280, "h": 720,
        "hf_path": "ruang_tamu/v3_preview_20261229_085459/v3_preview_20261229_085459_07_ruang_tamu_sore_710707.webp",
        "anchor": "RUANG_TAMU (3).jpg",
        "edit_prompt": EDIT_DESHADOW_INDOOR,
        "fresh_prompt": (
            "REFERENCE USAGE RULE: Borrow ONLY the exact 2D art style, linework, shading grain, "
            "and color harmony from the reference image — keep the style identical. Strict "
            "medium-tight 16:9 straight-on eye-level neat modern Indonesian family living room "
            "(thin ceiling ~12% top, baseboard LOW ~79% leaving ~21% empty flat light-grey tile "
            "floor bottom). Clean matte warm off-white walls, split AC high on wall, sleek muted "
            "sage-green fabric sofa pushed flat against back wall facing camera (empty walls "
            "around sofa armrests), framed botanical print above, one tall walnut wooden entry "
            "door (~52% height) on the RIGHT side, plain sheer-curtained window on the far left "
            f"wall. Lighting: {FLAT_INDOOR}. {NO_PEOPLE}"
        ),
    },
    {
        "tag": "rt6_siang",
        "kind": "normal",
        "w": 1280, "h": 720,
        "hf_path": "ruang_tamu/v3_preview_20261229_085459/v3_preview_20261229_085459_06_ruang_tamu_siang_710606.webp",
        "anchor": "RUANG_TAMU (1).jpg",
        "edit_prompt": EDIT_DESHADOW_INDOOR,
        "fresh_prompt": (
            "REFERENCE USAGE RULE: Borrow ONLY the exact 2D art style, linework, shading grain, "
            "and color harmony from the reference image — keep the style identical. Strict "
            "medium-tight 16:9 straight-on eye-level modest Indonesian kampung living room "
            "(thin ceiling ~12% top, baseboard LOW ~78% leaving ~22% empty flat cream tile floor "
            "bottom). Warm weathered cream-ochre plaster walls, one large brown wooden panel "
            "entry door (~52% height) on the LEFT side, cozy warm-brown fabric 3-seat sofa "
            "against center-right back wall facing camera, wall-mounted fan and framed painting "
            f"above sofa, modest curtained window on far right wall edge. Lighting: {FLAT_INDOOR}. "
            f"{NO_PEOPLE}"
        ),
    },
    {
        "tag": "teras4_pagi",
        "kind": "normal",
        "w": 1280, "h": 720,
        "hf_path": "teras_depan/v3_preview_20261229_085459/v3_preview_20261229_085459_04_teras_depan_pagi_710404.webp",
        "anchor": "TERAS_DEPAN_RUMAH (3).jpg",
        "edit_prompt": EDIT_DESHADOW_OUTDOOR,
        "fresh_prompt": (
            "REFERENCE USAGE RULE: Borrow ONLY the exact 2D art style, linework, shading grain, "
            "and color harmony from the reference image — keep the style identical. Medium-tight "
            "straight-on eye-level front view of a cozy older Indonesian home veranda (open yard, "
            "no front fence): faded pale-ochre yellow plaster wall, pitched terracotta tile "
            "overhang supported by two slender cream concrete pillars at outer ends, one large "
            "brown wooden entry door (~49% height) on CENTER-LEFT. Right half has only a wooden "
            "window with pale floral curtain and hanging fern at far corner. Flat empty ground "
            f"across bottom ~24%. Lighting: {FLAT_OUTDOOR}. {NO_PEOPLE}"
        ),
    },
    {
        "tag": "pano20_kios",
        "kind": "pano",
        "w": 1920, "h": 768,
        "hf_path": "jalan_panjang/v3_preview_20261229_085459/v3_preview_20261229_085459_20_pano_kios_warung_sore_712020.webp",
        "anchor": "prop_jalanan11.jpg",
        "edit_prompt": EDIT_DESHADOW_OUTDOOR,
        "fresh_prompt": (
            "REFERENCE USAGE RULE: Borrow ONLY the exact 2D art style, linework, shading grain, "
            "and color harmony from the reference image — keep the style identical. Ultra-wide "
            "2.5:1 straight-on eye-level horizontal side-view strip of a humble Indonesian "
            "roadside row of small kiosks and warungs (zero text on blank signs): continuous "
            "level horizon, faded zinc roofs and muted blue/green/terracotta awnings, leafy "
            "tropical trees between shops, utility poles overhead, flat empty asphalt street "
            f"across bottom ~28%. Lighting: {FLAT_OUTDOOR}. {NO_PEOPLE} NO vehicles."
        ),
    },
]


def luminance_std(img_bytes):
    import numpy as np
    from PIL import Image
    arr = np.asarray(Image.open(io.BytesIO(img_bytes)).convert("L"), dtype=np.float32)
    p10, p90 = np.percentile(arr, [10, 90])
    return round(float(arr.mean()), 1), round(float(arr.std()), 1), round(float(p90 - p10), 1)


def main():
    from huggingface_hub import hf_hub_download
    from PIL import Image, ImageDraw, ImageFont

    hf_token = os.environ.get("HF_TOKEN", "")
    hf_user = os.environ.get("HF_USERNAME", "")
    repo = f"{hf_user}/bg-drafts"
    work = Path("/content/deshadow_ab")
    (work / "before").mkdir(parents=True, exist_ok=True)
    (work / "mode_b").mkdir(parents=True, exist_ok=True)
    (work / "mode_a").mkdir(parents=True, exist_ok=True)
    refs_dir = Path("/content/BGbank/REFERENSI")

    comfy = FastComfyClient("http://127.0.0.1:8188")
    if not comfy.is_alive():
        raise SystemExit("ComfyUI not alive!")

    rows_sheet = []
    stats = []
    # Run normals first, pano last
    for ci, c in enumerate(CASES, 1):
        print(f"=== [{ci}/{len(CASES)}] {c['tag']} ===", flush=True)
        local_src = hf_hub_download(
            repo_id=repo, filename=c["hf_path"], repo_type="dataset", token=hf_token or None)
        before_png = work / "before" / f"{c['tag']}.png"
        Image.open(local_src).convert("RGB").resize((c["w"], c["h"]), Image.LANCZOS).save(before_png)
        b_bytes = before_png.read_bytes()
        bm, bs, bdr = luminance_std(b_bytes)

        # MODE B: Edit i2i de-shadow dari BEFORE langsung
        up_before = comfy.upload_ref(before_png)
        mp_edit = 1.47 if c["kind"] == "pano" else 0.92
        wf_b = build_workflow_pano(
            prompt=c["edit_prompt"], ref_image_name=up_before, seed=910000 + ci,
            megapixels=mp_edit, clip_name="qwen_3_4b_fp4_flux2.safetensors",
            filename_prefix=f"dsB_{c['tag']}")
        pid_b = comfy.queue(wf_b)
        b_out, tb = comfy.wait_and_download(pid_b)
        (work / "mode_b" / f"{c['tag']}.png").write_bytes(b_out)
        m_bm, m_bs, m_bdr = luminance_std(b_out)
        print(f"  MODE B (i2i de-shadow): srv={tb['srv_exec_s']}s mean={m_bm} std={m_bs} p90-p10={m_bdr} (before={bm}/{bs}/{bdr})", flush=True)

        # MODE A: Fresh wf01 overcast flat ambient
        anchor_path = refs_dir / c["anchor"]
        up_anc = comfy.upload_ref(anchor_path)
        wf_a = build_workflow_01(
            prompt=c["fresh_prompt"], ref_image_name=up_anc, seed=920000 + ci,
            width=c["w"], height=c["h"], anchor_megapixels=0.45 if c["kind"] == "pano" else 0.5,
            clip_name="qwen_3_4b_fp4_flux2.safetensors",
            filename_prefix=f"dsA_{c['tag']}")
        pid_a = comfy.queue(wf_a)
        a_out, ta = comfy.wait_and_download(pid_a)
        (work / "mode_a" / f"{c['tag']}.png").write_bytes(a_out)
        m_am, m_as, m_adr = luminance_std(a_out)
        print(f"  MODE A (fresh overcast): srv={ta['srv_exec_s']}s mean={m_am} std={m_as} p90-p10={m_adr}", flush=True)

        rows_sheet.append((c["tag"], before_png, work / "mode_b" / f"{c['tag']}.png", work / "mode_a" / f"{c['tag']}.png",
                           (bdr, m_bdr, m_adr), (tb["srv_exec_s"], ta["srv_exec_s"])))
        stats.append({
            "tag": c["tag"],
            "before": {"mean": bm, "std": bs, "p90_p10": bdr},
            "mode_b": {"mean": m_bm, "std": m_bs, "p90_p10": m_bdr, "srv_s": tb["srv_exec_s"]},
            "mode_a": {"mean": m_am, "std": m_as, "p90_p10": m_adr, "srv_s": ta["srv_exec_s"]},
        })

    # Build crisp 3-col side-by-side sheet
    cw, ch = 560, 315
    sheet = Image.new("RGB", (3 * cw, len(rows_sheet) * ch), (22, 22, 26))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.load_default(size=18)
    except TypeError:
        font = ImageFont.load_default()
    for ri, (tag, p0, p1, p2, drs, srvs) in enumerate(rows_sheet):
        y0 = ri * ch
        labels = [
            f"{tag} | BEFORE (p90-p10={drs[0]})",
            f"MODE B i2i de-shadow ({srvs[0]}s, p90-p10={drs[1]})",
            f"MODE A fresh overcast ({srvs[1]}s, p90-p10={drs[2]})",
        ]
        for ci, (pp, lbl) in enumerate(zip((p0, p1, p2), labels)):
            x0 = ci * cw
            with Image.open(pp) as im:
                im = im.convert("RGB")
                im.thumbnail((cw - 4, ch - 30))
                sheet.paste(im, (x0 + (cw - im.width) // 2, y0 + 26 + (ch - 30 - im.height) // 2))
            draw.rectangle([x0, y0, x0 + cw, y0 + 24], fill=(10, 10, 14))
            draw.text((x0 + 8, y0 + 3), lbl, fill=(255, 225, 95), font=font)
    out_sheet = work / "deshadow_ab_sheet.jpg"
    sheet.save(str(out_sheet), quality=92)
    (work / "deshadow_stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print(f"[SHEET] {out_sheet} ({out_sheet.stat().st_size/1024:.0f} KB)", flush=True)


if __name__ == "__main__":
    main()
