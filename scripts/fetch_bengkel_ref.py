import json
import time
import urllib.request
from pathlib import Path

HDR = {"User-Agent": "BGbank-realref-research/1.0 (personal project)"}
OUT = Path(r"F:\COLAB_GOOGLE\BGbank\colab_worker\output\real_refs\candidates2\bengkel_motor_1.jpg")
found = []
for q in ["bengkel motor", "motorcycle repair shop Indonesia", "tambal ban"]:
    time.sleep(4)
    url = ("https://api.openverse.org/v1/images/?q=" + urllib.request.quote(q)
           + "&page_size=15&fields=url,title,foreign_landing_url,width,height")
    try:
        req = urllib.request.Request(url, headers=HDR)
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.load(r)
    except Exception as e:
        print(q, "ERR", e)
        continue
    for res in data.get("results") or []:
        u = res.get("url") or ""
        w, h = res.get("width") or 0, res.get("height") or 0
        if u.lower().endswith((".jpg", ".jpeg")) and w >= 900 and h >= 400 and 1.15 <= w / h <= 2.4:
            found.append((res.get("title"), u, res.get("foreign_landing_url")))
            print("CAND", q, "|", res.get("title"), "|", u[:110])
    if found:
        break
if found:
    t, u, land = found[0]
    time.sleep(3)
    req = urllib.request.Request(u, headers=HDR)
    with urllib.request.urlopen(req, timeout=40) as r:
        OUT.write_bytes(r.read())
    print("SAVED", OUT, "| title:", t, "| landing:", land)
else:
    print("NIHIL bengkel juga di Openverse retry")
