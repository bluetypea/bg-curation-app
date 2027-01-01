#!/usr/bin/env python3
"""
sample_v5.py — Batch produksi v5 (56 aset, ALL `--lighting flat` overcast lembut).

Dibangun dari seluruh feedback terbaru Supabase (29 Des 2026, total 287 aset):
  - **Wave 1 (12) & Wave 2 (12):** Menuntaskan 24 panorama `jalan_panjang` wf01
    (1920x768) yang sempat terpotong saat Colab prune di bgbank_v3 — dibagi
    menjadi 2 wave @12 agar langsung ter-upload tiap ~5 menit!
  - **Wave 3 (16):** Kategori juara + clean:
      * 4 `kantor` clean (tanpa meja/kursi, 4/5 approved di v4!)
      * 4 `ruang_tamu` (tanpa lampu berdiri samping sofa, tanpa blok TV)
      * 4 `teras_depan` (4/4 approved di v3, pintu 1-daun afirmatif)
      * 2 `kafe_modern` clean (dinding solid + jendela, TANPA pintu ganda/aneh
        di dekat bukaan samping sesuai feedback!)
      * 2 `dapur` (kabinet tertutup)
  - **Wave 4 (16):** Perbaikan kategori yang sempat ditolak + 6 paired props fixed:
      * 3 `taman_warga` (taman rindang asli: hamparan rumput, bunga, pohon,
        lampu taman — BUKAN tembok/pagar kosong!)
      * 2 `halaman_belakang` (dinding bata/semen polos tanpa jendela rumah!)
      * 2 `perumahan` (lebar lega, tanpa pagar, 1 pintu afirmatif)
      * 2 `warung` (0 teks merek, flat overcast)
      * 1 `ruko` (rolling shutter + 1 pintu afirmatif)
      * 6 `prop_paired` FIXED EYE-LEVEL (`#FFFFFF`, 2048x2048):
          - TANPA "top tilt / 10-12 degree" (yang bikin tampak atas terlalu tinggi!)
          - Gunakan "low straight-on eye-level front camera"
          - Kursi WAJIB LEBAR TANPA SANDARAN TANGAN (wide armless open seat!)
          - Kaki meja/kursi lurus sederhana rata di 1 garis dasar.

Semua memakai `FLAT_TIMES` (bebas bayangan jendela tegas / sinar diagonal).
"""
import argparse
import json
import os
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

from sample_v2 import FastComfyClient, build_workflow_01  # noqa: E402
from sample_v4_mass import (  # noqa: E402
    ANCH_OUT, ANCH_PANO, ANCH_RT, ANCH_TERAS,
    FLAT_TIMES, NO_PEOPLE, STYLE_FOLLOW, STYLE_PAIR_PROP,
    pano_surface_v4, upscale_batch_v4,
)
import worker_generate as wg  # noqa: E402


def build_jobs(seed_base=950000, include_props=True):
    jobs = []
    seq = [0]

    def add(wave, anchor, category, time_lbl, kind, w, h, prompt, pair_key="", pair_of=""):
        seq[0] += 1
        jobs.append({
            "wave": wave, "index": seq[0], "anchor": anchor,
            "category": category, "time": time_lbl, "kind": kind,
            "w": w, "h": h, "seed": seed_base + seq[0] * 149,
            "prompt": prompt, "pair_key": pair_key, "pair_of": pair_of,
        })

    # ==================================================================
    # WAVE 1 (12): PANORAMA JALAN PANJANG wf01 — Kota + Perumahan + Desa
    # ==================================================================
    pano_w1 = [
        ("pano_kota_ruko", "contemporary semi-urban Indonesian main street with asymmetric pastel 2-story ruko shophouses, neat paving sidewalk, slim streetlights, shade trees, overhead cables", "pagi"),
        ("pano_kota_minimarket", "modern Indonesian town avenue with low commercial buildings, blank convenience-store awnings (zero text), clean bank-style facade, roadside shade trees, tidy curb", "siang"),
        ("pano_kota_trotoar", "quiet Indonesian city neighborhood street with 2-story townhouses, coffee-shop storefront awning (blank sign), yellow-black curb, leafy angsana trees", "sore"),
        ("pano_kota_halte", "straight flat Indonesian urban roadside seen from directly across the street: a continuous row of modest pastel houses side by side filling the whole width, mature shade trees between the houses, utility poles, bougainvillea shrubs at the house fronts, wide clean sidewalk", "siang"),
        ("pano_perum_minimalis", "modern Indonesian suburban cluster street with varied asymmetric 1-to-2-story minimalist homes (warm cream, light grey, sage, terracotta), flat modern roofs, ketapang trees, low open lawns", "siang"),
        ("pano_perum_tropis", "contemporary tropical Indonesian residential street with pitched clay-tile modern homes, pale neutral walls, slim palm trees, tidy sidewalk curb", "pagi"),
        ("pano_perum_townhouse", "modern Indonesian townhouse row with muted beige/charcoal/olive facades, tiny green front lawns, neat garden lamps, clean asphalt road", "sore"),
        ("pano_perum_asri", "spacious new Indonesian housing street lined with alternating 1-story modest modern houses, low grass verges, young shade trees spaced unevenly", "pagi"),
        ("pano_desa_asri", "lush modern-day Indonesian village street SIDE ELEVATION seen from directly across the lane: a continuous row of varied modest homes (terracotta clay tiles and partial zinc overhangs) with faded cream/ochre/sage walls side by side filling the whole width, banana and mango trees between the houses, the concrete-paved lane as a thin horizontal strip along the bottom", "pagi"),
        ("pano_desa_sawah", "peaceful Indonesian village edge beside rice paddies SIDE ELEVATION seen from directly across the dirt lane: a continuous row of modest kampung homes side by side filling the whole width with bright green rice paddies (sawah) visible behind and between the houses, palm and banana trees, the packed-earth dirt lane as a thin horizontal strip along the bottom", "siang"),
        ("pano_desa_sore", "warm afternoon Indonesian village street SIDE ELEVATION seen from directly across the lane: a continuous row of humble plastered houses with terracotta roofs side by side filling the whole width, mossy low brick bases, lush tropical foliage behind the houses, sagging overhead power lines, the packed-earth lane as a thin horizontal strip along the bottom", "sore"),
        ("pano_desa_bukit", "calm bright Indonesian countryside village SIDE ELEVATION seen from directly across the lane: a continuous row of neat modest village houses with corrugated roofs mixed with clay tiles side by side filling the whole width, lush mango trees between houses, faint green distant hills beyond the rooftops, the packed-earth dirt lane as a thin horizontal strip along the bottom", "pagi"),
    ]
    for i, (tag, desc, tl) in enumerate(pano_w1):
        add(1, ANCH_PANO[i % len(ANCH_PANO)], "jalan_panjang", tl, "pano", 1920, 768,
            f"{STYLE_FOLLOW}Ultra-wide 2.5:1 straight-on eye-level horizontal side-view strip "
            f"of an asymmetric {desc}. One continuous level horizon across the entire width, "
            f"sharp consistent detail left to right. Flat straight empty "
            f"{pano_surface_v4(tag)} across bottom ~28-30% — ground matching the scene. "
            f"{FLAT_TIMES[tl]}. {NO_PEOPLE} NO vehicles, NO parked motorcycles.",
            pair_key=tag)

    # ==================================================================
    # WAVE 2 (12): PANORAMA JALAN PANJANG wf01 — Kios + Jogging + Gang
    # ==================================================================
    pano_w2 = [
        ("pano_kios_pagi", "humble Indonesian roadside row of small kiosks and warungs (zero text on blank wooden signs), faded corrugated zinc roofs, muted blue/green/terracotta canvas awnings, leafy trees between stalls", "pagi"),
        ("pano_kios_siang", "modest Indonesian small-shop street row: tiny photocopy/laundry/grocery-style kiosks with colorful blank shutters (zero text), wooden benches tucked back, banana tree rising behind", "siang"),
        ("pano_kios_sore", "Indonesian neighborhood warung row with weathered plywood stalls, unlit hanging cord bulbs, faded canvas sunshades, tall shade trees", "sore"),
        ("pano_kios_pasar", "quiet off-peak Indonesian roadside market strip after hours: modest low market stalls with rolled shutters, tiled awnings, blank signs (zero text), wide clean empty asphalt street", "pagi"),
        ("pano_jogging_taman", "calm Indonesian city park jogging track (mirror-tile safe): uniform low trimmed green hedge, soft lawn, evenly spaced lush angsana shade trees, faint distant rooftops — zero benches, zero statues, zero kiosks", "pagi"),
        ("pano_jogging_sungai", "flat Indonesian riverside linear park walkway (mirror-tile safe): low neat concrete railing overlooking soft distant green riverbank foliage, evenly spaced tropical trees — zero benches, zero single landmarks", "siang"),
        ("pano_jogging_sore", "green boulevard jogging path (mirror-tile safe): wide flat paving walkway, uniform low hedges, tall leafy shade trees — zero benches, zero kiosks", "sore"),
        ("pano_jogging_komplek", "quiet housing-complex tree-lined track (mirror-tile safe): neat green grass strip, continuous low ornamental shrubs, evenly spaced young ketapang trees, soft distant homes — zero benches, zero signs", "pagi"),
        ("pano_gang_kota", "dense flat Indonesian urban kampung street side-view: snug 1-to-2-story houses with varied muted pastel paint, tiny porch eaves, potted plants along curbs, overhead power cables, concrete drain covers", "siang"),
        ("pano_pinggir_sekolah", "straight Indonesian town street beside a modest school compound edge: low cream painted wall with vertical iron-bar openings showing green courtyard trees and simple tiled school roof behind (zero text sign)", "pagi"),
        ("pano_pinggir_masjid", "Indonesian neighborhood street passing a modest tiled mosque courtyard wall and distant soft dome silhouette behind lush palm trees, cozy kampung homes alongside (zero text)", "sore"),
        ("pano_jalan_jembatan", "Indonesian suburban roadside along a low canal edge with slim concrete guardrail, lush green wild grasses and distant humble houses across the water, utility poles", "siang"),
    ]
    for i, (tag, desc, tl) in enumerate(pano_w2):
        add(2, ANCH_PANO[(i + 2) % len(ANCH_PANO)], "jalan_panjang", tl, "pano", 1920, 768,
            f"{STYLE_FOLLOW}Ultra-wide 2.5:1 straight-on eye-level horizontal side-view strip "
            f"of an asymmetric {desc}. One continuous level horizon across the entire width, "
            f"sharp consistent detail left to right. Flat straight empty "
            f"{pano_surface_v4(tag)} across bottom ~28-30% — ground matching the scene. "
            f"{FLAT_TIMES[tl]}. {NO_PEOPLE} NO vehicles, NO parked motorcycles.",
            pair_key=tag)

    # ==================================================================
    # WAVE 3 (16): KATEGORI JUARA (flat overcast!)
    #   4 kantor clean + 4 ruang_tamu + 4 teras_depan + 2 kafe clean + 2 dapur
    # ==================================================================
    kantor_specs = [
        ("v5_kantor_01", "matte pale cool-grey plaster walls, vertical-blind window on left, split AC high up, blank white whiteboard, round wall clock, grey steel filing cabinet far left", "RIGHT", "dark walnut wood", "pagi"),
        ("v5_kantor_02", "warm off-white office walls, wide horizontal-blind window on right, AC unit, cork noticeboard (blank), slim wooden bookshelf far right", "LEFT", "warm oak wood", "siang"),
        ("v5_kantor_03", "pale sage-grey office walls, vertical-blind window on left, blank glass whiteboard, wall clock, low steel credenza far left", "RIGHT", "matte dark-brown wood", "sore"),
        ("v5_kantor_04", "modest Indonesian small-business admin room, pale cream matte walls, frosted curtained window on left, blank calendar, small metal filing cabinet far right", "CENTER-RIGHT", "medium teak wood", "pagi"),
    ]
    for i, (pkey, detail, dside, wood, tl) in enumerate(kantor_specs):
        add(3, ANCH_RT[i % len(ANCH_RT)], "kantor", tl, "normal", 1280, 720,
            f"{STYLE_FOLLOW}Strict medium-tight 16:9 straight-on eye-level EMPTY Indonesian small "
            f"office room interior (Sub-Gaya B clean neat lines; thin ceiling ~12% top, baseboard "
            f"LOW ~79%). {detail}. On the {dside} stands one clean {wood} office entry door (~52% "
            f"height, clear frame). The ENTIRE center floor and back-wall middle are completely "
            f"empty flat light-grey porcelain tile floor (zero desks, zero tables, zero chairs). "
            f"{FLAT_TIMES[tl]}. {NO_PEOPLE}", pair_key=pkey)

    rt_specs = [
        ("soft warm-cream plaster walls with subtle patina", "muted dusty-blue fabric 3-seat sofa", "RIGHT", "LEFT", "framed calm landscape print and wall clock", "pagi"),
        ("pale muted sage-grey rental walls", "warm tan-brown wooden-arm sofa with beige cushions", "LEFT", "RIGHT", "wall-mounted fan and simple framed village picture", "siang"),
        ("clean matte off-white family room walls with split AC high up", "soft charcoal-grey fabric 3-seat sofa", "RIGHT", "LEFT", "two small minimalist botanical wall prints", "sore"),
        ("warm faded ochre-cream plaster walls", "classic wooden-and-rattan sofa with pale cream cushions beside a low glass-front wooden display cabinet (bufet pendek)", "LEFT", "RIGHT", "framed mountain print above cabinet and small wall calendar", "pagi"),
    ]
    for i, (wall, sofa, dside, wside, decor, tl) in enumerate(rt_specs):
        add(3, ANCH_RT[(i + 2) % len(ANCH_RT)], "ruang_tamu", tl, "normal", 1280, 720,
            f"{STYLE_FOLLOW}Strict medium-tight 16:9 straight-on eye-level Indonesian living room "
            f"(thin ceiling ~12% top, baseboard LOW ~79%, ~21% completely empty flat 40x40 off-white "
            f"ceramic tile floor bottom). {wall}. Pushed flat against the back wall sits a {sofa} "
            f"facing straight forward toward camera (clean bare walls beside armrests, zero floor "
            f"lamps; seat cushions and the floor directly in front of every seat COMPLETELY "
            f"CLEAR — no coffee table, tray, plant or cabinet overlapping the sofa seats). "
            f"On the {dside} stands one large brown wooden panel entry door (~52% height, "
            f"light switch beside it). Modest curtained window on far {wside} wall edge. Decor: "
            f"{decor}. Wide open empty foreground floor. {FLAT_TIMES[tl]}. {NO_PEOPLE}")

    teras_specs = [
        ("weathered muted sage-olive plaster wall", "corrugated zinc porch awning on slim brown timber posts", "RIGHT", "LEFT", "modest wooden louvred window with light curtain and single small corner pot", "pagi"),
        ("warm cream plaster with low exposed red-brick base", "terracotta clay-tile porch overhang", "LEFT", "RIGHT", "shuttered wooden window and rustic timber bench pushed against far wall", "siang"),
        ("clean matte pale-grey minimalist facade with slim vertical wood slats on far edge", "slim dark aluminium canopy", "CENTER-RIGHT", "LEFT", "wide black-framed glass window with white sheer curtain", "sore"),
        ("faded pale-sand plaster wall with light grey lower trim", "neat flat tiled veranda roof on two thin columns at outer edges", "CENTER-LEFT", "RIGHT", "wooden casement window with modest curtain and potted plant at far edge", "pagi"),
    ]
    for i, (wall, roof, dside, oside, other, tl) in enumerate(teras_specs):
        add(3, ANCH_TERAS[i % len(ANCH_TERAS)], "teras_depan", tl, "normal", 1280, 720,
            f"{STYLE_FOLLOW}Medium-tight straight-on eye-level front view of a unique Indonesian "
            f"house terrace (open yard, no front fence): {wall}, {roof}, low tiled veranda raised "
            f"one concrete step above empty ground. On the {dside} stands one large clearly framed "
            f"brown wooden single-leaf entry door (~50% height) standing DIRECTLY UNDER the "
            f"projecting porch roof/awning so the cover shades the doorway (never a detached "
            f"central canopy over empty wall with the door uncovered off to the side). "
            f"The {oside} side has only {other}. "
            f"Spacious OPEN surroundings: wide yard with glimpses of neighboring rooftops and leafy "
            f"green trees at the far left and right edges (never a narrow yard squeezed shut between "
            f"tall blank side walls). Flat empty walkway ground across bottom ~24%. {FLAT_TIMES[tl]}. {NO_PEOPLE}")

    # 2 kafe_modern clean — feedback: JANGAN ada pintu di sebelah bukaan samping!
    kafe_specs = [
        ("v5_kafe_01", "warm-greige matte plaster walls with vertical wood-slat accent on left, wide solid enclosed back wall featuring floating wooden shelves with plain mugs, blank black menu frame, large glass window on far left side, potted monstera corner, two hanging pendant lamps", "pagi"),
        ("v5_kafe_02", "soft cream stucco walls with pale olive lower wainscot, solid back wall holding wooden shelves with coffee jars, blank wooden menu board, wide framed glass window on right wall looking onto green leaves, pendant lamps", "siang"),
    ]
    for i, (pkey, detail, tl) in enumerate(kafe_specs):
        add(3, ANCH_RT[(i + 4) % len(ANCH_RT)], "kafe_modern", tl, "normal", 1280, 720,
            f"{STYLE_FOLLOW}Strict medium-tight 16:9 straight-on eye-level EMPTY cozy modern "
            f"Indonesian neighborhood cafe interior (enclosed calm walls with window only — "
            f"no exterior doorway in view; thin ceiling ~12% top, baseboard LOW ~79%). {detail}. "
            f"The ENTIRE room floor is completely empty flat terrazzo/warm-grey tile across the "
            f"whole foreground and midground (zero tables, zero chairs, zero stools). "
            f"{FLAT_TIMES[tl]}. {NO_PEOPLE}", pair_key=pkey)

    dapur_specs = [
        ("warm cream plaster upper wall, pale-beige ceramic backsplash", "concrete-and-tile counter with closed wooden base cabinet doors, 2-burner gas stove, stainless sink, dish rack, water gallon dispenser", "pagi"),
        ("soft muted sage upper wall, crisp off-white square tile backsplash", "tidy wooden kitchen counter with closed lower cabinet doors, gas stove, wall spice shelf, small shuttered window above sink, wall clock", "siang"),
    ]
    for i, (wall, counter, tl) in enumerate(dapur_specs):
        add(3, ANCH_RT[(i + 1) % len(ANCH_RT)], "dapur", tl, "normal", 1280, 720,
            f"{STYLE_FOLLOW}Strict medium-tight 16:9 straight-on eye-level modest Indonesian home "
            f"kitchen interior (thin ceiling ~12% top, baseboard LOW ~78%, ~22% empty flat tile "
            f"floor bottom). {wall}. Along back wall sits a {counter}. Wide uncluttered empty "
            f"foreground floor. {FLAT_TIMES[tl]}. {NO_PEOPLE}")

    # ==================================================================
    # WAVE 4 (16): PERBAIKAN KATEGORI + 6 PAIRED PROPS EYE-LEVEL FIXED!
    # ==================================================================
    taman_specs = [
        ("lush Indonesian neighborhood garden park seen straight-on from across the lawn: layered rich green lawns and colorful bougainvillea/frangipani flowerbeds filling the background side by side, dense leafy shade trees, warm classic park lamp posts at the edges, small wooden garden pergola at the far left back corner — the paving walkway runs only as a flat strip along the bottom edge, never a central path converging to the middle, zero concrete boundary walls", "pagi"),
        ("vibrant Indonesian city mini-park seen straight-on from across the lawn: layered manicured tropical shrubs and blooming hibiscus beds side by side across the background, tall angsana and palm trees, soft rolling grass mounds and a distant park gazebo at the far right — the paved area runs only as a flat strip along the bottom edge, never a central plaza converging to the middle, zero perimeter fences", "siang"),
        ("peaceful Indonesian tropical botanical park corner seen straight-on from across the lawn: dense green lawns and flowering red/yellow garden beds side by side across the background, big spreading banyan-style shade trees, soft park lanterns along the far lawn edge — the cobblestone paving runs only as a flat strip along the bottom edge, never a central walkway converging to the middle", "sore"),
    ]
    for i, (desc, tl) in enumerate(taman_specs):
        add(4, ANCH_OUT[i % len(ANCH_OUT)], "taman_warga", tl, "normal", 1280, 720,
            f"{STYLE_FOLLOW}Wide straight-on eye-level outdoor view of a {desc}. "
            f"Flat clear empty paved park path across bottom ~25% for characters. "
            f"{FLAT_TIMES[tl]}. {NO_PEOPLE}")

    belakang_specs = [
        ("weathered cream back-house wall with one simple wooden back door on the left and a shuttered window, corrugated zinc eave above, outdoor water faucet with a blue plastic bucket beside the door, banana plant and potted herbs along the wall base, packed-earth yard floor", "pagi"),
        ("mossy grey-green plastered backyard wall with a small wooden side door in the middle, stacked terracotta flowerpots with leafy plants beside the door, a mango tree leaning over the wall from the far corner, empty concrete laundry area floor", "siang"),
    ]
    for i, (desc, tl) in enumerate(belakang_specs):
        add(4, ANCH_TERAS[(i + 5) % len(ANCH_TERAS)], "halaman_belakang", tl, "normal", 1280, 720,
            f"{STYLE_FOLLOW}Medium-tight straight-on eye-level Indonesian house backyard utility "
            f"area (open sky visible above back wall): {desc}. Wide flat empty concrete-and-earth "
            f"ground across bottom ~28%. {FLAT_TIMES[tl]}. {NO_PEOPLE}")

    for i, (wall, roof, dside, oside, other, tl) in enumerate([
        ("soft warm cream stucco", "red clay tile roof", "LEFT", "RIGHT", "wide two-pane wooden shuttered window", "siang"),
        ("clean pale dusty-blue plaster", "aged brown clay tile roof", "RIGHT", "LEFT", "wide casement window with modest curtains", "pagi"),
    ]):
        add(4, ANCH_OUT[(i + 2) % len(ANCH_OUT)], "perumahan", tl, "normal", 1280, 720,
            f"{STYLE_FOLLOW}Wide spacious straight-on eye-level exterior view of one modest "
            f"Indonesian suburban house with generous open sky and lawn around it (no front fence): "
            f"{wall}, {roof}. On the {dside} sits a small covered front porch framing one single "
            f"brown wooden entry door with stepping stones straight to it. The {oside} side is "
            f"continuous plaster wall with only a {other}. Leafy shade tree at far edge, flat "
            f"empty ground across bottom ~23%. {FLAT_TIMES[tl]}. {NO_PEOPLE}")

    for i, (desc, tl) in enumerate([
        ("warung makan sederhana (humble rice stall): faded cream-and-green plywood wall, corrugated zinc canopy, clean glass food showcase with generic covered dishes (zero text), wooden bench beside counter", "pagi"),
        ("open-front warung kopi kampung facing the empty road: weathered muted blue-grey timber stall with its serving counter fully open and unobstructed toward the road, hanging blank colorful sachet silhouettes inside the stall opening, glass snack jar case on the counter, low wooden bench beside the counter, tropical banana tree peeking beside", "sore"),
    ]):
        add(4, ANCH_OUT[(i + 3) % len(ANCH_OUT)], "warung", tl, "normal", 1280, 720,
            f"{STYLE_FOLLOW}Straight-on eye-level flat frontal view from directly across the road "
            f"of an Indonesian {desc}, nothing standing between the empty road and the stall front. "
            f"Completely empty flat roadside asphalt across bottom ~26%. {FLAT_TIMES[tl]}. {NO_PEOPLE}")

    add(4, ANCH_OUT[1], "ruko", "siang", "normal", 1280, 720,
        f"{STYLE_FOLLOW}Straight-on eye-level front view of a modest two-story Indonesian ruko "
        f"whose shop stands OPEN and filled with goods: ground floor left two-thirds is one wide "
        f"open kelontong grocery shopfront with wooden shelves holding colorful packaged goods, "
        f"glass jars and hanging plain sachets inside; ground floor right bay holds one single "
        f"narrow painted wooden entry door beside a light switch. Blank weathered white signboard "
        f"above awning (zero text). Upper floor has muted "
        f"cream wall, two shuttered wooden windows, one AC outdoor unit. Flat empty sidewalk "
        f"across bottom ~25%. {FLAT_TIMES['siang']}. {NO_PEOPLE}")

    # 6 PAIRED PROPS EYE-LEVEL FIXED (NO "top tilt"!, wide armless chairs!, straight legs!)
    paired_props = [
        ("v5_kantor_01", "a single dark-walnut rectangular office desk with FOUR simple straight sturdy wooden legs resting flat on the exact same horizontal line, clean flat front apron panel, closed laptop lying flat on top"),
        ("v5_kantor_02", "a single warm-oak rectangular office desk with simple solid side-panel legs and one small drawer box on the right resting completely flat on one straight baseline"),
        ("v5_kantor_01", "a single WIDE ARMLESS office chair (broad flat unobstructed black cushioned seat, simple straight medium backrest, NO armrests at all, four clean straight steel legs resting flat on one baseline, facing three-quarter front)"),
        ("v5_kantor_04", "a single WIDE ARMLESS low wooden guest bench-seat (one broad flat open padded cream seat cushion as wide as a small bench seat, plain low flat wooden backrest panel, completely open sides with NO armrests at all, four clean straight sturdy wooden legs resting flat on one baseline, facing three-quarter front)"),
        ("v5_kafe_01", "a single WIDE ARMLESS minimalist natural-oak cafe chair (broad flat open beige seat cushion, simple low curved wooden backrest, NO armrests at all, four sturdy straight wooden legs resting flat on one baseline, facing three-quarter front)"),
        ("v5_kafe_02", "a single small square warm-wood cafe table with clean straight FOUR sturdy wooden legs resting flat on one horizontal baseline and completely flat bare empty tabletop"),
    ]
    for pkey, desc in (paired_props if include_props else []):
        add(4, f"PAIR::{pkey}", "prop_paired", "netral", "prop", 1024, 1024,
            f"{STYLE_PAIR_PROP}Single isolated {desc}, centered with generous white margin on "
            "a completely pure solid flat white background (#FFFFFF). LOW STRAIGHT-ON EYE-LEVEL "
            "CAMERA directly in front at horizontal furniture height (camera level with the "
            "tabletop/seat edge — almost flat side-front elevation showing FULL vertical height "
            "of legs and only a very thin sliver of the top surface, zero high-angle looking down!). "
            f"Clean crisp ink silhouette, flat even diffused light, pure white background. {NO_PEOPLE}",
            pair_of=pkey)

    return jobs


def parse_args():
    ap = argparse.ArgumentParser(description="BGbank v5 flat-light mass batch (56 aset).")
    ap.add_argument("--refs-dir", default="/content/BGbank/REFERENSI")
    ap.add_argument("--comfy-dir", default="/content/ComfyUI")
    ap.add_argument("--comfy-url", default="http://127.0.0.1:8188")
    ap.add_argument("--workdir", default="/content/bgbank_v5_work")
    ap.add_argument("--batch-name", default="")
    ap.add_argument("--waves", default="1,2,3,4")
    ap.add_argument("--seed-base", type=int, default=950000)
    ap.add_argument("--clip-name", default="qwen_3_4b_fp4_flux2.safetensors")
    ap.add_argument("--target-w", type=int, default=3840)
    ap.add_argument("--no-upload", action="store_true")
    ap.add_argument("--no-props", action="store_true", help="Lewati 6 paired props di wave 4 (batch BG-only).")
    ap.add_argument("--dry-run", action="store_true")
    return ap.parse_known_args()[0]


def main():
    args = parse_args()
    all_jobs = build_jobs(args.seed_base, include_props=not args.no_props)
    want_waves = {int(x.strip()) for x in args.waves.split(",") if x.strip().isdigit()}
    selected = [j for j in all_jobs if j["wave"] in want_waves]
    batch_name = wg.slugify(args.batch_name or "v5_flat_" + datetime.now().strftime("%Y%m%d_%H%M%S"))

    if args.dry_run:
        from collections import Counter
        print(json.dumps({
            "dry_run": True, "batch_name": batch_name, "total": len(selected),
            "by_wave": dict(Counter(j["wave"] for j in selected)),
            "by_category": dict(Counter(j["category"] for j in selected)),
            "unique_anchors": sorted({j["anchor"] for j in selected if not j["anchor"].startswith("PAIR::")}),
        }, ensure_ascii=False, indent=2))
        return

    env_values = {
        "HF_TOKEN": os.environ.get("HF_TOKEN", ""),
        "HF_USERNAME": os.environ.get("HF_USERNAME", ""),
        "SUPABASE_URL": os.environ.get("SUPABASE_URL", ""),
        "SUPABASE_SERVICE_ROLE_KEY": os.environ.get("SUPABASE_SERVICE_ROLE_KEY", ""),
        "SUPABASE_THUMB_BUCKET": os.environ.get("SUPABASE_THUMB_BUCKET", "thumbnails"),
    }
    env_values["HF_DRAFT_REPO"] = f"{env_values['HF_USERNAME']}/bg-drafts" if env_values["HF_USERNAME"] else ""
    if not args.no_upload:
        miss = [k for k in ("HF_TOKEN", "HF_USERNAME", "SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY") if not env_values[k]]
        if miss:
            raise SystemExit("MISSING ENV: " + ", ".join(miss))

    refs_dir = Path(args.refs_dir)
    workdir = Path(args.workdir) / batch_name
    base_dir = workdir / "base_png"
    out_4k = workdir / "4k"
    out_th = workdir / "thumbs"
    base_dir.mkdir(parents=True, exist_ok=True)
    upscaler_pth = Path(args.comfy_dir) / "models/upscale_models/realesr-animevideov3.pth"

    comfy = FastComfyClient(args.comfy_url)
    if not comfy.is_alive():
        raise SystemExit(f"ERROR: ComfyUI tidak menjawab di {args.comfy_url}")

    pair_bg_paths = {}
    uploaded_cache = {}
    total_ok = total_uploaded = total_fail_up = 0
    t_all0 = time.time()
    print(f"[start] batch={batch_name} total_jobs={len(selected)} waves={sorted(want_waves)}", flush=True)

    for wnum in sorted(want_waves):
        wjobs = [j for j in selected if j["wave"] == wnum]
        if not wjobs:
            continue
        t_w0 = time.time()
        print(f"\n=== WAVE {wnum} ({len(wjobs)} jobs) ===", flush=True)
        wave_base_items = []
        wave_meta = {}
        for job in wjobs:
            if job["anchor"].startswith("PAIR::"):
                pkey = job["anchor"].split("PAIR::", 1)[1]
                ref_path = pair_bg_paths.get(pkey)
                if not ref_path or not Path(ref_path).is_file():
                    print(f"[{job['index']}] SKIP paired BG missing: {pkey}", flush=True)
                    continue
                ref_label = f"paired:{Path(ref_path).name}"
            else:
                ref_path = refs_dir / job["anchor"]
                if not ref_path.is_file():
                    print(f"[{job['index']}] SKIP anchor missing: {ref_path}", flush=True)
                    continue
                ref_label = job["anchor"]

            ck = str(ref_path)
            if ck not in uploaded_cache:
                uploaded_cache[ck] = comfy.upload_ref(ref_path)
            sub_tag = job["pair_key"] or job["pair_of"] or job["category"]
            stem = f"{batch_name}_w{wnum}_{job['index']:03d}_{sub_tag}_{job['time']}_{job['seed']}"
            amp = 0.45 if job["kind"] == "pano" else (0.7 if job["kind"] == "prop" else 0.5)
            wf = build_workflow_01(
                prompt=job["prompt"], ref_image_name=uploaded_cache[ck], seed=job["seed"],
                width=job["w"], height=job["h"], anchor_megapixels=amp,
                clip_name=args.clip_name, filename_prefix=stem)
            try:
                pid = comfy.queue(wf)
                png_bytes, tinfo = comfy.wait_and_download(pid)
            except Exception as exc:
                print(f"[{job['index']}] GAGAL {stem}: {exc}", flush=True)
                continue
            out_png = base_dir / f"{stem}.png"
            out_png.write_bytes(png_bytes)
            if job["pair_key"] and job["kind"] == "normal":
                pair_bg_paths[job["pair_key"]] = out_png
            wave_base_items.append((str(out_png), job["kind"]))
            wave_meta[out_png.name] = (job, stem, ref_label, tinfo)
            total_ok += 1
            print(f"[w{wnum} {len(wave_base_items)}/{len(wjobs)}] OK {sub_tag} srv={tinfo['srv_exec_s']}s", flush=True)

        comfy.free_vram()
        up_res = upscale_batch_v4(wave_base_items, out_4k, out_th, upscaler_pth, target_w=args.target_w)
        if not args.no_upload and up_res:
            uploader = wg.BatchUploader(env_values=env_values, upload_every=6, workdir=workdir)
            uploader.start()
            for pname, uinfo in up_res.items():
                job, stem, ref_label, tinfo = wave_meta[pname]
                fn = Path(uinfo["out_4k"]).name
                hf_path = f"{job['category']}/{batch_name}/{fn}"
                row = {
                    "batch_name": batch_name,
                    "category": job["category"],
                    "status": "draft",
                    "rating": None,
                    "notes": None,
                    "prompt": job["prompt"],
                    "negative_prompt": None,
                    "seed": job["seed"],
                    "model_name": f"flux-2-klein-4b-Q8_0.gguf+{args.clip_name}",
                    "ref_image": ref_label,
                    "workflow_json": {
                        "wave": wnum, "kind": job["kind"], "w": job["w"], "h": job["h"],
                        "pair_key": job["pair_key"], "pair_of": job["pair_of"],
                        "lighting": "flat_overcast",
                        "srv_exec_s": tinfo.get("srv_exec_s"), "upscale_s": uinfo.get("upscale_s"),
                        "upscaler": "realesr-animevideov3.pth",
                    },
                    "hf_draft_path": hf_path,
                    "hf_perm_path": None,
                    "thumb_path": hf_path,
                }
                uploader.add({"row": row, "file_4k": uinfo["out_4k"], "file_thumb": uinfo["out_thumb"]})
            uploader.finish()
            total_uploaded += uploader.done_count
            total_fail_up += uploader.failed_count
            print(f"=== WAVE {wnum} DONE in {time.time()-t_w0:.1f}s | uploaded={uploader.done_count} fail={uploader.failed_count} ===",
                  flush=True)

    print(f"\n[ALL DONE] batch={batch_name} total_gen={total_ok} total_uploaded={total_uploaded} "
          f"fail_upload={total_fail_up} elapsed={time.time()-t_all0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
