#!/usr/bin/env python3
"""
sample_v2.py — Generator BGbank v2 (cepat di T4, variasi nyata per kategori,
upscale terpisah memakai realesr-animevideov3.pth).

Perbaikan utama dibanding sample_mass.py:
  1. Text encoder RINGAN: default `qwen_3_4b_fp4_flux2.safetensors` (3.58 GiB)
     atau `--clip-gguf Qwen3-4B-Q4_K_M.gguf` (via CLIPLoaderGGUF).
  2. ZERO upscaler di dalam loop ComfyUI -> VRAM T4 tetap lega (`--highvram`),
     tidak ada swap antar gambar. Upscale `realesr-animevideov3.pth` (2.4 MB,
     model anime sama dengan upscale_new.py) dijalankan di BATCH PASS terpisah
     SETELAH seluruh base 1280x720 selesai.
  3. Prompt KAYA VARIASI per kategori (tidak ada lagi rumus klon `(v*2)%6`
     dan tidak ada lagi pos_ronda/jalan_gang yang dipaksa jadi rumah):
     pos_ronda, jalan_gang, teras_depan, perumahan, kampung, ruko, warung,
     kamar (tanpa jendela, BUKAN putih steril), ruang_tamu (lantai bawah
     kosong untuk TSB, TANPA punggung TV hitam raksasa di foreground!),
     dan jalan_panjang (panorama konsisten dengan variasi bangunan/warna).
  4. Timer jujur per tahap (comfy_exec_s, fetch_s, upscale_s, total_s)
     disimpan ke `timing_report.json` + contact sheet bernomor.
  5. `--upload` opsional (default: hanya buat gambar + contact sheet untuk
     QC visual terlebih dahulu; tidak mencemari Supabase/HF sebelum lolos).
"""
import argparse
import io
import json
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

try:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
except NameError:
    pass
for _cand in ("/content/BGbank/colab_worker", "/content/bgbank_job/colab_worker"):
    if _cand not in sys.path:
        sys.path.insert(0, _cand)

import worker_generate as wg  # noqa: E402

SAVE_NODE = "17"

STYLE_FOLLOW = (
    "REFERENCE USAGE RULE: Keep the exact same art style, medium, linework, "
    "texture grain, and natural color harmony as the reference image — do NOT "
    "change the art style at all. Borrow ONLY the drawing style, NOT the "
    "exact layout or object positions. "
)

DOOR_RULE = (
    "Every house shows EXACTLY ONE single-panel wooden door (one door leaf "
    "only — NO double door, NO extra doorways, NO second door on the side), "
    "fully visible and unobstructed with a clear open walkway/floor leading "
    "to it."
)

NO_JUNK = "NO people, NO characters, NO crowds, NO readable text, NO logos, NO watermarks."

# ----------------------------------------------------------------------
# Bank variasi kaya (diacak/digilir merata — TIDAK ada lagi (v*2)%6!)
# ----------------------------------------------------------------------
EXT_PALETTES = [
    ("weathered pale cream plaster with subtle damp staining near the base", "classic red-orange clay tile roof"),
    ("soft warm beige stucco with faded terracotta trim", "aged brown clay tile roof"),
    ("dusty sage-green wall with cream window frames", "dark terracotta pitched roof"),
    ("muted dusty blue-grey wall with white plaster edging", "weathered corrugated zinc and tile roof"),
    ("pale butter-yellow painted plaster with brown base molding", "classic curved red tile roof"),
    ("off-white plastered brick wall with light grey lower plinth", "slate-grey flat-edged tiled roof"),
    ("warm peach-ochre plaster wall with faded dark-brown woodwork", "traditional Javanese limasan tile roof"),
    ("soft muted teal-grey wall with natural stone accent column", "red-brown clay tile roof"),
]

EXT_FEATURES = [
    "a shallow covered front terrace with two slim square concrete pillars, one ceramic pot beside the far corner only",
    "two wooden louvred windows flanking the facade with thin lace curtains slightly visible inside, narrow eaves",
    "an exposed red-brick lower wainscot (~30% height), a simple wooden bench pushed against the far side wall",
    "a small porch overhang supported by timber brackets, hanging fern at the far corner edge away from the door",
    "asymmetric front facade with one wider multi-pane wooden window and a small tiled canopy above the door",
    "modest concrete veranda steps (one low step), wall-mounted mailbox and old light fixture beside the doorway",
]

# ----------------------------------------------------------------------
# 8-job curated test suite (1 per kategori kunci, anchor berbeda!)
# ----------------------------------------------------------------------
TEST_8_JOBS = [
    # 1. Pos ronda (tetap pos ronda, BUKAN rumah klon!)
    ("AGEN2klepto_env_JALAN_KAMPUNG_POS_RONDA_SIANG.jpg", "pos_ronda", "siang", 510101,
     "normal", 1280, 720),
    # 2. Jalan gang kampung (tetap gang + deretan rumah, BUKAN 1 rumah!)
    ("BARU2susi_env_JALAN_GANG_RUMAH_PAK_SLAMET.jpg", "jalan_gang", "pagi", 510202,
     "normal", 1280, 720),
    # 3. Perumahan lega (wide framing, dinding cream/kuning + variasi baru)
    ("AGEN1sahabatmukadua_env_JALAN_KAMPUNG_CERAH_PANORAMA.jpg", "perumahan", "siang", 510303,
     "normal", 1280, 720),
    # 4. Teras depan rumah kampung (anchor cel-shaded vibrant)
    ("TERAS_DEPAN_RUMAH (1).jpeg", "teras_depan", "sore", 510404,
     "normal", 1280, 720),
    # 5. Ruko kecil Indonesia (dari anchor jalan kampung cerah)
    ("AGEN1sahabatmukadua_env_PINGGIR_JALAN_DEKAT_GANG.jpg", "ruko", "siang", 510505,
     "normal", 1280, 720),
    # 6. Kamar tidur (TANPA jendela, BUKAN putih steril — detail rumah Indo!)
    ("KAMAR (3).jpg", "kamar", "pagi", 510606,
     "normal", 1280, 720),
    # 7. Ruang tamu (sofa hadap kamera, lantai bawah 100% kosong utk TSB, TANPA blok hitam TV!)
    ("RUANG_TAMU (2).jpg", "ruang_tamu", "sore", 510707,
     "normal", 1280, 720),
    # 8. Panorama jalan panjang (anchor prop_jalanan11, tanpa tiling, variasi nyata)
    ("prop_jalanan11.jpg", "jalan_panjang", "siang", 510808,
     "pano", 0, 0),
]

TIMES = {
    "pagi": "soft fresh morning daylight, pale clear sky, gentle crisp light, bright and clearly readable",
    "siang": "bright natural midday tropical daylight, clear blue sky with soft white clouds, vivid balanced exposure",
    "sore": "warm late-afternoon golden sunlight, soft amber-peach sky, bright and clearly readable (never dark)",
}


def build_prompt(category, variant_idx, time_label, anchor_name=""):
    td = TIMES.get(time_label, TIMES["siang"])
    wall, roof = EXT_PALETTES[variant_idx % len(EXT_PALETTES)]
    feat = EXT_FEATURES[(variant_idx * 3 + 1) % len(EXT_FEATURES)]
    door_pos = ["left-of-center", "center-left", "center-right", "right-of-center"][variant_idx % 4]

    if category == "pos_ronda":
        return (
            f"{STYLE_FOLLOW}Create a NEW Indonesian village guard post (pos ronda / gardu) scene "
            f"along a quiet kampung roadside: an elevated open-sided wooden timber pavilion with "
            f"weathered red-brown clay tile roof, bare hanging bulb cord, wooden plank platform "
            f"for sitting, flanked on one side by a worn cream-brick house wall and on the other "
            f"by a tropical shade tree (rambutan or banana leaves) and small kampung alley receding "
            f"behind it. Straight-on eye-level 16:9 camera framing, clear flat empty dirt-and-asphalt "
            f"road across the bottom ~25% of the frame for characters. NO fence blocking the post. "
            f"{td}. {NO_JUNK}"
        )

    if category == "jalan_gang":
        return (
            f"{STYLE_FOLLOW}Create a NEW straight-on Indonesian kampung alleyway / neighborhood street "
            f"scene (NOT a single close-up house): a continuous row of 3 to 4 modest varied Indonesian "
            f"houses lining the street side by side with different pastel/weathered plaster walls "
            f"(cream, pale ochre, muted sage, faded grey), mixed clay-tile roofs, overhead wooden "
            f"utility poles with sagging power cables, concrete roadside drain cover, small potted "
            f"plants and a frangipani or banana tree peeking behind rooftops. Keep gates/walls low "
            f"or open so doors stay visible, each house having one single-panel door. Wide straight-on "
            f"eye-level 16:9 framing looking along/across the street, flat empty paved asphalt road "
            f"across the bottom ~28% foreground. {td}. {NO_JUNK}"
        )

    if category == "perumahan":
        return (
            f"{STYLE_FOLLOW}Create a NEW wide spacious Indonesian suburban house exterior: ONE modest "
            f"single-story house set back in the frame with generous open sky and wide yard around it "
            f"(NOT a tight crop). House has {wall}, {roof}, {feat}, with its single wooden door placed "
            f"{door_pos}. Low open front lawn with stepping stones leading straight to the door, small "
            f"tropical shrubs ONLY at the far left and right edges, big leafy tree at one far edge. "
            f"Straight-on eye-level camera facing the facade directly (max ~10 degrees side angle). "
            f"Absolutely NO fence, NO gate, NO enclosing wall in front of the house. {DOOR_RULE} "
            f"Flat empty foreground ground across bottom ~22%. {td}. {NO_JUNK}"
        )

    if category == "teras_depan":
        return (
            f"{STYLE_FOLLOW}Create a NEW Indonesian house front terrace scene (action stage framing): "
            f"house with {wall}, {roof}, tiled front porch floor elevated by one low concrete step, "
            f"{feat}, single wooden door on the {door_pos} side fully visible and unobstructed. "
            f"A plastic rattan chair or simple low stool tucked against the far wall side, potted "
            f"bougainvillea and sansevieria at the terrace outer edges only. Straight-on eye-level "
            f"16:9 framing facing the house wall directly, NO fence, NO gate, NO diagonal tilt, "
            f"clear wide empty porch/ground strip across the bottom ~24%. {DOOR_RULE} {td}. {NO_JUNK}"
        )

    if category == "ruko":
        return (
            f"{STYLE_FOLLOW}Create a NEW straight-on front view of a modest Indonesian two-story "
            f"shop-house (ruko) street row: ground floor has a closed pale-grey corrugated metal "
            f"rolling shutter on one side and EXACTLY ONE single-panel painted wooden door clearly "
            f"visible beside it, plain blank weathered signboard above (NO text, NO letters, NO logo), "
            f"striped canvas or thin metal rain awning, upper-floor shuttered windows with simple AC "
            f"outdoor unit, neighboring edge of another muted-colored ruko peeking at the far sides. "
            f"Wide straight-on eye-level 16:9 framing, completely empty flat concrete sidewalk and "
            f"asphalt edge across the bottom ~25%. NO fence, NO vehicles, NO parked motorcycles. "
            f"{DOOR_RULE} {td}. {NO_JUNK}"
        )

    if category == "warung":
        return (
            f"{STYLE_FOLLOW}Create a NEW straight-on front view of a humble Indonesian roadside "
            f"warung stall: corrugated zinc awning extending slightly forward over a modest timber "
            f"serving counter with a glass display case holding generic colorful food jars, a long "
            f"wooden bench beside it, plastic hanging sachets silhouette (no readable brands), "
            f"weathered painted plywood walls ({wall}), adjacent kampung foliage on the far side. "
            f"Straight-on eye-level 16:9 framing, wide empty ground/road across the bottom ~26%, "
            f"one single wooden doorway beside the stall unobstructed. {td}. {NO_JUNK}"
        )

    if category == "kamar":
        bed_side = "right" if variant_idx % 2 == 0 else "left"
        door_side = "left" if bed_side == "right" else "right"
        wall_tone = ["warm muted cream plaster with gentle natural weathering",
                     "soft faded pale-olive plaster with subtle age variation",
                     "warm pale peach-beige plaster with gentle hand-painted patina"][variant_idx % 3]
        blanket = ["muted sage-teal cotton blanket with simple check edge",
                   "faded dusty-blue woven blanket with white pillow",
                   "warm terracotta-brown cotton blanket with neat cream sheet"][variant_idx % 3]
        return (
            f"{STYLE_FOLLOW}Create a NEW lived-in Indonesian middle-lower bedroom interior (NOT "
            f"a sterile white hospital room!): walls are {wall_tone}, plain flat ceiling (~12% strip "
            f"at top), modest 40x40 off-white ceramic tile floor with visible subtle grout lines. "
            f"Single wooden bed against the {bed_side} side wall with {blanket} and two pillows. "
            f"On the {door_side} side of the back wall: EXACTLY ONE rich medium-brown wooden panel "
            f"door (~50% frame height, clear rectangular frame, brass handle, light switch plate "
            f"beside it) — clearly distinct from and FAR AWAY from the tall dark wooden wardrobe "
            f"placed near the far {bed_side} edge. Lived-in everyday details on the back wall: "
            f"a small scenic wall calendar, a wooden peg rack with a hanging towel, a wall-mounted "
            f"oscillating fan, and a tiny wooden bedside stool with a water glass/alarm clock. "
            f"Strictly WINDOWLESS bedroom (NO window at all — the door leads to an inner hallway). "
            f"Strict MEDIUM-TIGHT 16:9 straight-on eye-level camera facing the back wall, wall-to-"
            f"floor baseboard LOW at ~78% from top leaving ~22% completely empty flat tile floor "
            f"across the bottom for characters. {td}. {NO_JUNK}"
        )

    if category == "ruang_tamu":
        sofa_style = [
            "warm tan-brown 3-seat fabric sofa with soft cushions",
            "modest dark-wood-framed sofa with muted sage-green cushions",
            "simple weathered rattan/wood Indonesian sofa with cream-beige cushions",
        ][variant_idx % 3]
        wall_tone = ["warm muted cream plaster with gentle natural weathering",
                     "soft faded pale blue-grey plaster with subtle patina",
                     "warm pale beige-sand plaster with light trim molding"][variant_idx % 3]
        door_side = "right" if variant_idx % 2 == 0 else "left"
        win_side = "left" if door_side == "right" else "right"
        return (
            f"{STYLE_FOLLOW}Create a NEW lived-in Indonesian middle-lower rental living room "
            f"interior (staging-ready for 2D animation): walls are {wall_tone}, plain flat ceiling "
            f"(thin ~12% strip at top), standard 40x40 off-white ceramic tile floor. Against the "
            f"back wall sits a {sofa_style} FACING DIRECTLY TOWARD THE CAMERA (front of sofa fully "
            f"visible — NEVER sideways, NEVER turned away). On the {door_side} side of the back wall: "
            f"EXACTLY ONE ordinary medium-brown wooden panel door (~50% frame height, clear frame, "
            f"unobstructed, light switch beside it). On the far {win_side} wall edge: a modest wooden "
            f"window with simple tied-back curtain letting in daylight. Lived-in everyday details on "
            f"the back wall: a wall-mounted electric fan, a round wall clock, a small framed family-"
            f"landscape picture, and a wall calendar. IMPORTANT: DO NOT place any television, TV back, "
            f"black rectangle, or furniture in the bottom foreground — the television sits off-camera "
            f"behind the viewer facing the sofa. Strict MEDIUM-TIGHT 16:9 straight-on eye-level camera, "
            f"baseboard LOW at ~78% leaving ~22-25% completely empty open tiled floor across the "
            f"bottom for animated characters to stand and walk. {td}. {NO_JUNK}"
        )

    # jalan_panjang (panorama continuous strip)
    return (
        f"{STYLE_FOLLOW}Keep a long straight horizontal Indonesian road panorama strip with one "
        f"continuous level horizon and road running cleanly across the ENTIRE width from left edge "
        f"to right edge — asymmetric natural variety (DO NOT mirror left and right sides!). Refresh "
        f"the houses along the strip with varied muted Indonesian plaster colors (cream, dusty blue, "
        f"terracotta, sage, pale ochre), varied roof heights (clay tiles and zinc), lush banana and "
        f"mango trees spaced irregularly, utility poles with power lines, sharp consistent detail "
        f"from far left edge to far right edge. Flat empty road foreground along the bottom. "
        f"{td}. {NO_JUNK}"
    )


def infer_category(name):
    u = name.upper()
    if "POS_RONDA" in u:
        return "pos_ronda"
    if "KAMAR" in u:
        return "kamar"
    if "RUANG_TAMU" in u:
        return "ruang_tamu"
    if "RUKO" in u:
        return "ruko"
    if "WARUNG" in u:
        return "warung"
    if "GANG" in u or "PINGGIR_JALAN" in u or "JALAN_KAMPUNG" in u or "DEKATKAMPUS" in u:
        return "jalan_gang"
    if "TERAS" in u:
        return "teras_depan"
    return "perumahan"


def build_clip_node(clip_name, use_clip_gguf):
    if use_clip_gguf:
        return {"class_type": "CLIPLoaderGGUF",
                "inputs": {"clip_name": clip_name, "type": "flux2"}}
    return {"class_type": "CLIPLoader",
            "inputs": {"clip_name": clip_name, "type": "flux2", "device": "default"}}


def build_workflow_01(*, prompt, ref_image_name, seed, width=1280, height=720,
                      anchor_megapixels=0.5,
                      unet_name="flux-2-klein-4b-Q8_0.gguf",
                      clip_name="qwen_3_4b_fp4_flux2.safetensors",
                      use_clip_gguf=False,
                      vae_name="flux2-vae.safetensors",
                      filename_prefix="bgbank_v2"):
    """Workflow 01 StyleRef TANPA upscaler di dalam graph (VRAM lega!)."""
    return {
        "1": {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": unet_name}},
        "2": build_clip_node(clip_name, use_clip_gguf),
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": vae_name}},
        "20": {"class_type": "LoadImage", "inputs": {"image": ref_image_name}},
        "21": {"class_type": "ImageScaleToTotalPixels",
               "inputs": {"image": ["20", 0], "upscale_method": "lanczos",
                          "megapixels": anchor_megapixels, "resolution_steps": 16}},
        "22": {"class_type": "VAEEncode",
               "inputs": {"pixels": ["21", 0], "vae": ["3", 0]}},
        "23": {"class_type": "CLIPTextEncode",
               "inputs": {"text": prompt, "clip": ["2", 0]}},
        "24": {"class_type": "ConditioningZeroOut",
               "inputs": {"conditioning": ["23", 0]}},
        "25": {"class_type": "ReferenceLatent",
               "inputs": {"conditioning": ["23", 0], "latent": ["22", 0]}},
        "26": {"class_type": "ReferenceLatent",
               "inputs": {"conditioning": ["24", 0], "latent": ["22", 0]}},
        "10": {"class_type": "RandomNoise", "inputs": {"noise_seed": seed}},
        "11": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "euler"}},
        "12": {"class_type": "Flux2Scheduler",
               "inputs": {"steps": 4, "width": width, "height": height}},
        "13": {"class_type": "CFGGuider",
               "inputs": {"cfg": 1.0, "model": ["1", 0],
                          "positive": ["25", 0], "negative": ["26", 0]}},
        "14": {"class_type": "EmptyFlux2LatentImage",
               "inputs": {"width": width, "height": height, "batch_size": 1}},
        "15": {"class_type": "SamplerCustomAdvanced",
               "inputs": {"noise": ["10", 0], "guider": ["13", 0],
                          "sampler": ["11", 0], "sigmas": ["12", 0],
                          "latent_image": ["14", 0]}},
        "16": {"class_type": "VAEDecode",
               "inputs": {"samples": ["15", 0], "vae": ["3", 0]}},
        "17": {"class_type": "SaveImage",
               "inputs": {"filename_prefix": filename_prefix, "images": ["16", 0]}},
    }


def build_workflow_pano(*, prompt, ref_image_name, seed, megapixels=1.5,
                        unet_name="flux-2-klein-4b-Q8_0.gguf",
                        clip_name="qwen_3_4b_fp4_flux2.safetensors",
                        use_clip_gguf=False,
                        vae_name="flux2-vae.safetensors",
                        filename_prefix="bgbank_v2"):
    """Workflow 02 ref-guided panorama tanpa tiling & tanpa upscaler internal."""
    return {
        "1": {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": unet_name}},
        "2": build_clip_node(clip_name, use_clip_gguf),
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": vae_name}},
        "20": {"class_type": "LoadImage", "inputs": {"image": ref_image_name}},
        "21": {"class_type": "ImageScaleToTotalPixels",
               "inputs": {"image": ["20", 0], "upscale_method": "lanczos",
                          "megapixels": megapixels, "resolution_steps": 16}},
        "27": {"class_type": "GetImageSize", "inputs": {"image": ["21", 0]}},
        "22": {"class_type": "VAEEncode",
               "inputs": {"pixels": ["21", 0], "vae": ["3", 0]}},
        "23": {"class_type": "CLIPTextEncode",
               "inputs": {"text": prompt, "clip": ["2", 0]}},
        "24": {"class_type": "ConditioningZeroOut",
               "inputs": {"conditioning": ["23", 0]}},
        "25": {"class_type": "ReferenceLatent",
               "inputs": {"conditioning": ["23", 0], "latent": ["22", 0]}},
        "26": {"class_type": "ReferenceLatent",
               "inputs": {"conditioning": ["24", 0], "latent": ["22", 0]}},
        "10": {"class_type": "RandomNoise", "inputs": {"noise_seed": seed}},
        "11": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "euler"}},
        "12": {"class_type": "Flux2Scheduler",
               "inputs": {"steps": 4, "width": ["27", 0], "height": ["27", 1]}},
        "13": {"class_type": "CFGGuider",
               "inputs": {"cfg": 1.0, "model": ["1", 0],
                          "positive": ["25", 0], "negative": ["26", 0]}},
        "14": {"class_type": "EmptyFlux2LatentImage",
               "inputs": {"width": ["27", 0], "height": ["27", 1], "batch_size": 1}},
        "15": {"class_type": "SamplerCustomAdvanced",
               "inputs": {"noise": ["10", 0], "guider": ["13", 0],
                          "sampler": ["11", 0], "sigmas": ["12", 0],
                          "latent_image": ["14", 0]}},
        "16": {"class_type": "VAEDecode",
               "inputs": {"samples": ["15", 0], "vae": ["3", 0]}},
        "17": {"class_type": "SaveImage",
               "inputs": {"filename_prefix": filename_prefix, "images": ["16", 0]}},
    }


class FastComfyClient:
    def __init__(self, base_url):
        import requests
        self.base = base_url.rstrip("/")
        self.http = requests.Session()
        self.client_id = str(uuid.uuid4())

    def is_alive(self):
        try:
            return self.http.get(self.base + "/system_stats", timeout=5).status_code == 200
        except Exception:
            return False

    def free_vram(self):
        try:
            self.http.post(self.base + "/free",
                           json={"unload_models": True, "free_memory": True}, timeout=15)
        except Exception:
            pass

    def upload_ref(self, path):
        path = Path(path)
        with open(path, "rb") as fh:
            r = self.http.post(
                self.base + "/upload/image",
                files={"image": (path.name, fh, "image/jpeg")},
                data={"type": "input", "overwrite": "true"},
                timeout=120,
            )
        r.raise_for_status()
        return r.json().get("name", path.name)

    def queue(self, wf):
        r = self.http.post(self.base + "/prompt",
                           json={"prompt": wf, "client_id": self.client_id}, timeout=30)
        if r.status_code != 200:
            raise RuntimeError(f"/prompt HTTP {r.status_code}: {r.text[:500]}")
        return r.json()["prompt_id"]

    def wait_and_download(self, prompt_id, timeout_s=300):
        t_wait0 = time.time()
        deadline = t_wait0 + timeout_s
        while time.time() < deadline:
            r = self.http.get(f"{self.base}/history/{prompt_id}", timeout=30)
            r.raise_for_status()
            hist = r.json().get(prompt_id)
            if hist:
                status = hist.get("status", {})
                if status.get("status_str") == "error":
                    raise RuntimeError(f"ComfyUI error: {json.dumps(status)[:800]}")
                images = hist.get("outputs", {}).get(SAVE_NODE, {}).get("images") or []
                if images:
                    t_exec_end = time.time()
                    meta = images[0]
                    t_dl0 = time.time()
                    img = self.http.get(self.base + "/view", params={
                        "filename": meta["filename"],
                        "subfolder": meta.get("subfolder", ""),
                        "type": meta.get("type", "output"),
                    }, timeout=120)
                    img.raise_for_status()
                    t_dl_s = time.time() - t_dl0
                    # Server timing jika ada di messages ComfyUI
                    srv_exec_s = None
                    msgs = status.get("messages") or []
                    t_start = t_succ = None
                    for m_type, m_data in msgs:
                        if m_type == "execution_start":
                            t_start = m_data.get("timestamp")
                        elif m_type == "execution_success":
                            t_succ = m_data.get("timestamp")
                    if t_start is not None and t_succ is not None:
                        srv_exec_s = round((t_succ - t_start) / 1000.0, 2)
                    return img.content, {
                        "wall_gen_s": round(t_exec_end - t_wait0, 2),
                        "srv_exec_s": srv_exec_s,
                        "fetch_s": round(t_dl_s, 2),
                    }
            time.sleep(0.4)
        raise TimeoutError(f"timeout waiting {prompt_id} > {timeout_s}s")


def upscale_batch_anime(base_paths, out_4k_dir, out_thumb_dir, model_path,
                        target_w=3840, kinds=None, skip_upscale=False):
    """Batch upscale TERPISAH memakai realesr-animevideov3.pth (2.4 MB) via spandrel."""
    import numpy as np
    import torch
    from PIL import Image, ImageFilter

    out_4k_dir = Path(out_4k_dir)
    out_thumb_dir = Path(out_thumb_dir)
    out_4k_dir.mkdir(parents=True, exist_ok=True)
    out_thumb_dir.mkdir(parents=True, exist_ok=True)
    kinds = kinds or {}

    model = None
    device = "cuda" if torch.cuda.is_available() else "cpu"
    use_fp16 = (device == "cuda")
    t_load = 0.0
    if not skip_upscale and Path(model_path).is_file():
        t0 = time.time()
        from spandrel import ModelLoader
        model = ModelLoader().load_from_file(str(model_path)).model
        model.eval().to(device)
        if use_fp16:
            model.half()
        t_load = round(time.time() - t0, 2)
        print(f"[upscale] loaded {Path(model_path).name} on {device} fp16={use_fp16} ({t_load}s)",
              flush=True)

    timings = {}
    for p in base_paths:
        p = Path(p)
        kind = kinds.get(p.name, "normal")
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

        t_save0 = time.time()
        w, h = img.size
        if kind == "pano":
            tw = target_w
            th = max(1, round(h * tw / w))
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
        if img.size != (tw, th):
            img = img.resize((tw, th), Image.LANCZOS)

        out_webp = out_4k_dir / (p.stem + ".webp")
        img.save(str(out_webp), "WEBP", quality=92, method=2)

        thumb_h = max(1, round(480 * th / tw))
        thumb = img.resize((480, thumb_h), Image.LANCZOS)
        thumb = thumb.filter(ImageFilter.UnsharpMask(radius=2, percent=50, threshold=3))
        out_thumb = out_thumb_dir / (p.stem + ".webp")
        thumb.save(str(out_thumb), "WEBP", quality=78, method=4)
        t_save = round(time.time() - t_save0, 2)
        timings[p.name] = {"upscale_s": t_up, "save_webp_s": t_save,
                           "out_4k": str(out_webp), "out_thumb": str(out_thumb)}
        print(f"[upscale] {p.stem}.webp -> {tw}x{th} up={t_up:.2f}s save={t_save:.2f}s", flush=True)

    if model is not None and device == "cuda":
        del model
        torch.cuda.empty_cache()
    return t_load, timings


def build_contact_sheet(thumb_entries, out_jpg, cols=4, cell_w=480, cell_h=270):
    from PIL import Image, ImageDraw, ImageFont
    rows = max(1, (len(thumb_entries) + cols - 1) // cols)
    sheet = Image.new("RGB", (cols * cell_w, rows * cell_h), (24, 24, 28))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.load_default(size=20)
    except TypeError:
        font = ImageFont.load_default()
    for i, (label, path) in enumerate(thumb_entries):
        c, r = i % cols, i // cols
        x0, y0 = c * cell_w, r * cell_h
        if Path(path).is_file():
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
    ap = argparse.ArgumentParser(description="BGbank v2 fast generator + separate anime upscaler.")
    ap.add_argument("--mode", choices=["test8", "mass"], default="test8")
    ap.add_argument("--refs-dir", default="/content/BGbank/REFERENSI")
    ap.add_argument("--comfy-dir", default="/content/ComfyUI")
    ap.add_argument("--comfy-url", default="http://127.0.0.1:8188")
    ap.add_argument("--workdir", default="/content/bgbank_v2_work")
    ap.add_argument("--batch-name", default="")
    ap.add_argument("--variants", type=int, default=3)
    ap.add_argument("--seed-start", type=int, default=612026)
    ap.add_argument("--clip-name", default="qwen_3_4b_fp4_flux2.safetensors")
    ap.add_argument("--clip-gguf", action="store_true")
    ap.add_argument("--pano-mp", type=float, default=1.5)
    ap.add_argument("--target-w", type=int, default=3840)
    ap.add_argument("--skip-upscale", action="store_true")
    ap.add_argument("--upload", action="store_true",
                    help="Upload ke HF+Supabase (default OFF supaya QC dulu sebelum upload!).")
    ap.add_argument("--dry-run", action="store_true")
    return ap.parse_known_args()[0]


def main():
    args = parse_args()
    refs_dir = Path(args.refs_dir)
    batch_name = wg.slugify(
        args.batch_name or f"v2_{args.mode}_" + datetime.now().strftime("%Y%m%d_%H%M%S"))

    planned = []
    if args.mode == "test8":
        for i, (anchor, cat, t_lbl, seed, kind, w, h) in enumerate(TEST_8_JOBS):
            prompt = build_prompt(cat, i, t_lbl, anchor)
            planned.append({
                "index": i + 1, "anchor": anchor, "category": cat, "variant": t_lbl,
                "seed": seed, "kind": kind, "width": w, "height": h, "prompt": prompt,
                "stem": f"{batch_name}_{i+1:02d}_{cat}_{t_lbl}_{seed}",
            })
    else:
        from PIL import Image
        anchors = []
        for p in sorted(refs_dir.iterdir()):
            if p.is_file() and p.suffix.lower() in {".jpg", ".jpeg", ".png"}:
                try:
                    with Image.open(p) as im:
                        w, h = im.size
                except Exception:
                    continue
                kind = "pano" if w / max(1, h) >= 2.4 else "normal"
                cat = "jalan_panjang" if kind == "pano" else infer_category(p.name)
                anchors.append((p.name, kind, cat))
        time_order = ["pagi", "siang", "sore"]
        n = 0
        for ai, (aname, kind, cat) in enumerate(anchors):
            for v in range(args.variants):
                t_lbl = time_order[(ai + v) % 3]
                seed = args.seed_start + n * 137
                prompt = build_prompt(cat, ai * args.variants + v, t_lbl, aname)
                planned.append({
                    "index": n + 1, "anchor": aname, "category": cat, "variant": t_lbl,
                    "seed": seed, "kind": kind, "width": 1280, "height": 720, "prompt": prompt,
                    "stem": f"{batch_name}_{n+1:03d}_{cat}_{t_lbl}_{seed}",
                })
                n += 1

    if args.dry_run:
        from collections import Counter
        print(json.dumps({
            "dry_run": True, "mode": args.mode, "batch_name": batch_name,
            "total": len(planned), "clip": args.clip_name, "clip_gguf": args.clip_gguf,
            "by_category": dict(Counter(j["category"] for j in planned)),
            "sample_prompts": {j["category"]: j["prompt"][:220] for j in planned},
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

    print(f"[start] batch={batch_name} jobs={len(planned)} clip={args.clip_name} "
          f"(gguf={args.clip_gguf}) pano_mp={args.pano_mp} target_w={args.target_w}",
          flush=True)

    uploaded_cache = {}
    base_paths = []
    kinds_map = {}
    rows_meta = {}
    gen_records = []
    t_phase1 = time.time()

    for job in planned:
        ref_path = refs_dir / job["anchor"]
        if not ref_path.is_file():
            print(f"[{job['index']}/{len(planned)}] SKIP anchor tidak ada: {ref_path}", flush=True)
            continue
        t_job0 = time.time()
        if job["anchor"] not in uploaded_cache:
            uploaded_cache[job["anchor"]] = comfy.upload_ref(ref_path)
        ref_in_comfy = uploaded_cache[job["anchor"]]
        if job["kind"] == "pano":
            wf = build_workflow_pano(
                prompt=job["prompt"], ref_image_name=ref_in_comfy, seed=job["seed"],
                megapixels=args.pano_mp, clip_name=args.clip_name,
                use_clip_gguf=args.clip_gguf, filename_prefix=job["stem"])
        else:
            wf = build_workflow_01(
                prompt=job["prompt"], ref_image_name=ref_in_comfy, seed=job["seed"],
                width=job["width"] or 1280, height=job["height"] or 720,
                clip_name=args.clip_name, use_clip_gguf=args.clip_gguf,
                filename_prefix=job["stem"])
        pid = comfy.queue(wf)
        png_bytes, tinfo = comfy.wait_and_download(pid)
        out_png = base_dir / f"{job['stem']}.png"
        out_png.write_bytes(png_bytes)
        base_paths.append(out_png)
        kinds_map[out_png.name] = job["kind"]
        rows_meta[out_png.name] = (job, wf)
        rec = {
            "index": job["index"], "category": job["category"], "kind": job["kind"],
            "anchor": job["anchor"], "stem": job["stem"],
            "bytes_png": len(png_bytes),
            **tinfo, "job_wall_s": round(time.time() - t_job0, 2),
        }
        gen_records.append(rec)
        print(f"[{job['index']}/{len(planned)}] BASE OK {job['category']}/{job['kind']} "
              f"srv={tinfo['srv_exec_s']}s wall={tinfo['wall_gen_s']}s fetch={tinfo['fetch_s']}s",
              flush=True)

    phase1_s = round(time.time() - t_phase1, 2)
    print(f"[phase1] {len(base_paths)} base images selesai dalam {phase1_s}s", flush=True)

    # Bebaskan VRAM ComfyUI sebelum upscale batch (zero contention, tetap warm server!)
    comfy.free_vram()
    upscaler_pth = Path(args.comfy_dir) / "models/upscale_models/realesr-animevideov3.pth"
    t_phase2 = time.time()
    t_up_load, up_timings = upscale_batch_anime(
        base_paths, out_4k, out_th, upscaler_pth,
        target_w=args.target_w, kinds=kinds_map, skip_upscale=args.skip_upscale)
    phase2_s = round(time.time() - t_phase2, 2)

    # Contact sheet
    entries = []
    for rec in gen_records:
        name = rec["stem"] + ".png"
        up = up_timings.get(name, {})
        rec["upscale_s"] = up.get("upscale_s")
        rec["save_webp_s"] = up.get("save_webp_s")
        rec["est_total_per_img_s"] = round(
            (rec.get("srv_exec_s") or rec["wall_gen_s"]) + (up.get("upscale_s") or 0) + (up.get("save_webp_s") or 0), 2)
        entries.append((f"#{rec['index']} {rec['category']} ({rec['est_total_per_img_s']:.1f}s)",
                        up.get("out_thumb", "")))

    sheet_path = workdir / f"{batch_name}_sheet.jpg"
    build_contact_sheet(entries, sheet_path, cols=4)

    warm_normals = [r for r in gen_records if r["index"] > 1 and r["kind"] == "normal"]
    avg_gen_warm = round(sum(r["wall_gen_s"] for r in warm_normals) / max(1, len(warm_normals)), 2)
    avg_up = round(sum((r["upscale_s"] or 0) for r in gen_records) / max(1, len(gen_records)), 2)
    report = {
        "batch_name": batch_name,
        "clip_name": args.clip_name,
        "clip_gguf": args.clip_gguf,
        "phase1_gen_total_s": phase1_s,
        "phase2_upscale_load_s": t_up_load,
        "phase2_upscale_total_s": phase2_s,
        "avg_normal_warm_gen_s": avg_gen_warm,
        "avg_upscale_s": avg_up,
        "sheet_path": str(sheet_path),
        "images": gen_records,
    }
    report_path = workdir / "timing_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "SUMMARY": {
            "batch_name": batch_name,
            "count": len(gen_records),
            "phase1_gen_total_s": phase1_s,
            "phase2_upscale_total_s": phase2_s,
            "avg_normal_warm_gen_s": avg_gen_warm,
            "avg_upscale_s": avg_up,
            "sheet_path": str(sheet_path),
            "report_path": str(report_path),
        }
    }, indent=2), flush=True)

    if args.upload:
        wg.load_env_file()
        env_values = {
            "HF_TOKEN": wg.env("HF_TOKEN"),
            "HF_USERNAME": wg.env("HF_USERNAME"),
            "SUPABASE_URL": wg.env("SUPABASE_URL"),
            "SUPABASE_SERVICE_ROLE_KEY": wg.env("SUPABASE_SERVICE_ROLE_KEY"),
            "SUPABASE_THUMB_BUCKET": wg.env("SUPABASE_THUMB_BUCKET", "thumbnails"),
        }
        env_values["HF_DRAFT_REPO"] = wg.env("HF_DRAFT_REPO") or (
            f"{env_values['HF_USERNAME']}/bg-drafts" if env_values["HF_USERNAME"] else "")
        uploader = wg.BatchUploader(env_values=env_values, upload_every=5, workdir=workdir)
        uploader.start()
        for name, (job, wf) in rows_meta.items():
            up = up_timings.get(name)
            if not up:
                continue
            fn = Path(up["out_4k"]).name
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
                "ref_image": job["anchor"],
                "workflow_json": wf,
                "hf_draft_path": f"{job['category']}/{batch_name}/{fn}",
                "hf_perm_path": None,
                "thumb_path": f"{job['category']}/{batch_name}/{fn}",
            }
            uploader.add({"row": row, "file_4k": up["out_4k"], "file_thumb": up["out_thumb"]})
        uploader.finish()
        print(f"[upload] done={uploader.done_count} fail={uploader.failed_count}", flush=True)


if __name__ == "__main__":
    main()
