#!/usr/bin/env python3
"""
sample_v4_mass.py — Batch massal BGbank v4 (108 aset: 72 BG normal 4K +
12 prop pasangan 1:1 latar putih #FFFFFF + 24 panorama wf01 1920x768,
dieksekusi wave demi wave dan langsung di-upload ke HF & Supabase!).

Seluruh aturan feedback user (termasuk v3_preview 29 Des 2026) diterapkan:
  1. Style mengikuti referensi (wf01 anchor 0.5 MP / pano 0.45 MP).
  2. Fix 2-pintu: deskripsi afirmatif 1 pintu kayu + sisi lain jendela/
     shutter/dinding polos (tanpa mengulang "NO double door / second door").
  3. Standar TSB_SEQUENCER action_stage: plafon tipis ~12%, baseboard rendah
     ~78-79%, lantai bawah kosong rata ~21-25%, pintu ~48-56% diputar.
  4. Feedback v3_preview:
     - `ruang_tamu`: TANPA floor lamp / lampu berdiri di samping sofa;
       sofa hadap kamera, lantai bawah kosong (0 blok TV).
     - `kamar`: TANPA lampu meja/nakas (tidak lazim di rumah Indonesia
       biasa), TANPA jendela luar, ranjang menyamping horizontal, pintu
       kayu terpisah jauh dari lemari.
     - `kantor`: dicetak CLEAN TANPA meja kerja! Lalu Wave 4 mencetak
       `meja_kantor` & `kursi_kantor` terpisah di latar putih #FFFFFF
       memakai BG kantor tersebut sebagai referensi (2-Pass Paired!).
     - `kafe_modern`: dicetak CLEAN TANPA meja/kursi di tengah lantai!
       Lalu Wave 4 mencetak `kursi_kafe` & `meja_kafe` terpisah di latar
       putih #FFFFFF memakai BG kafe tersebut sebagai referensi!
  5. NOL pos_ronda tambahan. Panorama 100% wf01 (22.7s/gambar, asimetris,
     termasuk jalur jogging mirror-safe tanpa bangku/ikon unik).
  6. Eksekusi wave-by-wave (gen -> free_vram -> upscale realesr-animevideov3
     -> upload HF+Supabase langsung) agar aman terhadap putus koneksi &
     hasil langsung muncul di web kurasi tiap ~7 menit.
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
import worker_generate as wg  # noqa: E402

STYLE_FOLLOW = (
    "REFERENCE USAGE RULE: Borrow ONLY the exact 2D art style, linework, "
    "shading grain, and color harmony from the reference image — keep the "
    "style identical. Invent a fresh layout and fresh wall colors suited to "
    "the description below. "
)

STYLE_PAIR_PROP = (
    "REFERENCE USAGE RULE: Match the exact 2D art style, ink outline weight, "
    "color palette, and wood/fabric tones of the attached room background "
    "image so this furniture belongs in that exact room. "
)

NO_PEOPLE = "NO people, NO characters, NO crowds, NO readable text, NO logos, NO watermarks."

TIMES = {
    "pagi": "soft bright morning daylight, pale clear sky, crisp balanced exposure",
    "siang": "bright balanced tropical midday daylight, clear light-blue sky with soft clouds",
    "sore": "warm late-afternoon golden sunlight, bright and clearly readable (never dark)",
}

# Proven flat-overcast lighting (test_deshadow_ab.py, 29 Des 2026):
# Menghapus SEMUA pemicu arah cahaya (sunlight/golden/clear blue sky/morning/afternoon)
# sambil menjaga warna hangat natural Indonesia (tidak menjadi abu/dingin).
FLAT_TIMES = {
    "pagi": "uniform flat overcast ambient lighting, completely diffused wrap-around illumination from a calm pale-cloudy sky, even low-contrast matte exposure across every wall, furniture, and floor tile, preserving natural warm pastel tones with only faint subtle crevice shading",
    "siang": "soft bright overcast cloudy-day ambient lighting, diffused wrap-around illumination from a uniform pale hazy sky, flat even low-contrast exposure across every wall, roof, door, and ground surface, natural balanced matte colors with faint subtle shading only right beneath edges",
    "sore": "soft warm-tinted overcast ambient lighting, completely diffused wrap-around glow from a uniform pale warm-cream cloudy sky, flat even low-contrast matte exposure across every wall and ground surface with gentle warm hues and zero directional beams",
}

# Anchor pool per domain (semua ada di BGbank/REFERENSI/)
ANCH_TERAS = [
    "TERAS_DEPAN_RUMAH (1).jpeg", "TERAS_DEPAN_RUMAH (2).jpg",
    "TERAS_DEPAN_RUMAH (3).jpg", "TERAS_DEPAN_RUMAH (4).jpg",
    "TERAS_DEPAN_RUMAH (5).jpg", "TERAS_DEPAN_RUMAH (6).jpg",
    "TERAS_DEPAN_RUMAH (8).jpeg", "TERAS_DEPAN_RUMAH (9).jpeg",
    "TERAS_DEPAN_RUMAH (10).jpeg", "TERAS_DEPAN_RUMAH (11).jpeg",
    "TERAS_DEPAN_RUMAH (12).jpeg", "TERAS_DEPAN_RUMAH (13).jpeg",
    "TERAS_DEPAN_RUMAH_KONTRAKAN.jpg",
]
ANCH_RT = [
    "RUANG_TAMU (1).jpg", "RUANG_TAMU (2).jpg", "RUANG_TAMU (3).jpg",
    "RUANG_TAMU (4).jpg", "RUANG_TAMU (5).jpg",
    "RUANG_TAMU (1).jpeg", "RUANG_TAMU (2).jpeg",
]
ANCH_KAMAR = ["KAMAR (1).jpg", "KAMAR (2).jpg", "KAMAR (3).jpg", "KAMAR (4).jpg"]
ANCH_OUT = [
    "AGEN1sahabatmukadua_env_JALAN_KAMPUNG_CERAH_PANORAMA.jpg",
    "AGEN1sahabatmukadua_env_PINGGIR_JALAN_DEKAT_GANG.jpg",
    "AGEN1sahabatmukadua_env_PINGGIR_JALAN_TONG_SAMPAH_PAGI.jpg",
    "BARU2susi_env_JALAN_GANG_RUMAH_PAK_SLAMET.jpg",
    "BARU2susi_env_JALAN_RAYA_GANG_RUMAH_PAK_SLAMET.jpg",
    "jalan_panjang_dekatkampus _4_.jpeg",
]
ANCH_PANO = [
    "prop_jalanan11.jpg",
    "AGEN1sahabatmukadua_env_JALAN_KAMPUNG_CERAH_PANORAMA.jpg",
    "BARU2susi_env_JALAN_GANG_RUMAH_PAK_SLAMET.jpg",
    "TERAS_DEPAN_RUMAH (10).jpeg",
    "TERAS_DEPAN_RUMAH (1).jpeg",
    "jalan_panjang_dekatkampus _4_.jpeg",
]


def pano_surface_v4(tag):
    """Permukaan strip pano harus cocok dengan adegan (instruksi user 1 Jan
    2027): sawah/desa = jalan tanah, kota/perumahan = aspal, gang = paving,
    jogging = paving track. Bukan semua aspal/paving."""
    t = tag.lower()
    if any(k in t for k in ("sawah", "desa_sore", "desa_bukit", "kebun", "sawit")):
        return ("packed-earth dirt lane (jalan tanah desa, bukan aspal) "
                "running horizontally across the entire bottom")
    if "desa_asri" in t:
        return ("clean light-grey concrete-paved village lane (jalan cor desa, "
                "bukan aspal hitam) running horizontally across the entire bottom")
    if any(k in t for k in ("gang", "pinggir_sekolah", "pinggir_masjid")):
        return ("stone-paved / concrete lane (paving blok) running horizontally "
                "across the entire bottom")
    if "jogging" in t:
        return ("flat paving jogging path running horizontally across the entire bottom")
    if "jalan_jembatan" in t:
        return ("paved canal-side walkway running horizontally across the entire bottom")
    return ("clean asphalt roadway with paving sidewalk, running horizontally "
            "across the entire bottom — ground surface matching this town scene")


def build_jobs(seed_base=840000, lighting="flat"):
    tbank = FLAT_TIMES if lighting == "flat" else TIMES
    jobs = []
    seq = [0]

    def add(wave, anchor, category, time_lbl, kind, w, h, prompt, pair_key="", pair_of=""):
        seq[0] += 1
        jobs.append({
            "wave": wave, "index": seq[0], "anchor": anchor,
            "category": category, "time": time_lbl, "kind": kind,
            "w": w, "h": h, "seed": seed_base + seq[0] * 131,
            "prompt": prompt, "pair_key": pair_key, "pair_of": pair_of,
        })

    # ==================================================================
    # WAVE 1 (24): 12 TERAS RUMAH + 12 RUANG TAMU (approved winners!)
    # ==================================================================
    teras_specs = [
        ("warm faded sage-green plaster wall with subtle damp base", "corrugated zinc porch awning on timber posts", "RIGHT", "LEFT", "simple louvred wooden window with beige curtain and one potted fern at the far corner", "pagi"),
        ("weathered warm cream stucco with red-brick lower wainscot", "classic terracotta clay-tile overhang", "LEFT", "RIGHT", "brown wooden double-pane shuttered window and a low timber bench tucked under it", "siang"),
        ("clean matte light-grey modern stucco with vertical wood-slat accent on far corner", "slim black aluminium canopy roof", "CENTER-RIGHT", "LEFT", "wide black-framed window with sheer white curtain and a single minimalist planter pot at the far edge", "pagi"),
        ("soft muted ochre-yellow plaster with slight age patina", "pitched clay tile overhang supported by two slender cream columns at outer ends", "CENTER-LEFT", "RIGHT", "classic wooden window with pale floral curtain and hanging green plant at the far corner", "sore"),
        ("faded dusty blue-grey plaster wall with white window trim", "low zinc-and-timber lean-to veranda roof", "RIGHT", "LEFT", "wooden casement window, old wall mailbox beside it, and potted sansevieria at the outer edge", "siang"),
        ("warm peach-cream painted wall with natural stone lower plinth", "flat-edged terracotta tiled porch roof", "LEFT", "RIGHT", "two-pane window with dark-brown wooden frame and a simple rattan stool at the far right corner", "pagi"),
        ("humble muted olive-tan kontrakan plaster wall", "aged corrugated metal eaves with steel slim poles", "CENTER-RIGHT", "LEFT", "small barred wooden window, light switch, and doormat right below the entry", "sore"),
        ("clean matte warm off-white minimalist EXTERIOR facade wall with grey lower trim", "low-pitched dark clay-tile roof with wide eaves over an open-front terrace, open yard and a strip of sky visible above the roofline", "LEFT", "RIGHT", "tall aluminium-framed window with rolled blind and small potted monstera at the far right", "siang"),
        ("weathered terracotta-beige village home plaster", "traditional clay-tile joglo-inspired porch overhang", "RIGHT", "LEFT", "carved-frame modest wooden window and old long wooden bench far on the left side", "pagi"),
        ("soft pale mint-grey painted plaster wall", "brown-painted timber veranda awning with clay tiles", "CENTER-LEFT", "RIGHT", "plain wooden window with tied curtain and two small clay pots tucked at the far corner", "siang"),
        ("pale warm taupe plastered kontrakan petak facade", "simple grey steel awning covering the raised tiled porch", "RIGHT", "LEFT", "wooden window with modest patterned curtain and laundry hook rack on the far side", "pagi"),
        ("muted ivory plaster with subtle exposed-brick corner column", "rustic clay-tile porch roof on sturdy brown timber beams", "LEFT", "RIGHT", "simple shuttered window and garden shrubs strictly at the far right outer edge", "sore"),
    ]
    for i, (wall, roof, dside, oside, other_desc, tl) in enumerate(teras_specs):
        prompt = (
            f"{STYLE_FOLLOW}Medium-tight straight-on eye-level front view of a unique Indonesian "
            f"house terrace (action stage framing, no front fence): {wall}, {roof}, low tiled "
            f"shallow veranda raised one concrete step above empty ground, the house front wall "
            f"and entry door directly behind the veranda (a house veranda, never an empty carport "
            f"bay). On the {dside} side stands one large clearly framed brown wooden single-leaf "
            f"entry door (~50% frame height) with handle and light switch plate, standing "
            f"DIRECTLY UNDER the projecting porch roof/awning so the awning shades the doorway "
            f"(the door is centered beneath the porch cover — never a detached central canopy "
            f"projecting over empty wall while the door sits uncovered off to the side). The {oside} side "
            f"has only {other_desc}. Spacious OPEN surroundings: wide yard with glimpses of "
            f"neighboring rooftops and leafy green trees at the far left and right edges (never a "
            f"narrow yard squeezed shut between tall blank side walls). Open unobstructed porch "
            f"with flat empty walkway ground across bottom ~24%. "
            f"{TIMES[tl]}. {NO_PEOPLE}"
        )
        add(1, ANCH_TERAS[i % len(ANCH_TERAS)], "teras_depan", tl, "normal", 1280, 720, prompt)

    rt_specs = [
        ("weathered soft pale-blue painted walls", "modest dark-wood-framed 3-seat sofa with muted grey cushions", "RIGHT", "LEFT", "wall calendar and round wall clock", "off-white 40x40 ceramic tile floor", "pagi"),
        ("warm weathered cream-ochre plaster walls", "cozy warm-brown fabric 3-seat sofa with two plain cushions", "LEFT", "RIGHT", "wall-mounted electric fan and framed countryside painting", "cream ceramic tile floor", "siang"),
        ("clean matte warm off-white walls with split AC high above", "sleek muted sage-green fabric 3-seat sofa", "RIGHT", "LEFT", "framed minimalist botanical wall print and wall clock", "light-grey porcelain tile floor", "sore"),
        ("warm faded beige-sand plaster walls with wooden baseboard", "wooden-and-rattan sofa with pale cream cushions (completely clear seat area, nothing in front of the seats)", "RIGHT", "LEFT", "framed mountain landscape painting above the cabinet", "off-white tiled floor", "pagi"),
        ("muted pale sage-green painted plaster walls", "simple dark-brown faux-leather sofa with cream throw pillows", "LEFT", "RIGHT", "small framed family-style silhouette picture and wall-mounted oscillating fan", "warm beige ceramic tile floor", "siang"),
        ("soft warm ivory plaster with lower half painted pale grey-beige", "humble light-blue woven fabric 3-seat sofa", "RIGHT", "LEFT", "modest wall calendar, light switch, and small decorative wall shelf with books", "standard cream 40x40 tile floor", "pagi"),
        ("clean matte pale greige modern family room wall with split AC", "compact charcoal-grey fabric sofa facing straight forward", "LEFT", "RIGHT", "two modest framed geometric abstract prints above the sofa", "soft light-taupe tiled floor", "sore"),
        ("warm pale peach-cream weathered kontrakan walls", "classic carved-arm dark timber Indonesian sofa with dusty-maroon cushions", "RIGHT", "LEFT", "round antique wall clock and framed village scenery print", "aged cream ceramic tile floor", "siang"),
        ("soft cool pale-grey painted walls with simple plain ceiling", "warm mustard-ochre fabric 3-seat sofa with neutral cushions", "LEFT", "RIGHT", "wall-mounted fan and simple framed green-leaf illustration", "clean off-white tile floor", "pagi"),
        ("warm muted cream walls with subtle aged patina", "pale-beige fabric sofa (completely clear seat area, nothing in front of the seats)", "RIGHT", "LEFT", "framed coastal picture and small wall thermometer/clock", "standard light ceramic tile floor", "sore"),
        ("clean pale sand-white walls with slim wooden wall molding", "muted dusty-blue fabric 3-seat sofa", "LEFT", "RIGHT", "framed calm landscape print and neat light switch plate", "pale warm-grey tile floor", "siang"),
        ("faded pale mint-cream rental living room walls", "humble brown wooden bench-sofa with patterned woven Indonesian cushions", "RIGHT", "LEFT", "wall calendar, small mirror or painting, and oscillating wall fan", "cream 40x40 ceramic tile floor", "pagi"),
    ]
    for i, (wall, sofa, dside, wside, decor, floor_desc, tl) in enumerate(rt_specs):
        # Feedback v3_preview: TANPA lampu berdiri samping sofa, TANPA blok hitam TV!
        prompt = (
            f"{STYLE_FOLLOW}Strict medium-tight 16:9 straight-on eye-level Indonesian living room "
            f"interior (thin plain ceiling ~12% top, baseboard LOW at ~79% leaving ~21% completely "
            f"empty flat {floor_desc} across bottom). {wall}. Pushed flat against the back wall "
            f"sits a {sofa} facing straight toward the camera (nothing beside the sofa armrests, "
            f"clean open walls around sofa, clear uncluttered corners; the seat cushions and the "
            f"floor directly in front of every seat are COMPLETELY CLEAR and unobstructed — no "
            f"coffee table, tray, plant, cabinet or any object standing in front of, on, or "
            f"overlapping the sofa seats). On the {dside} side of the "
            f"back wall stands one large ordinary wooden panel entry door (~52% frame height, "
            f"clear rectangular frame, light switch beside it). A single modest curtained window "
            f"opens on the far {wside} side wall edge. Back-wall decor: {decor}. Wide open empty "
            f"foreground floor (television off-camera behind the viewer). {TIMES[tl]}. {NO_PEOPLE}"
        )
        add(1, ANCH_RT[i % len(ANCH_RT)], "ruang_tamu", tl, "normal", 1280, 720, prompt)

    # ==================================================================
    # WAVE 2 (24): PERUMAHAN 6 + RUKO 4 + WARUNG 4 + KORIDOR_KOS 4 + KAMAR 6
    # ==================================================================
    perum_specs = [
        ("warm cream plaster", "red-orange clay tile roof", "LEFT", "RIGHT", "wide two-pane wooden shuttered window", "pagi"),
        ("soft sage-green stucco", "aged brown clay tile roof", "RIGHT", "LEFT", "casement wooden window and small planter box", "siang"),
        ("clean pale grey modern matte plaster", "flat charcoal-grey tiled roof", "LEFT", "RIGHT", "large black-framed living window with white curtains", "siang"),
        ("pale butter-yellow painted plaster", "classic curved terracotta roof", "RIGHT", "LEFT", "wooden double window with pale curtains and low flowerbed", "sore"),
        ("warm off-white brick plaster with stone plinth", "limasan brown clay-tile roof", "LEFT", "RIGHT", "wide shuttered wooden window and wooden bench tucked under eaves", "pagi"),
        ("muted dusty-blue plaster with white trim", "dark terracotta pitched roof", "RIGHT", "LEFT", "simple tall twin window with modest curtains", "sore"),
    ]
    for i, (wall, roof, dside, oside, other, tl) in enumerate(perum_specs):
        prompt = (
            f"{STYLE_FOLLOW}Wide spacious straight-on eye-level exterior view of one modest "
            f"Indonesian suburban house set comfortably back with generous open sky and wide "
            f"lawn around it (no front fence or gate): {wall}, {roof}. On the {dside} sits a "
            f"small covered front porch framing one single brown wooden entry door with stepping "
            f"stones leading straight to it. The {oside} facade is continuous masonry featuring "
            f"only a {other}. Small green shrubs, grass tufts and potted plants along BOTH side "
            f"edges of the facade (never a tall blank side wall closing the frame), leafy tropical "
            f"shade tree far at the outer edge, flat empty ground strip across bottom ~23%. "
            f"{TIMES[tl]}. {NO_PEOPLE}"
        )
        add(2, ANCH_OUT[i % len(ANCH_OUT)], "perumahan", tl, "normal", 1280, 720, prompt)

    ruko_specs = [
        ("open kelontong grocery shopfront with wooden shelves holding colorful packaged goods, glass jars and hanging sachets", "muted cream upper wall", "RIGHT", "LEFT", "two shuttered wooden windows and one AC outdoor unit", "siang"),
        ("open warung makan front with glass food display case of covered dishes and a plain hanging board (blank, zero text)", "warm off-white upper wall", "LEFT", "RIGHT", "two brown-framed windows and small striped canvas awning", "pagi"),
        ("open clothing shop front with racks of plain hanging garments and folded garments on wooden shelves", "soft terracotta-beige upper wall", "RIGHT", "LEFT", "two simple glass windows with pale curtains and AC unit", "sore"),
        ("open phone-accessories shopfront with boxed-goods shelves and a display counter", "pale grey-cream upper wall", "LEFT", "RIGHT", "shuttered upper windows and neat flat rain canopy", "siang"),
    ]
    for i, (shutter, uwall, dside, oside, upper, tl) in enumerate(ruko_specs):
        prompt = (
            f"{STYLE_FOLLOW}Straight-on eye-level front view of a modest two-story Indonesian "
            f"shop-house (ruko) whose ground-floor shop stands OPEN and filled with goods: ground "
            f"floor {oside} two-thirds is one wide open shopfront revealing {shutter} inside; "
            f"ground floor {dside} bay holds one single narrow painted wooden entry door beside a "
            f"small light switch. Plain blank weathered signboard above the "
            f"awning (empty, zero text). Upper story has {uwall}, {upper}. Edges of neighboring "
            f"pastel ruko peek at far sides. Empty flat concrete sidewalk and asphalt edge across "
            f"bottom ~25%. {TIMES[tl]}. {NO_PEOPLE}"
        )
        add(2, ANCH_OUT[(i + 1) % len(ANCH_OUT)], "ruko", tl, "normal", 1280, 720, prompt)

    warung_specs = [
        ("warung kopi and snack stall", "muted teal plywood wall under sloping corrugated zinc canopy", "pagi"),
        ("warung makan (humble Indonesian rice stall)", "faded cream-and-sage plaster wall with glass food showcase (etalase kaca)", "siang"),
        ("warung sembako (modest corner sundry kiosk)", "warm weathered blue-grey painted timber wall with hanging plain colorful sachet silhouettes", "sore"),
        ("simple roadside warung gorengan", "worn brown wooden counter under weathered zinc roof and faded green canvas awning", "pagi"),
    ]
    for i, (kind_desc, mat_desc, tl) in enumerate(warung_specs):
        prompt = (
            f"{STYLE_FOLLOW}Straight-on eye-level FLAT FRONTAL view from directly across the road "
            f"of a humble Indonesian {kind_desc} standing at the road edge: {mat_desc}, open serving "
            f"counter facing the camera with completely clear unobstructed empty asphalt between "
            f"camera and counter (nothing standing in front of the stall), clean glass display "
            f"case holding generic simple jars and covered trays (no readable brand text), long "
            f"wooden bench tucked beside the counter, leafy banana or mango tree peeking at the far "
            f"side. Completely empty flat roadside asphalt across bottom ~26%. {TIMES[tl]}. {NO_PEOPLE}"
        )
        add(2, ANCH_OUT[(i + 2) % len(ANCH_OUT)], "warung", tl, "normal", 1280, 720, prompt)

    kos_specs = [
        ("modern exclusive boarding-house corridor (selasar kos eksklusif)", "clean matte warm-cream and light-grey walls, dark walnut room doors with small blank steel number plates", "pagi"),
        ("modest Indonesian rental-unit corridor (selasar kontrakan petak)", "weathered pale-sage plaster wall, brown wooden room doors with small doormats and a slim shoe rack tucked against the wall", "siang"),
        ("quiet upper-floor kos corridor hallway", "soft warm ivory plaster wall, slim wooden shoe rack, clean off-white porcelain floor, neat row of warm oak room doors", "sore"),
        ("simple older boarding-house corridor walkway", "pale ochre-cream wall under a sloping corrugated canopy roof, dark-brown wooden room doors with small doormats", "pagi"),
    ]
    for i, (title, detail, tl) in enumerate(kos_specs):
        prompt = (
            f"{STYLE_FOLLOW}Strict medium-tight 16:9 straight-on eye-level FRONTAL view of an "
            f"Indonesian {title} facing a FLAT BACK WALL straight-on (camera directly in front "
            f"of the wall in a wide horizontal composition, NOT looking along a corridor, NO "
            f"one-point perspective down a hallway): {detail}. The corridor wall is WIDE and "
            f"roomy like a long background canvas, NEVER cramped: only THREE closed room doors "
            f"in one horizontal row, each door spaced VERY widely apart with broad bare wall "
            f"panels between them (each room bay generously wide, doors occupying only a small "
            f"fraction of the total width, no tight/squeezed spacing). Each door ~52% frame "
            f"height with a full clear rectangular frame completely visible and unobstructed, "
            f"small doormat in front of each. "
            f"Thin ceiling or canopy strip above (~12% top). Flat empty tiled walkway floor "
            f"across the bottom ~25% where characters can stand. {FLAT_TIMES[tl]}. {NO_PEOPLE}"
        )
        add(2, ANCH_TERAS[i % len(ANCH_TERAS)], "koridor_kos", tl, "normal", 1280, 720, prompt)

    kamar_specs = [
        ("warm faded pale-olive plaster walls", "RIGHT", "LEFT", "muted dusty-blue cotton blanket", "wall calendar, wooden peg rack with towel, oscillating wall fan", "pagi"),
        ("warm muted cream plaster with subtle patina", "LEFT", "RIGHT", "sage-green woven blanket", "small framed picture, hanging shirt hooks, small bare wooden stool holding a water glass", "siang"),
        ("soft faded peach-beige plaster walls", "RIGHT", "LEFT", "terracotta-brown cotton blanket", "wall fan, light switch, modest hanging mirror and neat shelf with folded clothes", "sore"),
        ("pale muted blue-grey painted rental walls", "LEFT", "RIGHT", "soft cream-and-navy plaid blanket", "wall calendar, peg rack with hanging towel, small bare plastic side stool", "pagi"),
        ("warm pale sand-beige plaster walls", "RIGHT", "LEFT", "faded teal cotton blanket", "round small clock, oscillating wall fan, plain low wooden study desk pushed against far side wall (empty top)", "siang"),
        ("soft weathered ivory-yellow plaster walls", "LEFT", "RIGHT", "dusty-maroon simple cotton blanket", "small wall calendar, wooden hook rack, clean wall plug socket beside bedside", "pagi"),
    ]
    for i, (wall, bside, dside, blanket, props, tl) in enumerate(kamar_specs):
        # Feedback v3_preview: TANPA lampu meja/nakas! + windowless + ranjang menyamping!
        prompt = (
            f"{STYLE_FOLLOW}Strict medium-tight 16:9 straight-on eye-level lived-in Indonesian "
            f"middle-lower bedroom interior (thin ceiling ~12% top, baseboard LOW at ~78%, ~22% "
            f"completely empty flat ceramic tile floor across bottom). {wall} (NOT sterile white). "
            f"Strictly windowless interior room (plain continuous walls). Placed HORIZONTALLY "
            f"sideways flat against the {bside} back wall sits a modest wooden single bed "
            f"(side-profile view showing full length, two pillows, {blanket}). On the {dside} side "
            f"of the back wall stands one large warm medium-brown wooden panel entry door (~52% "
            f"frame height, clear frame, light switch beside it). The back wall beside the door "
            f"stays completely bare and flat with nothing standing anywhere near the door, so "
            f"the whole door leaf stays fully visible and completely unobstructed. Simple everyday "
            f"Indonesian details: "
            f"{props}. Clean bare surfaces without any bedside lamp or table lamp. "
            f"{TIMES[tl]}. {NO_PEOPLE}"
        )
        add(2, ANCH_KAMAR[i % len(ANCH_KAMAR)], "kamar", tl, "normal", 1280, 720, prompt)

    # ==================================================================
    # WAVE 3 (24): DAPUR 6 + HALAMAN_BELAKANG 4 + TAMAN_WARGA 4
    #              + KANTOR CLEAN 5 + KAFE_MODERN CLEAN 5
    # ==================================================================
    dapur_specs = [
        ("warm cream plaster upper wall, pale-beige ceramic half-wall backsplash", "concrete-and-tile counter with closed wooden base cabinets, 2-burner gas stove, stainless sink, dish rack, water gallon dispenser", "pagi"),
        ("soft pale-sage upper wall, off-white square tile backsplash", "modest dark-timber counter with painted cabinet doors, gas stove, wall spice shelf, hanging utensils, small window over sink", "siang"),
        ("weathered warm ivory plaster, muted terracotta-beige tile strip", "humble Indonesian village kitchen with rice cooker, water dispenser, gas stove, plastic dish rack, small wooden window", "pagi"),
        ("clean matte off-white walls, light-grey modern tile backsplash", "neat minimalist tiled kitchen counter with lower cabinet doors, sleek sink, spice jars shelf, small exhaust hood", "siang"),
        ("pale warm ochre plaster with subtle patina, white backsplash", "cozy rental kitchen counter, stainless sink, hanging ladle rack, dish drainer, water gallon corner, small wall clock", "sore"),
        ("muted pale blue-grey plaster, cream ceramic backsplash", "tidy modest kitchen counter with closed turquoise-painted base doors, 2-burner stove, small window with light curtain", "pagi"),
    ]
    for i, (wall, counter, tl) in enumerate(dapur_specs):
        prompt = (
            f"{STYLE_FOLLOW}Strict medium-tight 16:9 straight-on eye-level modest Indonesian home "
            f"kitchen interior (thin ceiling ~12% top, baseboard LOW at ~78%, ~22% completely empty "
            f"flat ceramic tile floor across bottom). {wall}. Along the back wall sits a {counter}. "
            f"One small shuttered kitchen window lets in soft daylight. Wide uncluttered empty "
            f"foreground floor (no dining table blocking the center). {TIMES[tl]}. {NO_PEOPLE}"
        )
        add(3, ANCH_RT[i % len(ANCH_RT)], "dapur", tl, "normal", 1280, 720, prompt)

    belakang_specs = [
        ("weathered cream back-house wall, corrugated zinc eaves, simple clothesline wire across one side, plastic bucket near outdoor faucet (keran)", "pagi"),
        ("muted grey concrete back wall of neighbor house, banana tree and potted herbs at far corners, empty stone-paved utility yard", "siang"),
        ("faded pale-sage back wall with single wooden back door on the left, tiled laundry tub corner on far right, clear open cement floor", "sore"),
        ("warm weathered brick-and-plaster backyard wall, mango tree branches leaning from far corner, modest hanging mop and bucket tucked aside", "pagi"),
    ]
    for i, (desc, tl) in enumerate(belakang_specs):
        prompt = (
            f"{STYLE_FOLLOW}Medium-tight straight-on eye-level Indonesian house backyard view "
            f"(halaman belakang rumah kampung, action stage framing): {desc}. Wide flat empty "
            f"concrete-and-earth ground across the bottom ~25% for characters. "
            f"{TIMES[tl]}. {NO_PEOPLE}"
        )
        add(3, ANCH_TERAS[(i + 3) % len(ANCH_TERAS)], "halaman_belakang", tl, "normal", 1280, 720, prompt)

    taman_specs = [
        ("calm Indonesian neighborhood park (taman warga RT) with wide paving-block plaza, shade trees at far corners, low trimmed bushes, faint neighborhood rooftops behind", "pagi"),
        ("community courtyard badminton court edge with painted faint green-white concrete ground, shady tropical trees behind a low brick curb, open sky", "siang"),
        ("quiet Indonesian urban mini-park lawn bordered by low concrete path, ketapang trees filtering golden sunbeams, clear open paving foreground", "sore"),
        ("modest housing-complex green corner park with flowering bougainvillea bushes along far back edge, shade trees, wide flat empty paved walkway across bottom", "pagi"),
    ]
    for i, (desc, tl) in enumerate(taman_specs):
        prompt = (
            f"{STYLE_FOLLOW}Wide straight-on eye-level outdoor view of a {desc}. "
            f"Completely empty flat paved ground across bottom ~28% for characters to stand "
            f"and walk freely. {TIMES[tl]}. {NO_PEOPLE}"
        )
        add(3, ANCH_OUT[i % len(ANCH_OUT)], "taman_warga", tl, "normal", 1280, 720, prompt)

    # 5 KANTOR CLEAN (TANPA MEJA!) -> dipasangkan di Wave 4!
    kantor_specs = [
        ("kantor_01", "clean matte pale cool-grey plaster walls, vertical-blind window on the left, wall-mounted split AC, blank white whiteboard, round wall clock, tall grey metal filing cabinet tucked far left", "RIGHT", "dark walnut wood", "pagi"),
        ("kantor_02", "clean warm off-white office walls, wide horizontal-blind window on the right, AC unit, cork noticeboard (blank pins only), slim wooden bookshelf tucked far right", "LEFT", "warm oak wood", "siang"),
        ("kantor_03", "neat pale sage-grey office walls, vertical window blinds on left, blank glass whiteboard, small wall clock, low steel storage credenza far left corner", "RIGHT", "matte charcoal-brown wood", "pagi"),
        ("kantor_04", "modest Indonesian small-business admin room, pale cream matte walls, curtained frosted window on left, wall calendar, small metal filing cabinet far right", "CENTER-RIGHT", "medium teak wood", "sore"),
        ("kantor_05", "tidy modern startup office wall, light warm-greige plaster with subtle slim vertical wood slat panel on far left, split AC, blank whiteboard, potted indoor plant in far corner", "RIGHT", "light natural ash wood", "siang"),
    ]
    for i, (pkey, detail, dside, wood, tl) in enumerate(kantor_specs):
        # Feedback v3_preview: WAJIB TANPA MEJA!
        prompt = (
            f"{STYLE_FOLLOW}Strict medium-tight 16:9 straight-on eye-level EMPTY Indonesian small "
            f"office room interior (Sub-Gaya B clean neat lines; thin ceiling ~12% top, baseboard "
            f"LOW at ~79%). {detail}. On the {dside} side of the back wall stands one clean "
            f"{wood} office entry door (~52% frame height, clear frame). IMPORTANT: the ENTIRE "
            f"center floor and back-wall middle area are completely EMPTY and bare — plain flat "
            f"light-grey porcelain tile floor with zero desks, zero tables, and zero chairs "
            f"anywhere in the room (ready to layer separate furniture props later). "
            f"{TIMES[tl]}. {NO_PEOPLE}"
        )
        add(3, ANCH_RT[(i + 2) % len(ANCH_RT)], "kantor", tl, "normal", 1280, 720, prompt, pair_key=pkey)

    # 5 KAFE_MODERN CLEAN (TANPA MEJA/KURSI!) -> dipasangkan di Wave 4!
    kafe_specs = [
        ("kafe_01", "warm-greige matte plaster walls with vertical timber slat accent on far left, wide storefront glass window looking onto bright street greenery, floating wooden wall shelves holding plain mugs, blank black menu frame, potted monstera far corner, two pendant lights", "pagi"),
        ("kafe_02", "soft cream stucco walls with lower muted olive-green wainscot trim, arched glass window letting in golden light, simple wooden shelf with coffee canisters, blank wooden menu board, hanging pendant lamps", "sore"),
        ("kafe_03", "clean pale-sage painted cafe walls, black-framed industrial window overlooking sunlit trees, exposed light brick corner accent, minimal hanging plant, blank chalkboard frame", "siang"),
        ("kafe_04", "cozy contemporary Indonesian kopi shop interior, matte warm-sand plaster walls, wide sunny glass window with slim dark frames, floating shelves with plain white cups, minimalist warm pendant lamps", "pagi"),
        ("kafe_05", "bright minimalist pastel-terracotta and off-white cafe wall, wooden wall slats on far right, wide daylight glass door-window looking onto outdoor greenery, blank framed menu, indoor palm pot at far edge", "siang"),
    ]
    for i, (pkey, detail, tl) in enumerate(kafe_specs):
        # Feedback v3_preview: WAJIB TANPA MEJA/KURSI!
        prompt = (
            f"{STYLE_FOLLOW}Strict medium-tight 16:9 straight-on eye-level EMPTY cozy modern "
            f"Indonesian neighborhood cafe interior (thin ceiling ~12% top, baseboard LOW at ~79%). "
            f"{detail}. IMPORTANT: the ENTIRE room floor is completely EMPTY and bare — clean flat "
            f"terrazzo/warm-grey tile floor across the whole foreground and midground with zero "
            f"tables, zero chairs, zero benches, and zero stools anywhere in the room (ready to "
            f"layer separate matched chair and table props later). {TIMES[tl]}. {NO_PEOPLE}"
        )
        add(3, ANCH_RT[(i + 4) % len(ANCH_RT)], "kafe_modern", tl, "normal", 1280, 720, prompt, pair_key=pkey)

    # ==================================================================
    # WAVE 4 (12): 2-PASS PAIRED PROPS 1:1 (#FFFFFF) dari BG Kantor & Kafe!
    #   anchor diisi otomatis oleh main() memakai base_png Wave 3!
    # ==================================================================
    meja_kantor_descs = [
        ("kantor_01", "a single dark-walnut wooden office desk with slim steel legs, closed laptop and small neat paper stack on top"),
        ("kantor_02", "a single warm-oak rectangular office desk with side drawer pedestal and neat monitor stand"),
        ("kantor_03", "a single matte charcoal-brown minimalist office desk with slim metal frame and small pen holder"),
        ("kantor_04", "a single medium-teak classic Indonesian administrative wooden desk with three side drawers"),
        ("kantor_05", "a single light-ash modern startup wooden desk with clean white legs and closed laptop"),
    ]
    for pkey, desc in meja_kantor_descs:
        add(4, f"PAIR::{pkey}", "prop_paired", "netral", "prop", 1024, 1024,
            f"{STYLE_PAIR_PROP}Single isolated {desc}, centered with generous white margin on "
            "a completely pure solid flat white background (#FFFFFF). Gentle 2.5D eye-level "
            "perspective (~10-12 degree top tilt), all legs resting flat on the exact same "
            "horizontal baseline. Clean crisp silhouette, flat bright even studio light, pure "
            f"white background everywhere around the object. {NO_PEOPLE}",
            pair_of=pkey)

    for pkey, cdesc in [
        ("kantor_01", "a single black mesh-and-steel swivel office chair angled slightly forward-left (~15 degrees)"),
        ("kantor_04", "a single dark-brown cushioned wooden-arm visitor office chair facing slightly right (~15 degrees)"),
    ]:
        add(4, f"PAIR::{pkey}", "prop_paired", "netral", "prop", 1024, 1024,
            f"{STYLE_PAIR_PROP}Single isolated {cdesc}, centered with generous white margin on "
            "a completely pure solid flat white background (#FFFFFF). Gentle 2.5D eye-level "
            "perspective matching the room camera angle, clear seat cushion ready for a seated "
            f"2D animated character. Clean crisp silhouette, pure flat white background. {NO_PEOPLE}",
            pair_of=pkey)

    for pkey, cdesc in [
        ("kafe_01", "a single minimalist natural-oak wooden cafe chair with curved backrest and light beige seat cushion, angled gently three-quarter front"),
        ("kafe_02", "a single vintage rattan-and-wood Indonesian cafe chair with warm brown frame, angled gently three-quarter front"),
        ("kafe_03", "a single matte-black steel-framed cafe chair with warm walnut wood seat and backrest, angled gently three-quarter front"),
    ]:
        add(4, f"PAIR::{pkey}", "prop_paired", "netral", "prop", 1024, 1024,
            f"{STYLE_PAIR_PROP}Single isolated {cdesc}, centered with generous white margin on "
            "a completely pure solid flat white background (#FFFFFF). Gentle 2.5D eye-level "
            "perspective matching the room camera angle, unobstructed flat seat ready for a "
            f"seated 2D animated character. Clean crisp silhouette, pure flat white background. {NO_PEOPLE}",
            pair_of=pkey)

    for pkey, tdesc in [
        ("kafe_01", "a single small round natural-oak wooden cafe table with matte black pedestal base and plain blank tabletop"),
        ("kafe_04", "a single small square warm-walnut cafe table with slender metal legs and completely bare empty tabletop"),
    ]:
        add(4, f"PAIR::{pkey}", "prop_paired", "netral", "prop", 1024, 1024,
            f"{STYLE_PAIR_PROP}Single isolated {tdesc}, centered with generous white margin on "
            "a completely pure solid flat white background (#FFFFFF). Gentle 2.5D eye-level "
            "perspective (~10-12 degree top tilt), base resting flat on the exact same horizontal "
            f"baseline. Clean crisp silhouette, pure flat white background. {NO_PEOPLE}",
            pair_of=pkey)

    # ==================================================================
    # WAVE 5 (24): PANORAMA JALAN PANJANG wf01 (1920x768, 22.7s/img!)
    #   Disimpan dengan category="jalan_panjang" agar dropdown web rapi.
    # ==================================================================
    pano_specs = [
        # 4 Agak Kota Modern
        ("pano_kota_ruko", "contemporary semi-urban Indonesian main street with asymmetric pastel 2-story ruko shophouses, neat paving sidewalk, slim streetlights, shade trees, overhead cables", "pagi"),
        ("pano_kota_minimarket", "modern Indonesian town avenue with low commercial buildings, blank convenience-store awnings (zero text), small bank-style clean facade, roadside shade trees, tidy curb", "siang"),
        ("pano_kota_trotoar", "quiet late-afternoon Indonesian city neighborhood street with 2-story townhouses, coffee-shop storefront awning (blank sign), yellow-black curb, leafy angsana trees", "sore"),
        ("pano_kota_halte", "straight flat Indonesian urban roadside seen from directly across the street: a continuous row of modest pastel houses side by side filling the whole width, mature shade trees between the houses, utility poles, bougainvillea shrubs at the house fronts, wide clean sidewalk", "siang"),
        # 4 Perumahan Kekinian
        ("pano_perum_minimalis", "modern Indonesian suburban cluster street with varied asymmetric 1-to-2-story minimalist homes (warm cream, light grey, sage, terracotta), flat modern roofs, ketapang trees, low open lawns", "siang"),
        ("pano_perum_tropis", "contemporary tropical Indonesian residential street with pitched clay-tile modern homes, pale neutral walls, slim palm trees, tidy sidewalk curb, morning sun", "pagi"),
        ("pano_perum_townhouse", "warm golden-hour modern Indonesian townhouse row with muted beige/charcoal/olive facades, tiny green front lawns, neat garden lamps, clean asphalt road", "sore"),
        ("pano_perum_asri", "spacious new Indonesian housing street lined with alternating 1-story modest modern houses, low grass verges, young shade trees spaced unevenly, clear bright sky", "pagi"),
        # 4 Desa / Kampung Asri Terkini
        ("pano_desa_asri", "lush modern-day Indonesian village SIDE ELEVATION seen straight-on from across: a continuous row of varied modest homes (terracotta clay tiles and partial zinc overhangs) with faded cream/ochre/sage walls side by side filling the whole width, banana and mango trees between the houses, utility poles, flat concrete-paved ground as one horizontal strip along the very bottom", "pagi"),
        ("pano_desa_sawah", "peaceful Indonesian village edge beside rice paddies SIDE ELEVATION seen from directly across the dirt lane: a continuous row of modest kampung homes side by side filling the whole width with bright green rice paddies (sawah) visible behind and between the houses, palm and banana trees, simple village utility poles, the packed-earth dirt lane as a thin horizontal strip along the bottom", "siang"),
        ("pano_desa_sore", "warm golden afternoon Indonesian village street SIDE ELEVATION seen from directly across the lane: a continuous row of humble plastered houses with terracotta roofs side by side filling the whole width, mossy low brick bases, lush tropical foliage behind the houses, sagging overhead power lines, the packed-earth lane as a thin horizontal strip along the bottom", "sore"),
        ("pano_desa_bukit", "calm bright Indonesian countryside village SIDE ELEVATION seen from directly across the lane: a continuous row of neat modest village houses with corrugated roofs mixed with clay tiles side by side filling the whole width, lush mango trees between houses, faint green distant hills beyond the rooftops, the packed-earth dirt lane as a thin horizontal strip along the bottom", "pagi"),
        # 4 Deretan Warung & Kios Rakyat
        ("pano_kios_pagi", "humble Indonesian roadside row of small kiosks and warungs (zero text on blank wooden signs), faded corrugated zinc roofs, muted blue/green/terracotta canvas awnings, leafy trees between stalls", "pagi"),
        ("pano_kios_siang", "sunny modest Indonesian small-shop street row: tiny photocopy/laundry/grocery-style kiosks with colorful blank shutters (zero text), wooden benches tucked back, banana tree rising behind", "siang"),
        ("pano_kios_sore", "warm late-afternoon Indonesian neighborhood warung row with weathered plywood stalls, hanging warm lamp cords (unlit), faded canvas sunshades, tall shade trees", "sore"),
        ("pano_kios_pasar", "quiet off-peak Indonesian roadside market strip after hours: modest low market stalls with rolled shutters, tiled awnings, blank signs (zero text), wide clean empty asphalt street", "pagi"),
        # 4 Jalur Jogging / Taman Mirror-Safe (#C10: TANPA bangku/ikon unik!)
        ("pano_jogging_taman", "calm Indonesian city park jogging track (mirror-tile safe): uniform low trimmed green hedge, soft lawn, evenly spaced lush angsana shade trees, faint distant rooftops — zero benches, zero statues, zero kiosks", "pagi"),
        ("pano_jogging_sungai", "flat Indonesian riverside linear park walkway (mirror-tile safe): low neat concrete railing overlooking soft distant green riverbank foliage, evenly spaced tropical trees — zero benches, zero single landmarks", "siang"),
        ("pano_jogging_sore", "golden-hour green boulevard SIDE ELEVATION seen straight-on from across: a continuous row of modest homes behind uniform low hedges and tall leafy shade trees filling the whole width, warm afternoon light, flat paving ground as one horizontal strip along the very bottom — zero benches, zero kiosks, zero central walkway", "sore"),
        ("pano_jogging_komplek", "quiet morning housing-complex tree-lined track (mirror-tile safe): neat green grass strip, continuous low ornamental shrubs, evenly spaced young ketapang trees, soft distant homes — zero benches, zero signs", "pagi"),
        # 4 Gang Padat Kota & Pinggir Fasilitas Umum
        ("pano_gang_kota", "dense Indonesian urban kampung SIDE ELEVATION seen straight-on from across: a continuous row of snug 1-to-2-story houses with varied muted pastel paint side by side filling the whole width, tiny porch eaves, potted plants at the house fronts, overhead power cables above the roofs, flat stone-paved ground as one horizontal strip along the very bottom", "siang"),
        ("pano_pinggir_sekolah", "Indonesian school SIDE ELEVATION seen straight-on from across its paved yard: a long low classroom block with tiled roof and rows of windows and doors filling the whole width, green courtyard trees in front of the building, flat paved yard ground as one horizontal strip along the very bottom (zero text sign)", "pagi"),
        ("pano_pinggir_masjid", "calm late-afternoon Indonesian neighborhood SIDE ELEVATION seen straight-on from across: a modest tiled mosque with soft dome silhouette behind lush palm trees at the left, a continuous row of cozy kampung homes side by side filling the rest of the width, flat paved ground as one horizontal strip along the very bottom (zero text)", "sore"),
        ("pano_jalan_jembatan", "bright Indonesian suburban roadside along a low canal edge with slim concrete guardrail, lush green wild grasses and distant humble houses across the water, utility poles, clear blue sky", "siang"),
    ]
    for i, (tag, desc, tl) in enumerate(pano_specs):
        prompt = (
            f"{STYLE_FOLLOW}Ultra-wide 2.5:1 straight-on eye-level horizontal side-view strip "
            f"of an asymmetric {desc}. One continuous level horizon across the entire width, "
            f"sharp consistent detail from far left edge to far right edge. Flat straight empty "
            f"{pano_surface_v4(tag)} ~28-30% foreground — the ground must match the scene "
            f"{TIMES[tl]}. {NO_PEOPLE} NO vehicles, NO parked motorcycles."
        )
        add(5, ANCH_PANO[i % len(ANCH_PANO)], "jalan_panjang", tl, "pano", 1920, 768, prompt, pair_key=tag)

    # ==================================================================
    # WAVE 6 (24): KONTRAKAN DARI DEPAN (16:9 normal, kategori "kontrakan")
    #   Ditambahkan 1 Jan 2027 setelah user mengeluh: kategori kontrakan = 0 baris,
    #   kontrakan selama ini hanya muncul sebagai anchor teras, koridor kos,
    #   dan 2 strip pano. Di sini kontrakan dari depan (FRONT view) dengan
    #   unit petak yang terbaca jelas satu per satu.
    # ==================================================================
    kontrakan_specs = [
        ("FOUR", "weathered muted sage-green plaster, faded paint patches", "shared corrugated zinc roofline on slim timber posts", "scattered clay pots and a small shoe rack tucked at the far edges only", "pagi"),
        ("THREE", "warm cream stucco with red-brick lower trim", "one continuous terracotta clay-tile roof with wide eaves over all units", "a wooden bench and potted fern at the far left corner only", "siang"),
        ("FOUR", "pale dusty-blue painted plaster with white door trim", "low grey zinc lean-to roof shared across the row", "small doormats and a water bucket beside one door only", "pagi"),
        ("THREE", "faded peach-cream rental walls, humid stain at the base", "aged clay-tile roof, slight uneven heights per unit", "stacked plastic stools tucked against the far right wall only", "siang"),
        ("FOUR", "clean matte light-grey modern plaster", "flat dark-grey concrete roof slab with slim front canopy over the doors", "young potted plants at the outer unit edges only", "sore"),
        ("THREE", "humble olive-tan kontrakan plaster, exposed brick corner", "rustic clay-tile porch roof on sturdy brown timber beams", "a bicycle-free empty terrace, only a broom leaning at the far corner", "pagi"),
        ("FOUR", "soft ivory-yellow weathered plaster", "corrugated metal eaves, each unit's eave at a slightly different height", "laundry hook rail empty above one terrace only, nothing blocking doors", "siang"),
        ("THREE", "muted terracotta-beige village plaster", "classic pitched clay-tile roof shared by the whole row", "small barred windows with tied curtains, garden shrubs at far edges only", "sore"),
        ("FOUR", "pale mint-grey painted walls with damp lower band", "slim brown timber veranda awning with clay tiles over every door", "simple wooden stools tucked under eaves at the far side only", "pagi"),
        ("THREE", "warm off-white minimalist plaster with grey lower trim", "low-pitched dark clay-tile roof, open yard and sky strip above roofline", "tall narrow windows with rolled blinds, one monstera pot at far right only", "siang"),
        ("FOUR", "weathered warm-grey rental plaster, patchy repaint", "mixed zinc-and-tile shared roofline, utility meter boxes on the wall", "doormats, sandals neatly at door sides only, never in front of doors", "pagi"),
        ("THREE", "soft mustard-ochre age-patina plaster", "pitched terracotta roof with exposed timber ends", "small louvred windows, hanging plant at the far corner only", "sore"),
    ]
    for i, (units, wall, roof, edge_detail, tl) in enumerate(kontrakan_specs):
        prompt = (
            f"{STYLE_FOLLOW}Wide straight-on eye-level FRONT view (16:9) from directly across "
            f"the narrow lane of a humble Indonesian kontrakan petak row (rental units house, "
            f"action-stage framing, no front fence or gate): {units} small rental units side by "
            f"side filling the width, each unit bay generously wide and clearly its own petak, "
            f"{wall}, {roof}. EVERY unit clearly reads separately: one single-leaf wooden door "
            f"with a full clear rectangular frame (completely unobstructed, doormat at its own "
            f"step) plus one small window beside it, one small raised terrace step in front "
            f"of each unit. Everyday details only at the far outer edges: {edge_detail} — nothing "
            f"standing in front of or blocking any door. Flat empty paved lane strip across "
            f"bottom ~25% where characters can stand. {TIMES[tl]}. {NO_PEOPLE}"
        )
        add(6, "TERAS_DEPAN_RUMAH_KONTRAKAN.jpg", "kontrakan", tl, "normal", 1280, 720, prompt)

    # Use selected lighting bank (flat overcast removes harsh window shadows!)
    for _j in jobs:
        if _j["kind"] != "prop":
            _orig = TIMES.get(_j["time"], "")
            if _orig and _orig in _j["prompt"]:
                _j["prompt"] = _j["prompt"].replace(_orig, tbank[_j["time"]])
    return jobs


def upscale_batch_v4(base_items, out_4k_dir, out_th_dir, model_path, target_w=3840):
    """Upscale batch realesr-animevideov3.pth; mendukung normal 16:9, pano, dan prop 1:1."""
    import numpy as np
    import torch
    from PIL import Image, ImageFilter

    out_4k_dir, out_th_dir = Path(out_4k_dir), Path(out_th_dir)
    out_4k_dir.mkdir(parents=True, exist_ok=True)
    out_th_dir.mkdir(parents=True, exist_ok=True)

    device = "cuda" if torch.cuda.is_available() else "cpu"
    use_fp16 = (device == "cuda")
    model = None
    if Path(model_path).is_file():
        from spandrel import ModelLoader
        t0 = time.time()
        model = ModelLoader().load_from_file(str(model_path)).model
        model.eval().to(device)
        if use_fp16:
            model.half()
        print(f"[upscale] loaded {Path(model_path).name} ({time.time()-t0:.2f}s)", flush=True)

    results = {}
    for p_str, kind in base_items:
        p = Path(p_str)
        t0 = time.time()
        img = Image.open(p).convert("RGB")
        if model is not None:
            arr = np.asarray(img, dtype=np.float32) / 255.0
            ten = torch.from_numpy(arr).permute(2, 0, 1).unsqueeze(0).to(device)
            if use_fp16:
                ten = ten.half()
            with torch.inference_mode():
                out = model(ten).clamp_(0, 1)
            out_np = (out[0].float().permute(1, 2, 0).cpu().numpy() * 255.0).round().astype(np.uint8)
            img = Image.fromarray(out_np, mode="RGB")
            if device == "cuda":
                torch.cuda.synchronize()
        t_up = round(time.time() - t0, 2)

        w, h = img.size
        if kind == "prop":
            tw = th = 2048  # 1:1 tajam RGBA-ready (latar putih utuh, tanpa crop 16:9!)
            thumb_sz = (480, 480)
        elif kind == "pano":
            tw = target_w
            th = max(1, round(h * tw / w))
            thumb_sz = (480, max(1, round(480 * th / tw)))
        else:
            tw = target_w
            th = round(tw * 9 / 16)
            tr = tw / th
            if w / h > tr:
                nw = int(h * tr)
                img = img.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
            else:
                nh = int(w / tr)
                img = img.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))
            thumb_sz = (480, 270)

        if img.size != (tw, th):
            img = img.resize((tw, th), Image.LANCZOS)

        out_webp = out_4k_dir / (p.stem + ".webp")
        img.save(str(out_webp), "WEBP", quality=92, method=2)

        thumb = img.resize(thumb_sz, Image.LANCZOS)
        thumb = thumb.filter(ImageFilter.UnsharpMask(radius=2, percent=45, threshold=3))
        out_th = out_th_dir / (p.stem + ".webp")
        thumb.save(str(out_th), "WEBP", quality=78, method=4)
        results[p.name] = {"out_4k": str(out_webp), "out_thumb": str(out_th), "upscale_s": t_up}
        print(f"[upscale] {p.stem}.webp -> {tw}x{th} ({t_up}s)", flush=True)

    if model is not None and device == "cuda":
        del model
        torch.cuda.empty_cache()
    return results


def parse_args():
    ap = argparse.ArgumentParser(description="BGbank v4 mass batch (wave-by-wave, auto-upload).")
    ap.add_argument("--refs-dir", default="/content/BGbank/REFERENSI")
    ap.add_argument("--comfy-dir", default="/content/ComfyUI")
    ap.add_argument("--comfy-url", default="http://127.0.0.1:8188")
    ap.add_argument("--workdir", default="/content/bgbank_v4_work")
    ap.add_argument("--batch-name", default="")
    ap.add_argument("--waves", default="1,2,3,4,5", help="Daftar wave (mis. 1,2,3,4,5).")
    ap.add_argument("--seed-base", type=int, default=840000)
    ap.add_argument("--clip-name", default="qwen_3_4b_fp4_flux2.safetensors")
    ap.add_argument("--lighting", choices=["flat", "directional"], default="flat",
                    help="flat = overcast merata tanpa bayangan jendela tegas (default v4).")
    ap.add_argument("--target-w", type=int, default=3840)
    ap.add_argument("--no-upload", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    return ap.parse_known_args()[0]


def main():
    args = parse_args()
    all_jobs = build_jobs(args.seed_base, lighting=args.lighting)
    want_waves = {int(x.strip()) for x in args.waves.split(",") if x.strip().isdigit()}
    selected = [j for j in all_jobs if j["wave"] in want_waves]
    batch_name = wg.slugify(
        args.batch_name or "v4_mass_" + datetime.now().strftime("%Y%m%d_%H%M%S"))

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

    pair_bg_paths = {}  # pair_key -> local base_png path
    uploaded_cache = {}
    total_ok = 0
    total_uploaded = 0
    total_fail_up = 0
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

            cache_key = str(ref_path)
            if cache_key not in uploaded_cache:
                uploaded_cache[cache_key] = comfy.upload_ref(ref_path)
            ref_in = uploaded_cache[cache_key]

            sub_tag = job["pair_key"] or job["pair_of"] or job["category"]
            stem = f"{batch_name}_w{wnum}_{job['index']:03d}_{sub_tag}_{job['time']}_{job['seed']}"
            anchor_mp = 0.45 if job["kind"] == "pano" else (0.75 if job["kind"] == "prop" else 0.5)
            wf = build_workflow_01(
                prompt=job["prompt"], ref_image_name=ref_in, seed=job["seed"],
                width=job["w"], height=job["h"], anchor_megapixels=anchor_mp,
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
            print(f"[w{wnum} {len(wave_base_items)}/{len(wjobs)}] OK {sub_tag} "
                  f"srv={tinfo['srv_exec_s']}s wall={tinfo['wall_gen_s']}s", flush=True)

        # Free VRAM ComfyUI -> Upscale batch wave ini -> Upload langsung!
        comfy.free_vram()
        up_res = upscale_batch_v4(wave_base_items, out_4k, out_th, upscaler_pth, target_w=args.target_w)

        if not args.no_upload and up_res:
            uploader = wg.BatchUploader(env_values=env_values, upload_every=8, workdir=workdir)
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
        else:
            print(f"=== WAVE {wnum} DONE in {time.time()-t_w0:.1f}s (no-upload) ===", flush=True)

    print(f"\n[ALL DONE] batch={batch_name} total_gen={total_ok} total_uploaded={total_uploaded} "
          f"fail_upload={total_fail_up} elapsed={time.time()-t_all0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
