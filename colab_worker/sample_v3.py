#!/usr/bin/env python3
"""
sample_v3.py — Generator BGbank v3 menyerap ilmu Agent #1 TSB_SEQUENCER
(KB_BG_STYLE.md + ns-setup-episode-bg/SKILL.md):

Perbaikan & penambahan dibanding v2:
  1. NOL pos_ronda spam -> fokus bangunan natural Indonesia beragam:
     teras_depan, ruang_tamu, perumahan, ruko, warung, koridor_kos
     (Hukum Tipologi Balik Pintu!), kamar (ranjang menyamping horizontal,
     tanpa jendela!), dapur, kafe_modern, kantor.
  2. Perbaikan bug 2-pintu di FLUX.2 klein (CFG=1.0 tanpa negative prompt):
     hapus pengulangan kata "NO double door / NO second door" dari prompt
     positif -> gunakan deskripsi spasial afirmatif (1 pintu kayu + sisi
     lain diisi jendela/shutter/dinding polos).
  3. Standar framing Agent #1 TSB_SEQUENCER (`action_stage` medium-tight):
     - plafon/lis atap tipis ~10-14% atas
     - garis lantai-dinding (v_back) rendah ~76-80%
     - lantai bawah kosong rata ~20-25% untuk karakter bonerig
     - pintu kayu 1-daun besar ~48-56% tinggi frame, diputar kiri/kanan
     - ruang tamu: sofa hadap kamera, TV di belakang kamera (0 blok hitam!)
     - kamar: tanpa jendela luar + ranjang menyamping sejajar dinding belakang
  4. Jalan panjang / panorama KAYA SUASANA (1920x768 = 2.5:1):
     jalan agak kota (ruko pastel/trotoar), perumahan kekinian asimetris,
     desa asri terkini, deretan warung/kios rakyat, jalur jogging taman
     mirror-safe (0 bangku/ikon unik per #C10), dan jalan kampung sore.
  5. Urutan VRAM ramah T4: SEMUA gambar normal 1280x720 dijalankan dulu,
     baru SEMUA panorama dijalankan terakhir agar tidak memicu partial unload.
  6. Dua contact sheet tajam: `sheet_bangunan.jpg` (4x4) & `sheet_pano.jpg` (2x3).
"""
import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

try:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
except NameError:
    pass
for _cand in ("/content/BGbank/colab_worker", "/content/bgbank_job/colab_worker"):
    if _cand not in sys.path:
        sys.path.insert(0, _cand)

from sample_v2 import (  # noqa: E402
    FastComfyClient,
    build_workflow_01,
    build_workflow_pano,
    upscale_batch_anime,
)
import worker_generate as wg  # noqa: E402

STYLE_FOLLOW = (
    "REFERENCE USAGE RULE: Borrow ONLY the exact 2D art style, linework, "
    "shading grain, and color harmony from the reference image — keep the "
    "style identical. Invent a fresh layout and fresh wall colors suited to "
    "the description below. "
)

NO_PEOPLE = "NO people, NO characters, NO crowds, NO readable text, NO logos, NO watermarks."

TIMES = {
    "pagi": "soft bright morning daylight, pale clear sky, crisp natural exposure",
    "siang": "bright balanced tropical midday daylight, soft blue sky with light clouds",
    "sore": "warm late-afternoon golden sunlight, bright and clearly readable (never dark)",
}

# 22 job terkurasi (16 bangunan normal dulu -> 6 panorama di akhir!)
PREVIEW_V3_JOBS = [
    # --- 4 TERAS RUMAH BERBEDA (action_stage medium-tight, tanpa pagar, 1 pintu afirmatif) ---
    {
        "anchor": "TERAS_DEPAN_RUMAH (1).jpeg", "category": "teras_depan", "time": "sore",
        "kind": "normal", "w": 1280, "h": 720, "mode": "wf01", "seed": 710101,
        "prompt": (
            f"{STYLE_FOLLOW}Medium-tight straight-on eye-level front view of a modest Indonesian "
            "rental house terrace (kontrakan petak): weathered muted olive-green plaster wall, "
            "weathered corrugated zinc porch awning supported by slim brown timber posts, low "
            "ceramic-tiled porch raised one step above empty concrete ground. On the RIGHT side "
            "stands a large clearly framed medium-brown wooden single-leaf entry door (~50% frame "
            "height) with a brass handle and light switch plate. The LEFT side has only a simple "
            "wooden casement window with light curtain and a small potted sansevieria at the far "
            "left corner. Open front porch with flat empty walkway ground across the bottom ~24%. "
            f"{TIMES['sore']}. {NO_PEOPLE}"
        ),
    },
    {
        "anchor": "TERAS_DEPAN_RUMAH (2).jpg", "category": "teras_depan", "time": "pagi",
        "kind": "normal", "w": 1280, "h": 720, "mode": "wf01", "seed": 710202,
        "prompt": (
            f"{STYLE_FOLLOW}Medium-tight straight-on eye-level front view of a humble Indonesian "
            "village house porch: warm weathered cream plaster walls with a low exposed red-brick "
            "base wainscot, classic clay-tile porch overhang, rough stone-tiled veranda floor. "
            "On the LEFT side stands a single large wooden panel entry door (~50% frame height) "
            "unobstructed with a brass knob. The RIGHT side holds a double-shuttered brown wooden "
            "window and a low rustic wooden bench tucked against the wall under the window. "
            "Open porch, flat empty ground strip across the bottom ~24%. "
            f"{TIMES['pagi']}. {NO_PEOPLE}"
        ),
    },
    {
        "anchor": "TERAS_DEPAN_RUMAH (10).jpeg", "category": "teras_depan", "time": "siang",
        "kind": "normal", "w": 1280, "h": 720, "mode": "wf01", "seed": 710303,
        "prompt": (
            f"{STYLE_FOLLOW}Medium-tight straight-on eye-level front view of a contemporary "
            "minimalist Indonesian house front porch (rumah modern kekinian): clean matte light-"
            "grey stucco wall with vertical warm wood-slat accent on the far corner, slim black "
            "aluminium canopy roof, neat matte grey porch tiles with one low step. On the "
            "CENTER-RIGHT stands one tall dark-walnut wooden entry door (~52% frame height) "
            "clearly framed. The LEFT side features a wide black-framed glass window with sheer "
            "white curtain and a single minimalist planter pot at the far left edge. Completely "
            "open yard without any front fence, empty flat walkway across the bottom ~24%. "
            f"{TIMES['siang']}. {NO_PEOPLE}"
        ),
    },
    {
        "anchor": "TERAS_DEPAN_RUMAH (3).jpg", "category": "teras_depan", "time": "pagi",
        "kind": "normal", "w": 1280, "h": 720, "mode": "wf01", "seed": 710404,
        "prompt": (
            f"{STYLE_FOLLOW}Medium-tight straight-on eye-level front view of a cozy older "
            "Indonesian home veranda: faded pale-ochre yellow plaster wall with subtle age patina, "
            "pitched terracotta tile overhang supported by two slender cream concrete pillars at "
            "the far left and right ends. On the CENTER-LEFT stands one large painted brown "
            "wooden entry door (~49% frame height) fully clear and unobstructed. The RIGHT half "
            "has only a wooden window with pale floral curtain and hanging fern at the far right "
            "corner. Open front terrace, flat clear ground across bottom ~24%. "
            f"{TIMES['pagi']}. {NO_PEOPLE}"
        ),
    },

    # --- 4 RUANG TAMU BERBEDA (TSB medium-tight v_back~0.79, lantai kosong, TANPA blok TV!) ---
    {
        "anchor": "RUANG_TAMU (2).jpg", "category": "ruang_tamu", "time": "pagi",
        "kind": "normal", "w": 1280, "h": 720, "mode": "wf01", "seed": 710505,
        "prompt": (
            f"{STYLE_FOLLOW}Strict medium-tight 16:9 straight-on eye-level Indonesian rental "
            "living room interior (thin plain ceiling ~12% at top, baseboard LOW at ~79% leaving "
            "~21% completely empty flat 40x40 off-white ceramic tile floor across bottom). Plain "
            "weathered soft pale-blue painted walls. Pushed against the left-center back wall "
            "sits a modest dark-wood-framed 3-seat sofa with muted grey fabric cushions facing "
            "straight toward the camera. On the RIGHT side of the back wall stands one large "
            "ordinary medium-brown wooden panel entry door (~52% frame height, clear rectangular "
            "frame, light switch beside it). A modest wooden window with beige curtain on the far "
            "left wall edge, a wall calendar and round clock above the sofa. Open empty floor "
            "across the entire foreground (television sits off-camera behind the viewer). "
            f"{TIMES['pagi']}. {NO_PEOPLE}"
        ),
    },
    {
        "anchor": "RUANG_TAMU (1).jpg", "category": "ruang_tamu", "time": "siang",
        "kind": "normal", "w": 1280, "h": 720, "mode": "wf01", "seed": 710606,
        "prompt": (
            f"{STYLE_FOLLOW}Strict medium-tight 16:9 straight-on eye-level Indonesian modest "
            "kampung living room interior (thin ceiling ~12% top, baseboard LOW at ~78% leaving "
            "~22% completely empty flat cream ceramic tile floor across bottom). Warm weathered "
            "cream-ochre plaster walls with subtle patina. On the LEFT side of the back wall "
            "stands one large brown wooden panel entry door (~52% frame height, clear frame, "
            "unobstructed). Against the center-right back wall sits a cozy warm-brown fabric "
            "3-seat sofa facing straight toward the camera with two simple throw pillows. Above "
            "the sofa hang a wall-mounted oscillating fan and a framed countryside painting; a "
            "modest curtained window opens on the far right wall edge. Clear unobstructed empty "
            "tile floor across the bottom foreground (television off-camera behind the viewer). "
            f"{TIMES['siang']}. {NO_PEOPLE}"
        ),
    },
    {
        "anchor": "RUANG_TAMU (3).jpg", "category": "ruang_tamu", "time": "sore",
        "kind": "normal", "w": 1280, "h": 720, "mode": "wf01", "seed": 710707,
        "prompt": (
            f"{STYLE_FOLLOW}Strict medium-tight 16:9 straight-on eye-level neat modern "
            "Indonesian family living room (thin flat ceiling ~12% top, baseboard LOW at ~79% "
            "leaving ~21% completely empty flat light-grey porcelain tile floor across bottom). "
            "Clean matte warm off-white walls with a split AC unit mounted high on the wall. "
            "Against the center-left back wall sits a sleek muted sage-green fabric sofa facing "
            "straight toward the camera, framed botanical wall art above it, and a small slim "
            "floor lamp tucked beside the sofa edge. On the RIGHT side of the back wall stands "
            "one tall clean walnut wooden entry door (~52% frame height, clear frame). Sheer "
            "curtained window on the far left wall letting in warm golden afternoon light. "
            "Open empty floor across the entire bottom foreground. "
            f"{TIMES['sore']}. {NO_PEOPLE}"
        ),
    },
    {
        "anchor": "RUANG_TAMU (4).jpg", "category": "ruang_tamu", "time": "pagi",
        "kind": "normal", "w": 1280, "h": 720, "mode": "wf01", "seed": 710808,
        "prompt": (
            f"{STYLE_FOLLOW}Strict medium-tight 16:9 straight-on eye-level classic Indonesian "
            "house living room interior (thin ceiling ~12% top, baseboard LOW at ~79% leaving "
            "~21% completely empty flat off-white tiled floor across bottom). Warm faded beige-"
            "sand plaster walls with a classic wooden baseboard. Against the center-left back "
            "wall sits a low wooden-and-rattan sofa with pale cream cushions facing straight "
            "toward the camera; right beside it against the middle wall sits a short wooden "
            "glass-front display cabinet (lemari bufet pendek) holding neat plates and teacups. "
            "On the RIGHT side of the back wall stands one large brown wooden panel entry door "
            "(~52% frame height, clear frame). Framed mountain landscape picture above the cabinet, "
            "curtained window on the far left edge. Wide open empty foreground floor. "
            f"{TIMES['pagi']}. {NO_PEOPLE}"
        ),
    },

    # --- 8 BANGUNAN NATURAL INDONESIA BERBEDA (pengganti pos_ronda + fix bug 2-pintu!) ---
    {
        "anchor": "AGEN1sahabatmukadua_env_JALAN_KAMPUNG_CERAH_PANORAMA.jpg",
        "category": "perumahan", "time": "siang",
        "kind": "normal", "w": 1280, "h": 720, "mode": "wf01", "seed": 710909,
        "prompt": (
            f"{STYLE_FOLLOW}Wide spacious straight-on eye-level exterior view of one modest "
            "Indonesian suburban home set comfortably back with generous open blue sky and lawn "
            "around it: warm cream plastered walls, classic red-orange clay tile roof, small "
            "covered front porch on the left with slim pillars framing one single brown wooden "
            "entry door with a stone walkway straight to it. The right side of the house facade "
            "is plain cream wall with one wide wooden two-pane window and wooden shutters (solid "
            "wall, clean continuous masonry). Open front yard without any fence, leafy mango tree "
            "far to the right edge, flat empty ground strip across bottom ~22%. "
            f"{TIMES['siang']}. {NO_PEOPLE}"
        ),
    },
    {
        "anchor": "AGEN1sahabatmukadua_env_PINGGIR_JALAN_DEKAT_GANG.jpg",
        "category": "ruko", "time": "siang",
        "kind": "normal", "w": 1280, "h": 720, "mode": "wf01", "seed": 711010,
        "prompt": (
            f"{STYLE_FOLLOW}Straight-on eye-level front view of a modest two-story Indonesian "
            "shop-house (ruko): ground floor left two-thirds is occupied entirely by one wide "
            "closed pale-grey corrugated metal rolling shutter; ground floor right side has a "
            "single narrow cream plaster bay holding one modest brown wooden entry door beside a "
            "wall light switch and tiled column. Above the awning hangs a plain blank weathered "
            "white signboard (empty, zero text), upper story has two shuttered wooden windows and "
            "one small AC outdoor unit. Edges of neighboring pastel ruko frame the far left and "
            "right. Completely empty flat concrete sidewalk and asphalt edge across bottom ~25%. "
            f"{TIMES['siang']}. {NO_PEOPLE}"
        ),
    },
    {
        "anchor": "BARU2susi_env_JALAN_GANG_RUMAH_PAK_SLAMET.jpg",
        "category": "warung", "time": "pagi",
        "kind": "normal", "w": 1280, "h": 720, "mode": "wf01", "seed": 711111,
        "prompt": (
            f"{STYLE_FOLLOW}Straight-on eye-level front view of a humble Indonesian neighborhood "
            "warung kopi and food stall beside a quiet kampung road: worn weathered plywood and "
            "muted teal painted wall under a slightly sloping corrugated zinc canopy roof, timber "
            "serving counter with a clean glass display cabinet (etalase kaca) holding simple "
            "colorful jars and wrapped snacks (no readable brand text), a long simple wooden "
            "bench placed beside the counter, colorful hanging plastic sachet silhouettes, a "
            "shaded tropical banana tree peeking beside the far edge. Empty flat roadside asphalt "
            "across the bottom ~26% for characters. "
            f"{TIMES['pagi']}. {NO_PEOPLE}"
        ),
    },
    {
        "anchor": "TERAS_DEPAN_RUMAH_KONTRAKAN.jpg",
        "category": "koridor_kos", "time": "pagi",
        "kind": "normal", "w": 1280, "h": 720, "mode": "wf01", "seed": 711212,
        "prompt": (
            f"{STYLE_FOLLOW}Medium-tight straight-on eye-level view of an Indonesian modern "
            "boarding-house hallway terrace (selasar / koridor kos eksklusif, action stage "
            "framing — NOT a distant building facade): flat pale-sage and warm-cream plastered "
            "corridor wall showing a neat row of three identical brown wooden room doors (~50% "
            "frame height) spaced evenly side by side, each with a small blank metallic number "
            "plate above, simple welcome doormat, slim wooden shoe rack tucked against the wall "
            "between doors, and modest small square window beside each door. Clean overhanging "
            "corridor eaves (~12% top), flat empty off-white tiled hallway floor (~23% bottom). "
            f"{TIMES['pagi']}. {NO_PEOPLE}"
        ),
    },
    {
        "anchor": "KAMAR (2).jpg", "category": "kamar", "time": "pagi",
        "kind": "normal", "w": 1280, "h": 720, "mode": "wf01", "seed": 711313,
        "prompt": (
            f"{STYLE_FOLLOW}Strict medium-tight 16:9 straight-on eye-level lived-in Indonesian "
            "bedroom interior (thin ceiling ~12% top, baseboard LOW at ~78%, ~22% completely empty "
            "flat ceramic tile floor across bottom). Warm faded pale-olive plaster walls (NOT "
            "sterile white). Strictly windowless interior room (plain continuous walls). Placed "
            "HORIZONTALLY sideways flat against the right back wall sits a modest wooden single "
            "bed (side-profile view so the entire length is visible, two pillows at the right "
            "end, muted dusty-blue cotton blanket). On the LEFT side of the back wall stands one "
            "large warm medium-brown wooden panel entry door (~52% frame height, clear frame, "
            "light switch beside it), clearly far from a slim dark-brown wardrobe tucked at the "
            "far right edge. Everyday details: small desk lamp on a tiny bedside table, wooden "
            "peg rack with hanging towel, small wall calendar, oscillating wall fan. "
            f"{TIMES['pagi']}. {NO_PEOPLE}"
        ),
    },
    {
        "anchor": "KAMAR (4).jpg", "category": "dapur", "time": "pagi",
        "kind": "normal", "w": 1280, "h": 720, "mode": "wf01", "seed": 711414,
        "prompt": (
            f"{STYLE_FOLLOW}Strict medium-tight 16:9 straight-on eye-level modest Indonesian home "
            "kitchen and dining nook (thin plain ceiling ~12% top, baseboard LOW at ~78%, ~22% "
            "empty flat ceramic tile floor across bottom). Warm muted cream plaster upper wall "
            "with simple pale-beige ceramic backsplash tiles halfway up. Along the back wall "
            "stands a modest concrete-and-tile kitchen counter holding a two-burner gas stove, "
            "small stainless sink, simple plastic dish rack (rak piring), water gallon dispenser "
            "tucked in the far corner, and wall shelf with spice jars and plates. One small "
            "wooden shuttered kitchen window above the sink lets in soft morning daylight. "
            "Simple hanging kitchen towel and clock. Wide uncluttered foreground tile floor. "
            f"{TIMES['pagi']}. {NO_PEOPLE}"
        ),
    },
    {
        "anchor": "RUANG_TAMU (5).jpg", "category": "kafe_modern", "time": "siang",
        "kind": "normal", "w": 1280, "h": 720, "mode": "wf01", "seed": 711515,
        "prompt": (
            f"{STYLE_FOLLOW}Strict medium-tight 16:9 straight-on eye-level clean modern cozy "
            "Indonesian neighborhood cafe interior (thin ceiling ~12% top with simple pendant "
            "lamps, baseboard LOW at ~79%, ~21% completely empty flat warm-grey terrazzo tile "
            "floor across bottom). Matte warm-greige plaster wall accented with subtle vertical "
            "wooden slats and simple potted indoor monstera on the far left corner. Wide glass "
            "storefront window looking out onto leafy green street daylight, minimal wooden "
            "floating wall shelves holding plain coffee cups and ceramic mugs, a small blank "
            "chalkboard menu frame (empty, zero text), and a clean built-in wooden bench cushion "
            "along the back wall facing the camera. Wide open uncluttered foreground floor. "
            f"{TIMES['siang']}. {NO_PEOPLE}"
        ),
    },
    {
        "anchor": "RUANG_TAMU (1).jpeg", "category": "kantor", "time": "siang",
        "kind": "normal", "w": 1280, "h": 720, "mode": "wf01", "seed": 711616,
        "prompt": (
            f"{STYLE_FOLLOW}Strict medium-tight 16:9 straight-on eye-level clean modest Indonesian "
            "small office / administrative room (Sub-Gaya B clean neat lines; thin ceiling ~12% "
            "top, baseboard LOW at ~79%, ~21% completely empty flat light-grey tile floor across "
            "bottom). Clean matte pale cool-grey plaster walls with a wall-mounted split AC unit "
            "high above and a plain white vertical-blind window on the left letting in even "
            "daylight. Against the back wall stand a neat metal filing cabinet, a blank white "
            "wall whiteboard (empty), a wall clock, and a simple wooden office desk tucked flat "
            "against the center-back wall holding a closed laptop monitor and neat paper stack. "
            "On the RIGHT stands one clean dark-wood office entry door (~52% frame height). "
            f"{TIMES['siang']}. {NO_PEOPLE}"
        ),
    },

    # --- 6 JALAN PANJANG / PANORAMA BERBEDA (1920x768 = 2.5:1 -> dijalankan TERAKHIR!) ---
    {
        "anchor": "AGEN1sahabatmukadua_env_JALAN_KAMPUNG_CERAH_PANORAMA.jpg",
        "category": "pano_kota", "time": "pagi",
        "kind": "pano", "w": 1920, "h": 768, "mode": "wf01", "seed": 711717,
        "prompt": (
            f"{STYLE_FOLLOW}Ultra-wide 2.5:1 straight-on eye-level horizontal side-view strip "
            "of a contemporary semi-urban Indonesian main street (jalan agak kota Indonesia "
            "terkini): continuous flat level horizon across the entire width, asymmetrical "
            "row of neat two-story modern pastel shophouses (ruko), a small corner convenience "
            "store awning with blank signboard (zero text), tidy concrete paving sidewalk, slim "
            "streetlights, leafy green city shade trees spaced unevenly, utility cables overhead. "
            "Flat straight empty asphalt road running cleanly across the bottom ~28% foreground. "
            f"{TIMES['pagi']}. {NO_PEOPLE} NO vehicles, NO parked motorcycles."
        ),
    },
    {
        "anchor": "TERAS_DEPAN_RUMAH (10).jpeg",
        "category": "pano_perumahan_kini", "time": "siang",
        "kind": "pano", "w": 1920, "h": 768, "mode": "wf01", "seed": 711818,
        "prompt": (
            f"{STYLE_FOLLOW}Ultra-wide 2.5:1 straight-on eye-level horizontal side-view strip "
            "of a modern Indonesian suburban residential street (perumahan kekinian, completely "
            "asymmetrical — unique houses from left to right): continuous level horizon, row of "
            "minimalist 1-to-2-story Indonesian homes with varied matte pastel walls (warm cream, "
            "light grey, muted sage, soft terracotta), flat modern roofs and clay tiles, small "
            "open lawns, ketapang and palm trees irregularly spaced, neat low sidewalk curb, "
            "slim street lamps. Clean empty flat paved asphalt road running horizontally across "
            f"the entire bottom ~28% foreground. {TIMES['siang']}. {NO_PEOPLE} NO vehicles."
        ),
    },
    {
        "anchor": "BARU2susi_env_JALAN_GANG_RUMAH_PAK_SLAMET.jpg",
        "category": "pano_desa_kini", "time": "pagi",
        "kind": "pano", "w": 1920, "h": 768, "mode": "wf01", "seed": 711919,
        "prompt": (
            f"{STYLE_FOLLOW}Ultra-wide 2.5:1 straight-on eye-level horizontal side-view strip "
            "of a lush modern-day Indonesian village road (suasana agak desa Indonesia terkini, "
            "asymmetric natural layout): continuous level horizon, varied modest homes with "
            "terracotta clay tile roofs and partial zinc overhangs, faded cream/ochre/sage/brick "
            "walls, patches of lush banana trees, mango trees, small roadside concrete drainage "
            "ditch, wooden utility poles with sagging overhead power lines, glimpses of green "
            "trees behind rooftops. Straight empty flat asphalt village road across bottom ~28%. "
            f"{TIMES['pagi']}. {NO_PEOPLE} NO vehicles."
        ),
    },
    {
        "anchor": "prop_jalanan11.jpg",
        "category": "pano_kios_warung", "time": "sore",
        "kind": "pano", "w": 1920, "h": 768, "mode": "wf01", "seed": 712020,
        "prompt": (
            f"{STYLE_FOLLOW}Ultra-wide 2.5:1 straight-on eye-level horizontal side-view strip "
            "of a lively humble Indonesian roadside row of small kiosks and warungs (zero text "
            "on any signs): continuous level horizon, asymmetric variety of small timber and "
            "painted-plaster stalls with faded corrugated zinc roofs and muted blue/terracotta/"
            "green canvas awnings, blank wooden signboards, tall leafy tropical trees rising "
            "between shops, utility poles overhead, warm afternoon shadows stretching sideways. "
            "Completely empty flat asphalt street running across the bottom ~28% foreground. "
            f"{TIMES['sore']}. {NO_PEOPLE} NO vehicles."
        ),
    },
    {
        "anchor": "AGEN1sahabatmukadua_env_JALAN_KAMPUNG_CERAH_PANORAMA.jpg",
        "category": "pano_jogging_park", "time": "pagi",
        "kind": "pano", "w": 1920, "h": 768, "mode": "wf01", "seed": 712121,
        "prompt": (
            f"{STYLE_FOLLOW}Ultra-wide 2.5:1 straight-on eye-level horizontal side-view strip "
            "of a calm Indonesian city park jogging track (mirror-tile friendly continuous "
            "background): uniform low neatly trimmed green hedge and soft lawn running straight "
            "along the whole width, evenly spaced lush tropical shade trees (angsan/ketapang), "
            "soft distant park foliage and faint low neighborhood rooftops behind trees, gentle "
            "morning sunbeams through leaves, NO benches, NO single landmark statues, NO kiosks. "
            "Wide flat empty paved jogging path running cleanly across the entire bottom ~30%. "
            f"{TIMES['pagi']}. {NO_PEOPLE} NO vehicles."
        ),
    },
    {
        "anchor": "prop_jalanan11.jpg",
        "category": "pano_kampung_sore", "time": "sore",
        "kind": "pano", "w": 1920, "h": 768, "mode": "wf02", "seed": 712222,
        "prompt": (
            f"{STYLE_FOLLOW}Keep this long asymmetric horizontal Indonesian roadside strip layout "
            "with one continuous level horizon and road across the entire width — sharp from far "
            "left edge to far right edge. Shift house colors slightly warmer and more varied "
            "(muted ochre, faded sage, dusty terracotta, pale cream), lush banana leaves, warm "
            "golden late-afternoon light washing rooftops, bright clearly readable shadows. "
            f"Empty flat road foreground along the bottom. {TIMES['sore']}. {NO_PEOPLE} NO vehicles."
        ),
    },
]


def build_labeled_sheet(entries, out_jpg, cols, cell_w, cell_h):
    from PIL import Image, ImageDraw, ImageFont
    rows = max(1, (len(entries) + cols - 1) // cols)
    sheet = Image.new("RGB", (cols * cell_w, rows * cell_h), (24, 24, 28))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.load_default(size=20)
    except TypeError:
        font = ImageFont.load_default()
    for i, (label, path) in enumerate(entries):
        c, r = i % cols, i // cols
        x0, y0 = c * cell_w, r * cell_h
        if path and Path(path).is_file():
            with Image.open(path) as im:
                im = im.convert("RGB")
                im.thumbnail((cell_w - 4, cell_h - 32))
                sheet.paste(im, (x0 + (cell_w - im.width) // 2,
                                 y0 + 28 + (cell_h - 32 - im.height) // 2))
        draw.rectangle([x0, y0, x0 + cell_w, y0 + 26], fill=(10, 10, 14))
        draw.text((x0 + 8, y0 + 3), label, fill=(255, 220, 90), font=font)
    sheet.save(str(out_jpg), quality=90)
    print(f"[sheet] {out_jpg} ({Path(out_jpg).stat().st_size/1024:.0f} KB)", flush=True)


def parse_args():
    ap = argparse.ArgumentParser(description="BGbank v3 curated preview (Agent #1 TSB rules).")
    ap.add_argument("--refs-dir", default="/content/BGbank/REFERENSI")
    ap.add_argument("--comfy-dir", default="/content/ComfyUI")
    ap.add_argument("--comfy-url", default="http://127.0.0.1:8188")
    ap.add_argument("--workdir", default="/content/bgbank_v3_work")
    ap.add_argument("--batch-name", default="")
    ap.add_argument("--clip-name", default="qwen_3_4b_fp4_flux2.safetensors")
    ap.add_argument("--pano-mp", type=float, default=1.5)
    ap.add_argument("--target-w", type=int, default=3840)
    ap.add_argument("--dry-run", action="store_true")
    return ap.parse_known_args()[0]


def main():
    args = parse_args()
    refs_dir = Path(args.refs_dir)
    batch_name = wg.slugify(
        args.batch_name or "v3_preview_" + datetime.now().strftime("%Y%m%d_%H%M%S"))

    if args.dry_run:
        from collections import Counter
        print(json.dumps({
            "dry_run": True, "batch_name": batch_name, "total": len(PREVIEW_V3_JOBS),
            "by_kind": dict(Counter(j["kind"] for j in PREVIEW_V3_JOBS)),
            "by_category": dict(Counter(j["category"] for j in PREVIEW_V3_JOBS)),
            "unique_anchors": sorted({j["anchor"] for j in PREVIEW_V3_JOBS}),
        }, ensure_ascii=False, indent=2))
        return

    workdir = Path(args.workdir) / batch_name
    base_dir = workdir / "base_png"
    out_4k = workdir / "4k"
    out_th = workdir / "thumbs"
    base_dir.mkdir(parents=True, exist_ok=True)

    comfy = FastComfyClient(args.comfy_url)
    if not comfy.is_alive():
        raise SystemExit(f"ERROR: ComfyUI tidak menjawab di {args.comfy_url}")

    # Pastikan urutan normal dulu -> pano terakhir (anti partial unload)
    ordered = (
        [j for j in PREVIEW_V3_JOBS if j["kind"] == "normal"]
        + [j for j in PREVIEW_V3_JOBS if j["kind"] == "pano"]
    )
    print(f"[start] batch={batch_name} jobs={len(ordered)} (normals first -> panos last)", flush=True)

    uploaded_cache = {}
    base_paths = []
    kinds_map = {}
    records = []
    t_phase1 = time.time()

    for idx, job in enumerate(ordered, 1):
        ref_path = refs_dir / job["anchor"]
        if not ref_path.is_file():
            print(f"[{idx}/{len(ordered)}] SKIP anchor hilang: {ref_path}", flush=True)
            continue
        stem = f"{batch_name}_{idx:02d}_{job['category']}_{job['time']}_{job['seed']}"
        if job["anchor"] not in uploaded_cache:
            uploaded_cache[job["anchor"]] = comfy.upload_ref(ref_path)
        ref_in = uploaded_cache[job["anchor"]]

        if job["mode"] == "wf02":
            wf = build_workflow_pano(
                prompt=job["prompt"], ref_image_name=ref_in, seed=job["seed"],
                megapixels=args.pano_mp, clip_name=args.clip_name, filename_prefix=stem)
        else:
            # wf01 mendukung normal 1280x720 DAN pano segar 1920x768 (anchor 0.45 MP!)
            anchor_mp = 0.45 if job["kind"] == "pano" else 0.5
            wf = build_workflow_01(
                prompt=job["prompt"], ref_image_name=ref_in, seed=job["seed"],
                width=job["w"], height=job["h"], anchor_megapixels=anchor_mp,
                clip_name=args.clip_name, filename_prefix=stem)

        pid = comfy.queue(wf)
        png_bytes, tinfo = comfy.wait_and_download(pid)
        out_png = base_dir / f"{stem}.png"
        out_png.write_bytes(png_bytes)
        base_paths.append(out_png)
        kinds_map[out_png.name] = job["kind"]
        rec = {
            "index": idx, "category": job["category"], "kind": job["kind"],
            "mode": job["mode"], "time": job["time"], "anchor": job["anchor"],
            "stem": stem, "w": job["w"], "h": job["h"], **tinfo,
        }
        records.append(rec)
        print(f"[{idx}/{len(ordered)}] OK {job['category']}/{job['mode']} "
              f"srv={tinfo['srv_exec_s']}s wall={tinfo['wall_gen_s']}s", flush=True)

    phase1_s = round(time.time() - t_phase1, 2)
    comfy.free_vram()
    upscaler_pth = Path(args.comfy_dir) / "models/upscale_models/realesr-animevideov3.pth"
    t_phase2 = time.time()
    t_up_load, up_timings = upscale_batch_anime(
        base_paths, out_4k, out_th, upscaler_pth,
        target_w=args.target_w, kinds=kinds_map)
    phase2_s = round(time.time() - t_phase2, 2)

    bang_entries, pano_entries = [], []
    for rec in records:
        up = up_timings.get(rec["stem"] + ".png", {})
        rec["upscale_s"] = up.get("upscale_s")
        rec["save_webp_s"] = up.get("save_webp_s")
        tot = round((rec.get("srv_exec_s") or rec["wall_gen_s"]) + (up.get("upscale_s") or 0), 1)
        label = f"#{rec['index']} {rec['category']} ({rec['time']}, {tot}s)"
        if rec["kind"] == "pano":
            pano_entries.append((f"{label} [{rec['mode']}]", up.get("out_thumb", "")))
        else:
            bang_entries.append((label, up.get("out_thumb", "")))

    sheet_b = workdir / f"{batch_name}_sheet_bangunan.jpg"
    sheet_p = workdir / f"{batch_name}_sheet_pano.jpg"
    build_labeled_sheet(bang_entries, sheet_b, cols=4, cell_w=480, cell_h=270)
    build_labeled_sheet(pano_entries, sheet_p, cols=2, cell_w=800, cell_h=340)

    norms = [r for r in records if r["kind"] == "normal"]
    panos = [r for r in records if r["kind"] == "pano"]
    report = {
        "batch_name": batch_name,
        "phase1_gen_total_s": phase1_s,
        "phase2_upscale_load_s": t_up_load,
        "phase2_upscale_total_s": phase2_s,
        "avg_normal_srv_s": round(sum((r["srv_exec_s"] or 0) for r in norms) / max(1, len(norms)), 2),
        "avg_pano_srv_s": round(sum((r["srv_exec_s"] or 0) for r in panos) / max(1, len(panos)), 2),
        "avg_upscale_s": round(sum((r["upscale_s"] or 0) for r in records) / max(1, len(records)), 2),
        "sheet_bangunan": str(sheet_b),
        "sheet_pano": str(sheet_p),
        "images": records,
    }
    report_path = workdir / "timing_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "SUMMARY": {k: v for k, v in report.items() if k != "images"},
        "report_path": str(report_path),
    }, indent=2), flush=True)


if __name__ == "__main__":
    main()
