#!/usr/bin/env python3
"""
sample_mass.py — generate massal dari SEMUA anchor REFERENSI.

Setiap gambar referensi menjadi 3 variasi (rotasi posisi pintu, warna
dinding, fitur, dan waktu pagi/siang/sore) dengan kaidah final dari
LESSONS.md §2/§8:
  - style MENGIKUTI referensi (tanpa kata style di prompt)
  - front-facing, tanpa pagar, tepat satu pintu 1-daun tidak terhalang
  - kamar TANPA jendela; pintu kamar jelas berbeda dari lemari
    (pintu krem terang vs lemari cokelat tua, berjauhan)
  - ruang tamu: sofa MENGHADAP kamera (bukan menyamping/membelakangi),
    TV di foreground membelakangi kamera, layar menghadap sofa
  - perumahan framing lebar lega
  - panorama (aspek >= 2.4): strip kontinu anchor, tanpa tiling

QC metrik (sample_batch4.qc_check) per gambar, maks 2 percobaan:
  lolos -> status 'draft' (tab Layak)
  gagal metrik setelah retry -> tetap di-upload dengan status 'ragu'
  (tab Meragukan) dan alasan QC ditempel di akhir prompt.
Penilaian visual akhir oleh agent memindahkan yang tidak layak ke
'ragu' lewat update status (notes tidak disentuh).
"""
import argparse
import json
import sys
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
from sample_batch3 import pano_postprocess  # noqa: E402
from sample_batch4 import (  # noqa: E402
    DOOR_RULE, FRONT_RULES, ROOM_RULES, STYLE_FOLLOW,
    build_flux01_workflow, qc_check,
)
from sample_refs_flux import FluxClient, build_flux_workflow  # noqa: E402
from setup_kontext import server_alive, start_server  # noqa: E402

TIMES = [
    ("pagi", "soft fresh morning light, bright and airy daytime"),
    ("siang", "bright tropical midday daylight, vivid natural colors"),
    ("sore", "warm golden afternoon sunlight, still bright daytime"),
]
DOOR_POS = ["left", "center", "right"]
WALL_COLORS = ["dusty blue-grey", "warm cream", "sage green",
               "pale yellow", "soft teal", "white"]
FEATURES = [
    "a small porch with two pillars on the opposite side of the door",
    "wooden window shutters and terracotta roof tiles",
    "a stone-clad lower wall section and garden plants at the far edges only",
    "a flat tiled roof accent and a manicured small lawn",
]


def infer_category(name):
    u = name.upper()
    if "KAMAR" in u:
        return "kamar"
    if "RUANG_TAMU" in u:
        return "ruang_tamu"
    if "TERAS" in u:
        return "teras_depan"
    if "RUKO" in u:
        return "ruko"
    if "JALAN" in u or "BARRU" in u or "AGEN" in u or "PROP" in u:
        return "jalan"
    return "kampung"


def build_prompt(category, kind, variant_idx, time_label, time_desc):
    door_pos = DOOR_POS[variant_idx % 3]
    if kind == "pano":
        return (
            f"{STYLE_FOLLOW}Keep this long horizontal road panorama's "
            f"continuous strip layout: one level horizon, road running "
            f"across the entire width, houses and trees in a steady rhythm, "
            f"everything sharp and consistent from left edge to right edge. "
            f"Restyle only the lighting and colors to {time_desc}. No "
            f"people, no vehicles, no readable text, no watermarks."
        )
    if category == "kamar":
        bed_side = "right" if variant_idx % 2 == 0 else "left"
        door_side = "left" if bed_side == "right" else "right"
        return (
            f"{STYLE_FOLLOW}Create a NEW bedroom arrangement: single bed "
            f"on the {bed_side} side, the single bedroom door on the "
            f"{door_side} background wall painted CREAM-WHITE, clearly "
            f"distinct from the dark-brown wooden wardrobe placed far "
            f"from the door on the opposite side (door taller, visible "
            f"handle and frame, never blending with the wardrobe), plain "
            f"walls — NO window at all (windowless room; the door leads "
            f"to an inner room, not outside). {time_desc}. {ROOM_RULES} "
            f"{DOOR_RULE} No people, no text, no watermarks."
        )
    if category == "ruang_tamu":
        sofa_colors = ["beige fabric", "sage-green fabric", "warm terracotta fabric"]
        sofa_color = sofa_colors[variant_idx % 3]
        door_side = "left" if variant_idx % 2 == 0 else "right"
        return (
            f"{STYLE_FOLLOW}Create a NEW living room arrangement: a "
            f"{sofa_color} sofa in the middle ground FACING THE CAMERA "
            f"(front of the sofa fully visible — never a side view, never "
            f"the back of the sofa), a television in the near foreground "
            f"at the bottom edge with its BACK toward the camera, its "
            f"screen facing the sofa; the single wooden door fully "
            f"visible on the {door_side} side of the far wall; a small "
            f"bookshelf or framed picture on the far wall. {time_desc}. "
            f"{ROOM_RULES} {DOOR_RULE} No people, no text, no watermarks."
        )
    # Eksterior umum
    wall = WALL_COLORS[(variant_idx * 2) % len(WALL_COLORS)]
    feature = FEATURES[variant_idx % len(FEATURES)]
    wide = (" Wide spacious framing with generous empty sky and yard "
            "around the house — not a tight crop." if category == "perumahan" else "")
    return (
        f"{STYLE_FOLLOW}Create a NEW arrangement with different object "
        f"placement: an Indonesian house front with {feature}, its "
        f"single wooden door on the {door_pos} side, {wall} painted wall, "
        f"potted plants only beside the door (never in front of it). "
        f"{time_desc}.{wide} {FRONT_RULES} {DOOR_RULE} "
        f"No people, no characters, no readable text, no watermarks."
    )


def parse_args():
    ap = argparse.ArgumentParser(description="Mass generate dari semua REFERENSI (3 variasi/anchor).")
    ap.add_argument("--refs-dir", default="/content/BGbank/REFERENSI")
    ap.add_argument("--comfy-dir", default="/content/ComfyUI")
    ap.add_argument("--comfy-url", default="")
    ap.add_argument("--workdir", default="/content/bgbank_mass_work")
    ap.add_argument("--batch-name", default="")
    ap.add_argument("--seed-start", type=int, default=3132026)
    ap.add_argument("--variants", type=int, default=3)
    ap.add_argument("--no-upload", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    return ap.parse_known_args()[0]


def main():
    args = parse_args()
    refs_dir = Path(args.refs_dir)
    batch_name = wg.slugify(
        args.batch_name or "mass_" + datetime.now().strftime("%Y%m%d_%H%M%S"))
    comfy_url = args.comfy_url or wg.env("COMFYUI_URL", "http://127.0.0.1:8188")

    from PIL import Image
    anchors = []
    if refs_dir.is_dir():
        for p in sorted(refs_dir.iterdir()):
            if p.is_file() and p.suffix.lower() in {".jpg", ".jpeg", ".png"}:
                try:
                    with Image.open(p) as im:
                        w, h = im.size
                except Exception:
                    continue
                kind = "pano" if w / max(1, h) >= 2.4 else "normal"
                anchors.append({"path": p, "name": p.name, "kind": kind,
                                "category": "jalan_panjang" if kind == "pano"
                                else infer_category(p.name)})

    planned = []
    n = 0
    for ai, anchor in enumerate(anchors):
        for v in range(args.variants):
            time_label, time_desc = TIMES[v % len(TIMES)]
            seed = args.seed_start + n * 101
            prompt = build_prompt(anchor["category"], anchor["kind"], v,
                                  time_label, time_desc)
            planned.append({
                "anchor_idx": ai, "anchor": anchor["name"], "kind": anchor["kind"],
                "category": anchor["category"], "variant": time_label,
                "seed": seed, "prompt": prompt,
                "output": f"{batch_name}_{ai:02d}_{anchor['category']}_{time_label}_{seed}.webp",
            })
            n += 1

    def make_workflow(job, seed):
        if job["kind"] == "pano":
            return build_flux_workflow(
                prompt=job["prompt"], ref_image_name=job["anchor"], seed=seed,
                megapixels=2.0, filename_prefix=batch_name)
        return build_flux01_workflow(
            prompt=job["prompt"], ref_image_name=job["anchor"], seed=seed,
            filename_prefix=batch_name)

    for job in planned:
        job["workflow"] = make_workflow(job, job["seed"])

    if args.dry_run:
        from collections import Counter
        print(json.dumps({
            "dry_run": True, "batch_name": batch_name, "total_jobs": len(planned),
            "anchors": len(anchors),
            "by_category": dict(Counter(j["category"] for j in planned)),
            "by_kind": dict(Counter(j["kind"] for j in planned)),
            "sample_prompts": [j["prompt"][:200] for j in planned[:2]],
        }, ensure_ascii=False, indent=2))
        return

    wg.load_env_file()
    workdir = Path(args.workdir)
    (workdir / "4k").mkdir(parents=True, exist_ok=True)
    (workdir / "thumbs").mkdir(parents=True, exist_ok=True)

    env_values = {
        "HF_TOKEN": wg.env("HF_TOKEN"),
        "HF_USERNAME": wg.env("HF_USERNAME"),
        "SUPABASE_URL": wg.env("SUPABASE_URL"),
        "SUPABASE_SERVICE_ROLE_KEY": wg.env("SUPABASE_SERVICE_ROLE_KEY"),
        "SUPABASE_THUMB_BUCKET": wg.env("SUPABASE_THUMB_BUCKET", "thumbnails"),
    }
    env_values["HF_DRAFT_REPO"] = wg.env("HF_DRAFT_REPO") or (
        f"{env_values['HF_USERNAME']}/bg-drafts" if env_values["HF_USERNAME"] else "")

    if not server_alive(comfy_url):
        print("[server] ComfyUI belum aktif — menjalankan...", flush=True)
        start_server(Path(args.comfy_dir), comfy_url)
    comfy = FluxClient(comfy_url)
    if not comfy.is_alive():
        raise SystemExit("ERROR: ComfyUI tidak menjawab.")

    uploader = None
    if not args.no_upload:
        missing = [k for k in ("HF_TOKEN", "HF_USERNAME", "SUPABASE_URL",
                               "SUPABASE_SERVICE_ROLE_KEY") if not env_values.get(k)]
        if missing:
            raise SystemExit("ERROR: env belum lengkap: " + ", ".join(missing))
        uploader = wg.BatchUploader(env_values=env_values, upload_every=5, workdir=workdir)
        uploader.start()

    print(f"[start] batch={batch_name} jobs={len(planned)} anchors={len(anchors)}", flush=True)
    ok = ragu = failed = 0
    uploaded_cache = {}
    for idx, job in enumerate(planned):
        ref_path = refs_dir / job["anchor"]
        png_bytes = None
        qc_ok = False
        qc_reasons = []
        workflow_used = job["workflow"]
        for attempt in range(2):
            wf = job["workflow"] if attempt == 0 else make_workflow(job, job["seed"] + 999983)
            workflow_used = wf
            try:
                if job["anchor"] not in uploaded_cache:
                    uploaded_cache[job["anchor"]] = comfy.upload_ref_image(ref_path)
                wf["20"]["inputs"]["image"] = uploaded_cache[job["anchor"]]
                prompt_id = comfy.queue(wf)
                png_bytes = comfy.wait_and_download(prompt_id)
            except Exception as exc:
                png_bytes = None
                print(f"[{idx+1}/{len(planned)}] GAGAL attempt{attempt+1} {job['output']}: {exc}", flush=True)
                break
            qc_ok, metrics, qc_reasons = qc_check(png_bytes, job["kind"])
            print(f"[{idx+1}/{len(planned)}] QC a{attempt+1} pass={qc_ok} "
                  f"mean={metrics['mean']} lap={metrics['lap_var']} {qc_reasons}", flush=True)
            if qc_ok:
                break
            with open(workdir / "qc_failed.jsonl", "a", encoding="utf-8") as fh:
                fh.write(json.dumps({"output": job["output"], "attempt": attempt + 1,
                                     "metrics": metrics, "reasons": qc_reasons},
                                    ensure_ascii=False) + "\n")
        if png_bytes is None:
            failed += 1
            continue
        file_4k = workdir / "4k" / job["output"]
        file_thumb = workdir / "thumbs" / job["output"]
        if job["kind"] == "pano":
            pano_postprocess(png_bytes, file_4k, file_thumb, target_w=3840)
        else:
            wg.postprocess(png_bytes, file_4k, file_thumb)
        status = "draft" if qc_ok else "ragu"
        if qc_ok:
            ok += 1
        else:
            ragu += 1
        print(f"[{idx+1}/{len(planned)}] OK[{status}] {job['output']}", flush=True)
        if uploader is not None:
            prompt_text = job["prompt"] if qc_ok else (
                job["prompt"] + f" [QC metrik gagal: {'; '.join(qc_reasons)}]")
            row = {
                "batch_name": batch_name,
                "category": job["category"],
                "status": status,
                "rating": None,
                "notes": None,
                "prompt": prompt_text,
                "negative_prompt": None,
                "seed": job["seed"],
                "model_name": "flux-2-klein-4b-Q8_0.gguf",
                "ref_image": job["anchor"],
                "workflow_json": workflow_used,
                "hf_draft_path": f"{job['category']}/{batch_name}/{job['output']}",
                "hf_perm_path": None,
                "thumb_path": f"{job['category']}/{batch_name}/{job['output']}",
            }
            uploader.add({"row": row, "file_4k": str(file_4k),
                          "file_thumb": str(file_thumb)})

    if uploader is not None:
        print("[upload] menunggu background uploader selesai…", flush=True)
        uploader.finish()
    print(f"[selesai] batch={batch_name} layak={ok} meragukan={ragu} gagal={failed}" +
          (f" terupload={uploader.done_count} gagal_upload={uploader.failed_count}"
           if uploader else " (no-upload)"), flush=True)


if __name__ == "__main__":
    main()
