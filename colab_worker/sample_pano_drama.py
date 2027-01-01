#!/usr/bin/env python3
"""
sample_pano_drama.py — Batch panorama khusus 96 strip memanjang 2.5:1
(side-view) berisi bangunan-bangunan yang lazim muncul di drama Indonesia:
gang/kampung, kontrakan, rusunawa, pasar, warung/kios, sekolah, masjid,
gereja, puskesmas, balai warga, lapangan, alun-alun, terminal, stasiun,
pesisir, sawah, danau, kebun, kota.

Semua pano wf01 1920x768 (anchor 0.45 MP) -> upscale realesr-animevideov3
-> 3840x1536 WebP, lighting flat overcast, dieksekusi wave demi wave
(12/wave) dengan upload langsung per wave (aman bila sesi terputus).

Karakter 2D nanti berjalan di atas strip horizontal ini, jadi SEMUA job
adalah side-view memanjang dengan jalan kosong di bawah ~28-30%.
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
    ANCH_PANO, FLAT_TIMES, NO_PEOPLE, STYLE_FOLLOW, upscale_batch_v4,
)
import worker_generate as wg  # noqa: E402

# (tag, deskripsi strip sideways) — 96 adegan bangunan drama Indonesia.
SPECS = [
    # ---- Wave 1: kampung & hunian padat ----
    ("gang_kampung_padat", "dense Indonesian kampung street SIDE ELEVATION seen from directly across the street: a continuous row of snug 1-to-2-story houses with varied muted pastel plaster walls side by side filling the whole width, tiny porch eaves, potted plants at the house fronts, overhead power cables above the roofs, the paved lane running horizontally as a thin strip along the bottom"),
    ("kontrakan_petak_deret", "straight row of humble Indonesian petak rental units side by side seen straight-on from directly across the lane: narrow equal-width units, EACH unit clearly its own petak with one single-leaf wooden door (clear frame, unobstructed, doormat at its step) and one small curtained window, varied faded paint colors per unit, one thin shared corrugated roofline across the whole row, small blank number plates beside the doors, tiny terrace steps in front of each unit"),
    ("gang_sempit_jemuran", "dense Indonesian urban kampung SIDE ELEVATION seen from directly across the lane: a continuous row of tall narrow houses with varied weathered pastel walls side by side filling the whole width, hanging laundry lines stretched overhead between the rooftops, small windows on the facades, the stone-paved lane as a thin horizontal strip along the bottom"),
    ("kampung_rumah_kayu", "older Indonesian village street SIDE ELEVATION seen from directly across the lane: a continuous row of wooden plank houses with weathered brown timber walls and clay-tile roofs side by side filling the whole width, mango and banana trees between the homes, low brick garden edges, the packed-earth lane as a thin horizontal strip along the bottom"),
    ("kampung_tepi_kali", "Indonesian kampung SIDE ELEVATION seen from directly across the canal: a continuous row of modest houses with varied pastel walls side by side filling the whole width behind the narrow concrete irrigation canal, small plank bridges at the edges, banana trees, utility poles, the canal as a horizontal band in the lower middle, packed-earth bank path along the bottom"),
    ("rusunawa_memanjang", "long low-rise Indonesian rusunawa public housing block seen from the side: repetitive modest balconies with hanging laundry, varied painted facade panels, ground-floor doors, open concrete yard in front"),
    ("kontrakan_dua_lantai", "two-story Indonesian kontrakan row: stacked small rental units with external corridor railings on the upper floor, varied faded paint colors, simple staircases between units, empty paved forecourt"),
    ("kos_gerbang_rendah", "row of Indonesian boarding houses behind a low open fence with one simple gate: varied 2-story buildings with small windows and blank signboards, shade trees, neat sidewalk"),
    ("kampung_bambu", "peaceful Indonesian village SIDE ELEVATION seen from directly across the lane: a continuous row of modest plastered houses with clay-tile roofs side by side filling the whole width, dense bamboo groves rising behind and between the houses, banana plants, simple wooden fences set back behind the homes, the packed-earth lane as a thin horizontal strip along the bottom"),
    ("rumah_panggung_desa", "row of Indonesian village stilt houses on short wooden posts with steep tile roofs and bamboo ladders, packed-earth yard, coconut palms and banana trees between homes"),
    ("perumahan_lama_asri", "older Indonesian housing-estate street with colorful established houses, large mature shade trees arching over the sidewalk, low hedges and a variety of roof heights"),
    ("deretan_rumah_bata_merah", "Indonesian village row of exposed red-brick houses with varied brick tones, clay-tile roofs, simple wooden windows, banana trees peeking behind rooftops"),
    # ---- Wave 2: komersial & jalan ----
    ("ruko_deret_toko_terbuka", "row of two-story Indonesian ruko shophouses with OPEN ground-floor shops filled with goods: grocery shelves, food display cases and clothing racks visible inside, blank signboards, upper shuttered windows"),
    ("pasar_tradisional_pagi", "quiet early-morning Indonesian traditional market street edge: rows of simple market stalls with striped canvas awnings, stacked crates and baskets of produce, blank wooden signs, empty asphalt frontage"),
    ("warung_deret_kaki_lima", "row of humble Indonesian kaki-lima food stalls along the roadside: plywood counters with glass display cases, faded canvas canopies, plastic stools stacked aside, banana tree at the far end"),
    ("kios_jasa_deret", "row of small Indonesian service kiosks with blank signboards: photocopy shop, laundry counter with folded-cloth shelves and a small salon front with plain mirrors, varied faded paint"),
    ("minimarket_pinggir_jalan", "modern Indonesian minimarket building at the roadside with wide glass front showing neat empty shelves, blank awning, small parking terrace kept completely empty, shade trees at both ends"),
    ("toko_kelontong_gang", "chain of small Indonesian kelontong grocery fronts along a kampung lane: open counters with jar shelves and hanging sachets, varied painted plywood walls, wooden benches, banana leaves overhead"),
    ("bengkel_terbuka_kosong", "row of open Indonesian workshop sheds with corrugated roofs: workbenches with tool shelves and spare-parts racks inside, completely empty forecourt, weathered painted walls"),
    ("apotek_klinik_deret", "row of small Indonesian neighborhood clinic and pharmacy buildings: clean pale walls, glass fronts with neat shelves, blank signboards, small tiled terraces, young ketapang trees"),
    ("kafe_terrace_deret", "row of cozy Indonesian neighborhood cafe terraces facing the street: open fronts with awnings and hanging lamps, empty terrace floors kept clear, potted monstera at the edges, warm plaster walls"),
    ("toko_bangunan_yard", "Indonesian building-materials shop street front: open yard with neat stacks of roof tiles, cement sacks and timber planks, simple showroom shed behind, blank signboard"),
    ("konter_hp_deret", "row of Indonesian phone-counter kiosks: glass display counters with boxed accessories shelves, bright varied painted shutters on neighboring units, blank signboards"),
    ("gudang_kecil_kawasan", "row of low Indonesian light-industry warehouse sheds: wide rolling doors in varied faded colors, loading terraces with stacked crates and sacks, blank walls, utility poles"),
    # ---- Wave 3: layanan publik ----
    ("sekolah_negeri", "long low Indonesian public elementary school building behind a low fence with iron-bar openings: tiled pitched roof, rows of classroom windows and doors, green courtyard trees visible through the fence, tall flagpole without any flag"),
    ("sekolah_lapangan", "Indonesian junior high school SIDE ELEVATION strip seen from directly across the yard: one long two-story classroom block filling the whole width side by side with smaller school annex buildings, neat rows of doors and windows along the facades, shade trees in front of the buildings, flat paved yard strip along the bottom"),
    ("masjid_kampung_halaman", "Indonesian village mosque compound edge: white prayer hall with tiered tile roof and soft dome silhouette behind palm trees, ablution annex, low courtyard wall with gate opening, plain signless facade"),
    ("gereja_kampung_kecil", "small humble Indonesian village church building at the lane end: simple whitewashed walls, steep tile roof with a small plain cross finial, arched windows, frangipani trees around a tidy yard"),
    ("puskesmas_kecil", "small Indonesian puskesmas community clinic: clean white-and-green low building with glass front, blank signboard panel, tiled waiting terrace kept completely empty, young shade trees"),
    ("balai_warga_pendopo", "Indonesian neighborhood balai warga community hall: open-sided pendopo pavilion with tiled hip roof on wooden pillars, long benches inside kept empty, small grass yard and banyan tree"),
    ("taman_baca_anak", "small Indonesian neighborhood reading-garden building: low open pavilion with colorful book shelves visible inside, plain mural-free walls, grass strip and young trees in front"),
    ("lapangan_bola_kampung", "Indonesian village soccer field SIDE ELEVATION seen from the near sideline: a continuous row of houses and trees lining the FAR side of the empty grass field filling the whole width, one simple goalpost at the far left end, the flat grass field as a horizontal band in the middle, a dirt track strip running horizontally along the bottom"),
    ("alun_alun_kecil", "small Indonesian town square SIDE ELEVATION seen from directly across the plaza: a continuous row of low municipal hall and shophouse facades side by side filling the whole width behind evenly spaced shade trees and classic lamp posts, manicured lawn band in the middle, the wide paved plaza as one flat horizontal strip along the bottom (never a central vista)"),
    ("taman_kota_jogging", "calm Indonesian city park jogging track: uniform low trimmed hedge, soft lawn strips, evenly spaced lush angsana trees, faint distant rooftops, flat paving track across the bottom"),
    ("halte_terminal_angkot", "small Indonesian angkot terminal shelter row at the roadside: simple open shelters with bench rows kept empty, blank signboards, depot shed behind, wide empty asphalt apron"),
    ("perpustakaan_kelurahan", "modest Indonesian kelurahan office and library strip: low cream building with glass front and book shelves visible, blank notice board, small paved yard with ketapang trees"),
    # ---- Wave 4: alam-tepi & perumahan baru ----
    ("jalan_sawah_berundak", "Indonesian terraced rice paddy SIDE ELEVATION seen from the dirt lane: a continuous row of modest homes with clay-tile roofs side by side filling the whole width among bright green terraces, palm trees and simple utility poles, the packed-earth dirt track as a thin horizontal strip along the bottom at the paddy edge"),
    ("jembatan_kali_kecil", "Indonesian village canal SIDE ELEVATION seen straight across the water: a continuous row of houses with varied pastel walls side by side filling the whole width on the far bank, a low concrete bridge with slim railings crossing at the far left only, banana groves behind the houses, calm water as a horizontal band in the lower middle, packed-earth bank path along the bottom"),
    ("pantai_kampung_nelayan", "Indonesian fishing-village shore strip: simple painted houses among coconut palms facing a sandy beach band, empty drying-net poles on the sand, calm sea horizon behind the rooftops"),
    ("jalan_kebun_pisang", "Indonesian village SIDE ELEVATION seen from directly across the lane: a continuous row of modest plastered homes spaced between dense banana plantings side by side filling the whole width, papaya trees and simple wooden fences set back behind the homes, the packed-earth lane as a thin horizontal strip along the bottom"),
    ("jalan_hutan_bambu", "Indonesian village edge seen from directly across a narrow lane: a continuous side row of modest tile-roof houses with dense bamboo groves rising behind and between the houses, tall bamboo culms filling the background, leafy shade trees at the house fronts"),
    ("desa_kaki_bukit", "Indonesian countryside village SIDE ELEVATION seen from directly across the lane at the foot of green hills: a continuous row of neat modest houses with mixed clay-tile and zinc roofs side by side filling the whole width, mango trees between the houses, faint layered hills rising behind the rooftops, the packed-earth dirt lane as a thin horizontal strip along the bottom"),
    ("danau_rumah_kayu", "Indonesian lakeside village strip: wooden plank houses on the grassy shore with tile roofs, calm lake surface band behind them, banana trees and a small empty plank jetty"),
    ("kebun_teh_dataran_tinggi", "Indonesian highland village SIDE ELEVATION seen from directly across the lane beside manicured tea hedges: a continuous row of modest colorful houses with corrugated roofs side by side filling the whole width, rows of tea bushes stretching behind the houses, soft misty hills, the packed-earth lane as a thin horizontal strip along the bottom"),
    ("kanal_kota_tanggul", "Indonesian urban canal embankment strip: wide paved walkway with slim concrete railing, calm canal water, mid-rise apartment blocks and trees on the far bank"),
    ("boulevard_angsana_kota", "wide Indonesian city boulevard side strip: flat asphalt with paved sidewalks, continuous rows of leafy angsana trees, low modern houses and small shops behind the tree line"),
    ("cluster_perumahan_baru", "new Indonesian housing cluster street: rows of varied minimalist one-to-two-story homes in cream, grey, sage and terracotta, flat modern roofs, young ketapang trees and neat lawns"),
    ("sawah_muda_rumahjarang", "young green rice paddy SIDE ELEVATION seen from the dirt lane: a row of a few modest homes among coconut palms side by side behind the bright green paddy band filling the whole width, irrigation ditch as a thin horizontal line, the packed-earth village dirt lane as a flat horizontal strip along the bottom (never a central vista down the field)"),
    # ---- Wave 5: kota ----
    ("jalan_raya_ruko_campur", "busy Indonesian main-road strip: mixed two-to-three-story shophouses and small offices with varied blank facades, continuous awnings, shade trees and wide sidewalks, completely empty roadway"),
    ("rusunawa_panjang_kota", "long Indonesian rusunawa apartment slab seen from the side: repetitive open balconies with hanging laundry, varied pastel unit panels, ground-floor community doors, empty concrete plaza in front"),
    ("flat_sederhana_deret", "row of simple Indonesian walk-up flats: external staircases and balcony railings facing the street, small ground-floor doors, varied faded paint, potted plants on the balconies"),
    ("plaza_pertokoan_kecil", "small Indonesian neighborhood shopping plaza strip: low modern retail buildings with wide blank glass fronts and awnings, empty paved terrace kept clear, ornamental shrubs and young trees"),
    ("jalan_kampus", "Indonesian university-area street: low faculty buildings and student boarding houses behind leafy trees, blank signboards, empty sidewalks and a calm asphalt lane"),
    ("sungai_kota_apartemen", "Indonesian urban riverbank SIDE ELEVATION seen straight across the water: a continuous row of mid-rise apartment blocks and low shops along the far bank filling the whole width, dense green trees in front of the buildings, the calm river as a horizontal band across the middle, a railing embankment running horizontally across the foreground"),
    ("rel_kampung_kota", "Indonesian kampung houses lining a railway edge: modest varied homes set back from the tracks, gravel ballast and rails crossing the bottom strip, banana trees between the houses"),
    ("pasar_induk_tepi", "Indonesian wholesale market edge: long low market halls with wide loading terraces stacked with empty crates, blank walls, striped awnings and completely empty asphalt frontage"),
    ("kos_mahasiswa_deret", "row of Indonesian student boarding houses near a campus gate: varied two-story buildings with rows of small windows and doors, small blank signboards, shade trees and neat sidewalks"),
    ("perkantoran_kecil_deret", "row of small Indonesian office buildings: modest two-story glass-and-plaster facades with blank sign panels, small paved terraces kept empty, ketapang trees between the buildings"),
    ("taman_kota_berundak", "Indonesian hillside city park SIDE ELEVATION seen from directly across: terraced lawns with layered tropical shrubs and flowering beds side by side filling the whole width, simple lamp posts at the edges, distant low rooftops behind the trees, the paved path as a flat horizontal strip along the bottom only (never a central converging path)"),
    ("stasiun_kecil_kota", "small Indonesian commuter station side strip: low station building with a long canopy over an empty platform, tracks crossing the bottom foreground, modest houses and trees behind"),
    # ---- Wave 6: desa, tradisional & pesisir ----
    ("desa_bata_merah", "Indonesian village lane of exposed red-brick houses: varied brick tones and clay-tile roofs, wooden doors and windows, banana trees and brick garden edges"),
    ("desa_rumah_joglo", "Javanese-Indonesian village row of houses with tall pitched clay-tile roofs and wooden verandas: carved timber posts, packed-earth yards, mango trees between the homes"),
    ("nelayan_rumah_papan", "Indonesian fishing hamlet of wooden-board houses on sandy ground: painted plank walls, tile and zinc roofs, empty drying-net poles and coconut palms, sea glimpsed behind the rooftops"),
    ("desa_hutan_jati", "Indonesian village at the edge of a teak plantation SIDE ELEVATION seen from directly across the plantation road: a continuous row of modest plastered homes side by side filling the whole width with rows of tall slender teak trunks rising behind the houses, dry leaf-strewn yard edges, the packed-earth plantation road as a thin horizontal strip along the bottom"),
    ("sawah_menguning", "Indonesian harvest-time village SIDE ELEVATION seen from directly across the dirt lane: a continuous row of modest homes with tile roofs among coconut palms side by side filling the whole width, golden ripe rice fields as a horizontal band behind the houses, simple irrigation channels, the packed-earth dirt lane as a thin horizontal strip along the bottom"),
    ("sungai_dermaga_kayu", "Indonesian river village strip: wooden plank houses along the bank, a small empty plank jetty, calm river band in front of the homes, banana groves behind"),
    ("warung_desa_jalan_tanah", "humble Indonesian village warungs along a packed-earth road: plywood stalls with zinc canopies and glass cases, banana trees beside the stalls, completely empty dirt lane"),
    ("sekolah_desa_tanah", "Indonesian rural elementary school: simple long classroom building with tile roof behind a low fence, bare dirt schoolyard kept empty, frangipani trees and village houses beyond"),
    ("masjid_tepi_sawah", "Indonesian village mosque at the paddy edge SIDE ELEVATION seen from directly across the dirt lane: the small white prayer hall with tiered roof among palm trees at the left-center, a continuous row of modest homes side by side filling the rest of the width, bright green rice fields behind the houses, the packed-earth dirt lane as a thin horizontal strip along the bottom"),
    ("rumah_kebun_kopi", "Indonesian highland coffee-garden village SIDE ELEVATION seen from directly across the lane: a continuous row of modest houses among dark coffee bushes and shade trees side by side filling the whole width, misty green hills behind the rooftops, the narrow packed-earth plantation dirt lane as a thin horizontal strip along the bottom"),
    ("tambak_pesisir", "Indonesian coastal fishpond village SIDE ELEVATION seen straight across the ponds: a continuous row of simple stilt houses among mangrove clumps and coconut palms side by side filling the whole width on the far bank, brackish pond rectangles as horizontal bands in the lower middle, the packed-earth dike lane as a flat strip along the bottom, flat sea horizon far behind"),
    ("kampung_batu_kali", "Indonesian hillside village of stone-and-plaster houses along a rocky stream: stepped retaining walls, small plank bridges, dense tropical foliage behind the homes"),
    # ---- Wave 7: modern & fasilitas ----
    ("cluster_atap_datar", "modern Indonesian minimalist housing row with flat concrete roofs: clean beige and grey facades with vertical wood accents, slim front yards kept empty, young trees in a neat row"),
    ("townhouse_deret", "Indonesian townhouse row: two-story units with varied muted beige, charcoal and olive facades, tiny front lawns, garden lamps and a neat asphalt street"),
    ("perumahan_lama_pohonbesar", "established Indonesian housing street with mature giant rain trees: older colorful houses partially shaded, low hedges and brick garden walls set well back from the street"),
    ("ruko_kantor_kecil", "row of small Indonesian shop-office buildings: glass fronts at ground level kept empty, plain upper offices with blank sign panels, striped awnings and sidewalk trees"),
    ("gedung_serbaguna", "Indonesian multipurpose community hall at the roadside: long low hall with wide folding doors closed, plain blank facade without any banner, empty paved forecourt and ketapang trees"),
    ("masjid_modern_perumahan", "modern Indonesian estate mosque SIDE ELEVATION seen from directly across the street: the clean white prayer hall with geometric screen walls and slim minaret at the center-left, a continuous row of family homes side by side filling the rest of the width, tidy courtyard with young trees in front, the street as a flat horizontal strip along the bottom (never a central vista path)"),
    ("taman_bermain_kampung", "small Indonesian neighborhood playground strip: simple swings and slides on a rubber-mat surface kept empty, low fence, colorful houses and a banyan tree behind"),
    ("lahan_kosong_pasar", "empty paved lot beside an Indonesian market hall: stacked crates and sacks at the far edge only, market awnings behind, blank walls and completely clear asphalt foreground"),
    ("boulevard_palem_kota", "Indonesian palm-lined city boulevard SIDE ELEVATION seen from directly across the street: a continuous row of low modern homes and small offices behind garden walls side by side filling the whole width, royal palms spaced in front of the buildings, wide sidewalks and the empty asphalt roadway as flat horizontal strips along the bottom"),
    ("klinik_bersalin_kecil", "small Indonesian maternity clinic strip: clean two-story pale building with a glass lobby front kept empty, blank signboard, small empty driveway and flowering shrubs"),
    ("sekolah_tinggi_lapangan", "Indonesian senior high school strip: long two-story classroom block with rows of windows, empty painted sports court in front, tall trees along the perimeter fence"),
    ("perumahan_tepi_danau_kecil", "Indonesian lakeside housing strip: modest modern homes on a grassy shore with small private jetties kept empty, calm lake band behind the houses, banana trees between the lots"),
    # ---- Wave 8: air, alam & kuliner ----
    ("deretan_tebing_sungai", "Indonesian riverside stilt-house row: wooden homes on posts along the eroded bank, plank stairways down to the water kept empty, dense tropical foliage behind the houses"),
    ("terasering_bukit", "Indonesian hillside terrace houses: small homes stepping up green terraces, coconut palms and vegetable plots between the levels, layered hills behind"),
    ("penginapan_danau_pegunungan", "Indonesian mountain-lake lodge row: wooden cottages with steep roofs among pine trees on the shore, misty lake surface behind, empty plank walkways"),
    ("warung_ikan_pantai", "Indonesian beachside grilled-fish stall row: open stalls with zinc roofs facing the sand, empty wooden bench rows kept clear, coconut palms and calm sea behind"),
    ("muara_kampung_air", "Indonesian estuary village strip: stilt and board houses along the brackish channel, mangrove clumps, small plank walkways kept empty, flat water bands between the homes"),
    ("kebun_sawit_desa", "Indonesian village road beside an oil-palm plantation: straight rows of mature oil-palm trunks with dense frond canopy behind modest homes, leaf-littered ground edges, simple fences set back, packed-earth plantation track along the bottom"),
    ("kelapa_pesisir", "Indonesian coconut-grove coastal village: tall coconut palms over simple painted houses, sandy yard edges, fishing-hamlet lanes and a pale sea horizon"),
    ("terminal_kecil_antar_kota", "small Indonesian intercity bus terminal edge: long open shelter with empty bench rows, one blank destination board, low terminal office behind, completely empty asphalt apron"),
    ("got_besar_kota", "Indonesian urban kampung SIDE ELEVATION seen straight across a wide concrete drainage canal: a continuous row of modest varied houses side by side filling the whole width on the far bank, pedestrian plank crossings at the edges only, laundry lines above the rear yards, the canal as a horizontal band in the lower middle, paved embankment strip along the bottom"),
    ("pasar_bunga_kecil", "Indonesian flower-market stall row: open stalls with buckets of colorful generic flowers and leafy plants, striped awnings, blank signs, empty paved frontage"),
    ("sentra_kuliner_pagi", "Indonesian morning food-court row: open food stalls with glass cases and lamps switched off, folded plastic chairs stacked aside, empty terrace and a quiet street"),
    ("bengkel_las_deret", "row of small Indonesian welding and exhaust workshops: open sheds with work tables and metal racks inside, corrugated roofs, completely empty forecourt, blank signboards"),
]
assert len(SPECS) == 96, len(SPECS)


def pano_surface(tag, desc):
    """Surface strip karakter berjalan HARUS cocok dengan suasana adegan:
    kota = aspal, gang/kampung = paving/cor, sawah/kebun/desa = jalan tanah,
    pantai = pasir/tanah pantai. Tidak semua jadi aspal."""
    t = tag.lower()
    if any(k in t for k in ("sawah", "kebun_sawit", "kebun_kopi", "rumah_kebun",
                            "kebun_teh", "bambu", "pisang", "hutan_jati", "sawah_muda",
                            "sawah_menguning")):
        return ("packed-earth dirt lane / plantation track (tanah padat, bukan aspal) "
                "running horizontally along the bottom")
    if "pantai" in t or "nelayan" in t or "tambak" in t or "kelapa_pesisir" in t:
        return ("sandy packed-earth shore path (pasir padat) "
                "running horizontally along the bottom")
    if any(k in t for k in ("danau", "sungai_dermaga", "muara", "tebing_sungai",
                            "penginapan_danau")):
        return ("packed-earth shore/bank path beside the water "
                "running horizontally along the bottom")
    if t.startswith("desa_") or "jalan_sawah" in t or "masjid_tepi_sawah" in t or "sekolah_desa" in t:
        return ("packed-earth dirt village lane (jalan tanah desa, bukan aspal) "
                "running horizontally along the bottom")
    if "warung_desa" in t or "jalan_tanah" in t:
        return ("packed-earth dirt village lane (jalan tanah, bukan aspal) "
                "running horizontally along the bottom")
    if any(k in t for k in ("desa_bata", "desa_rumah", "desa_kaki", "kampung_")) and "gang" not in t:
        return ("packed-earth village lane with worn concrete patches "
                "running horizontally along the bottom")
    if any(k in t for k in ("jogging", "taman_kota", "alun_alun")):
        return ("flat paving walkway / jogging path running horizontally along the bottom")
    if any(k in t for k in ("gang", "kontrakan", "kos_", "rusunawa", "warung_desa",
                            "toko_kelontong", "sekolah", "puskesmas", "balai_warga",
                            "masjid", "gereja", "perpustakaan", "klinik")):
        return ("stone-paved / concrete lane or yard strip (paving blok / jalan cor, "
                "bukan aspal hitam) running horizontally along the bottom")
    if any(k in t for k in ("sungai_kota", "kanal_kota", "got_besar")):
        return ("paved embankment walkway running horizontally across the foreground")
    if any(k in t for k in ("stasiun", "terminal")):
        return ("empty concrete platform / apron running horizontally along the bottom")
    if any(k in t for k in ("rel_", "jalan_rel")):
        return ("gravel railway-side strip running horizontally along the bottom")
    if any(k in t for k in ("ruko", "pasar", "minimarket", "apotek", "kafe", "konter",
                            "gudang", "kantor", "plaza", "kampus", "perkantoran",
                            "cluster", "townhouse", "perumahan", "gedung", "bengkel",
                            "toko_", "lahan_kosong", "sentra_kuliner", "kios_jasa",
                            "boulevard", "jalan_raya")):
        return ("clean asphalt roadway with a paving sidewalk strip in front of the buildings, "
                "running horizontally along the bottom")
    return ("flat empty ground strip matching this scene (dirt track in countryside, "
            "paving in a kampung lane, asphalt only in town) along the bottom")


def build_jobs(seed_base=3300000):
    jobs = []
    times = ["pagi", "siang", "sore"]
    for i, (tag, desc) in enumerate(SPECS, start=1):
        tl = times[(i - 1) % 3]
        surface = pano_surface(tag, desc)
        prompt = (
            f"{STYLE_FOLLOW}Ultra-wide 2.5:1 straight-on eye-level horizontal side-view strip "
            f"of a continuous asymmetric {desc}. One continuous level horizon across the entire "
            f"width, sharp consistent detail left to right, varied building heights and colors "
            f"with no repeated identical houses in a row. Flat straight empty {surface} "
            f"across bottom ~28-30% — the ground surface must match the scene (a rice-field / "
            f"plantation / village scene gets a dirt lane, a town street gets asphalt). "
            f"{FLAT_TIMES[tl]}. {NO_PEOPLE} "
            f"NO vehicles, NO parked motorcycles."
        )
        jobs.append({
            "wave": (i - 1) // 12 + 1, "index": i, "tag": tag,
            "anchor": ANCH_PANO[(i - 1) % len(ANCH_PANO)],
            "category": "jalan_panjang", "time": tl, "kind": "pano",
            "w": 1920, "h": 768, "seed": seed_base + i * 149,
            "prompt": prompt,
        })
    return jobs


def parse_args():
    ap = argparse.ArgumentParser(description="BGbank pano drama: 96 strip memanjang 2.5:1.")
    ap.add_argument("--refs-dir", default="/content/BGbank/REFERENSI")
    ap.add_argument("--comfy-dir", default="/content/ComfyUI")
    ap.add_argument("--comfy-url", default="http://127.0.0.1:8188")
    ap.add_argument("--workdir", default="/content/bgbank_pano_drama_work")
    ap.add_argument("--batch-name", default="")
    ap.add_argument("--waves", default="1,2,3,4,5,6,7,8")
    ap.add_argument("--seed-base", type=int, default=3300000)
    ap.add_argument("--clip-name", default="qwen_3_4b_fp4_flux2.safetensors")
    ap.add_argument("--target-w", type=int, default=3840)
    ap.add_argument("--no-upload", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    return ap.parse_known_args()[0]


def main():
    args = parse_args()
    all_jobs = build_jobs(args.seed_base)
    want_waves = {int(x.strip()) for x in args.waves.split(",") if x.strip().isdigit()}
    selected = [j for j in all_jobs if j["wave"] in want_waves]
    batch_name = wg.slugify(args.batch_name or "pano_drama_" + datetime.now().strftime("%Y%m%d_%H%M%S"))

    if args.dry_run:
        from collections import Counter
        print(json.dumps({
            "dry_run": True, "batch_name": batch_name, "total": len(selected),
            "by_wave": dict(Counter(j["wave"] for j in selected)),
            "by_category": dict(Counter(j["category"] for j in selected)),
            "unique_anchors": sorted({j["anchor"] for j in selected}),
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
            ref_path = refs_dir / job["anchor"]
            if not ref_path.is_file():
                print(f"[{job['index']}] SKIP anchor missing: {ref_path}", flush=True)
                continue
            ck = str(ref_path)
            if ck not in uploaded_cache:
                uploaded_cache[ck] = comfy.upload_ref(ref_path)
            stem = f"{batch_name}_w{wnum}_{job['index']:03d}_{job['tag']}_{job['time']}_{job['seed']}"
            wf = build_workflow_01(
                prompt=job["prompt"], ref_image_name=uploaded_cache[ck], seed=job["seed"],
                width=job["w"], height=job["h"], anchor_megapixels=0.45,
                clip_name=args.clip_name, filename_prefix=stem)
            try:
                pid = comfy.queue(wf)
                png_bytes, tinfo = comfy.wait_and_download(pid)
            except Exception as exc:
                print(f"[{job['index']}] GAGAL {stem}: {exc}", flush=True)
                continue
            out_png = base_dir / f"{stem}.png"
            out_png.write_bytes(png_bytes)
            wave_base_items.append((str(out_png), job["kind"]))
            wave_meta[out_png.name] = (job, stem, job["anchor"], tinfo)
            total_ok += 1
            print(f"[w{wnum} {len(wave_base_items)}/{len(wjobs)}] OK {job['tag']} srv={tinfo['srv_exec_s']}s", flush=True)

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
                        "tag": job["tag"], "lighting": "flat_overcast",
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
