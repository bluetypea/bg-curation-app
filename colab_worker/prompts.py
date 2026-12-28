"""
Bank prompt BG Indonesia (photoreal, 16:9 background plate, tanpa orang).

Dipakai worker_generate.py. Subjek per kategori punya beberapa varian
frasa supaya hasil antar-gambar tidak monoton; waktu (siang/sore/malam)
menentukan pencahayaan. Negative prompt menekankan: tanpa manusia,
tanpa teks terbaca, bukan gaya barat, bukan kartun/render.
"""

# ----------------------------------------------------------------------
# Negative prompt global
# ----------------------------------------------------------------------
NEGATIVE_BASE = (
    "people, person, human, man, woman, child, crowd, face, portrait, "
    "cartoon, anime, illustration, painting, CGI, 3d render, video game, "
    "text, watermark, logo, readable signboard, letters, banner with words, "
    "blurry, low quality, noisy, deformed building, distorted perspective, "
    "american suburban house, western house, snow, winter, autumn foliage, "
    "european street, empty sky gradient only"
)

QUALITY_SUFFIX = (
    "photorealistic background plate, shot on DSLR with 35mm lens, natural "
    "perspective, empty scene without people, highly detailed textures, "
    "Indonesian tropical town atmosphere, humid tropical light, natural "
    "color grading, 16:9 wide composition"
)

# ----------------------------------------------------------------------
# Pencahayaan per waktu
# ----------------------------------------------------------------------
TIMES = {
    "siang": (
        "bright tropical midday sunlight, clear blue sky with a few white "
        "cumulus clouds, strong natural shadows, vivid greens, crisp air"
    ),
    "sore": (
        "golden hour late afternoon, warm low sun, long soft shadows, "
        "warm orange sky glow, cozy neighborhood mood"
    ),
    "malam": (
        "early evening blue-hour dusk, warm street lamps switched on, "
        "cozy lit windows, deep blue sky, calm quiet street, no people"
    ),
}

# ----------------------------------------------------------------------
# Subjek per kategori (beberapa varian per kategori)
# ----------------------------------------------------------------------
CATEGORIES = {
    "kampung": [
        (
            "narrow residential alley in an Indonesian kampung, modest houses "
            "with corrugated zinc and clay tile roofs, exposed brick and painted "
            "walls in muted colors, banana trees and tropical plants along the "
            "walls, overhead tangled power lines, clothesline with plain "
            "unpatterned laundry, worn paved ground with small drainage channel"
        ),
        (
            "quiet kampung neighborhood path between simple Indonesian homes, "
            "weathered plaster walls, small wooden doors and windows, potted "
            "plants on narrow verandas, betel nut palm and frangipani trees, "
            "overhead electricity cables, humble lived-in tropical village street"
        ),
        (
            "densely built kampung lane with closely packed modest houses, "
            "mixed zinc sheet and ceramic tile roofs, faded pastel painted walls, "
            "small front yards with tropical shrubs, clotheslines strung between "
            "houses, worn concrete path, authentic Indonesian village atmosphere"
        ),
    ],
    "perumahan": [
        (
            "neat Indonesian housing complex street, rows of identical modest "
            "single-story houses with clay tile roofs, small front gardens with "
            "trimmed tropical shrubs, clean paved road, concrete sidewalks, "
            "young shade trees planted along the street"
        ),
        (
            "quiet suburban housing estate in Indonesia, uniform middle-class "
            "houses with tiled roofs and small carports, short fences, paved "
            "streets with drainage channels, tropical landscaping, orderly "
            "residential neighborhood, no people"
        ),
        (
            "new Indonesian residential cluster at street level, rows of simple "
            "modern tropical houses, terracotta roof tiles, small lawns and "
            "flower beds, street lamps, wide clean asphalt road, bright daylight"
        ),
    ],
    "ruko": [
        (
            "row of Indonesian shop-houses (ruko) two to three floors tall, "
            "ground floor with closed metal roller shutters and plain blank "
            "signboards without any text, canvas awnings, narrow sidewalk, "
            "parked motorcycles absent, quiet commercial street facade"
        ),
        (
            "Indonesian ruko street block, attached two-story commercial "
            "buildings with tiled and flat concrete roofs, shuttered shopfronts, "
            "blank empty billboards without letters, concrete sidewalks, utility "
            "poles with cables, empty street in front of the shophouses"
        ),
        (
            "compact Indonesian shophouses corner view, mixed pastel facades, "
            "upper floor windows with curtains, ground floor closed rolling "
            "doors and blank signage boards, small awnings, quiet paved street, "
            "tropical trees at the corner"
        ),
    ],
    "warung": [
        (
            "small Indonesian street food stall (warung) with blue tarpaulin "
            "canopy, simple wooden counter, empty plastic stools and small "
            "tables, hanging plain unbranded packaged snacks without text, "
            "warm hanging bulb lamp, quiet alley corner, no people"
        ),
        (
            "modest kaki-lima food stall on an Indonesian street corner, "
            "striped tarpaulin roof, glass food display cart without readable "
            "labels, rows of empty plastic chairs, potted plants, tropical "
            "neighborhood backdrop, calm empty scene"
        ),
        (
            "cozy Indonesian warung kopi corner stall, open-air wooden structure, "
            "corrugated metal roof extension, empty stools and low tables, "
            "string lights, plain banner without words, quiet residential street "
            "behind it, no people"
        ),
    ],
    "jalan": [
        (
            "calm Indonesian residential main street, asphalt road with faded "
            "lane markings, modest houses and small shops on both sides, "
            "tropical shade trees, utility poles with overhead cables, clear "
            "sidewalk, completely empty of people and vehicles"
        ),
        (
            "wide quiet town street in Indonesia, rows of houses and small "
            "businesses, lush tropical trees along the sidewalk, street lamps, "
            "clean asphalt with visible drainage grates, empty road under "
            "bright tropical sky"
        ),
    ],
}

# Suffix khusus mode Reference-Guided: pertahankan layout foto referensi.
REF_SUFFIX = (
    "preserve the exact layout, building proportions, camera angle and "
    "perspective of the reference photo, only restyle materials, lighting "
    "and atmosphere photorealistically"
)


def build_prompt(category, time_of_day="siang", variant=0, ref_guided=False):
    """Rakit prompt lengkap. variant dipilih modulo jumlah varian kategori."""
    if category not in CATEGORIES:
        raise ValueError(
            f"kategori tidak dikenal: {category!r} "
            f"(pilihan: {', '.join(CATEGORIES)})"
        )
    if time_of_day not in TIMES:
        raise ValueError(
            f"waktu tidak dikenal: {time_of_day!r} "
            f"(pilihan: {', '.join(TIMES)})"
        )
    variants = CATEGORIES[category]
    subject = variants[variant % len(variants)]
    parts = [subject, TIMES[time_of_day]]
    if ref_guided:
        parts.append(REF_SUFFIX)
    parts.append(QUALITY_SUFFIX)
    return ", ".join(parts)


def build_plan(categories, times, count, mode="ref"):
    """
    Hasilkan daftar job deterministik untuk worker.

    Mengembalikan list dict: {category, time, variant, prompt,
    negative_prompt, ref_guided}. Urutan round-robin kategori×waktu
    supaya batch kecil (tes 5 gambar) tetap mewakili semua kombinasi
    yang diminta.
    """
    combos = [(c, t) for c in categories for t in times]
    if not combos:
        raise ValueError("categories/times kosong")
    plan = []
    for i in range(count):
        category, time_of_day = combos[i % len(combos)]
        variant = i // len(combos)
        plan.append({
            "category": category,
            "time": time_of_day,
            "variant": variant,
            "prompt": build_prompt(
                category, time_of_day, variant, ref_guided=(mode == "ref")
            ),
            "negative_prompt": NEGATIVE_BASE,
            "ref_guided": mode == "ref",
        })
    return plan
