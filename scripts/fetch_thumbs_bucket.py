import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, r"F:\COLAB_GOOGLE\BGbank\scripts")
from common import Env  # noqa: E402

batch = sys.argv[1]
outdir = Path(sys.argv[2])
outdir.mkdir(parents=True, exist_ok=True)
env = Env()
env.require("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY")
url = env.supabase_url
key = env.supabase_service_key
bucket = env.thumb_bucket
sb = env.supabase()
rows = sb.select("assets", {"select": "thumb_path,hf_draft_path",
                            "batch_name": f"eq.{batch}", "limit": 300})
print(batch, "rows:", len(rows))
ok = fail = 0
for r in rows:
    tp = r["thumb_path"] or r["hf_draft_path"]
    dest = outdir / Path(tp).name
    req = urllib.request.Request(
        f"{url}/storage/v1/object/{bucket}/{tp}",
        headers={"apikey": key, "Authorization": f"Bearer {key}"})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            dest.write_bytes(resp.read())
        ok += 1
    except Exception as e:
        fail += 1
        print("GAGAL", tp, e)
print(f"ok={ok} fail={fail} -> {outdir}")
