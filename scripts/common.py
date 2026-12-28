"""
Helper bersama untuk scripts/ BGbank.

- Membaca .env di root repo (BGbank/.env) atau dari environment variable.
- Mengakses Supabase lewat REST API (service_role / anon sesuai kebutuhan).
- Mengakses Hugging Face lewat huggingface_hub.

Import requests & huggingface_hub dilakukan lazy di dalam fungsi agar
mode --dry-run tetap bisa jalan tanpa dependensi terpasang.
"""
import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ENV_PATH = REPO_ROOT / ".env"


def load_env(env_path=None):
    """Baca KEY=VALUE dari file .env (tanpa dependensi dotenv).

    Nilai yang sudah ada di environment proses TIDAK ditimpa,
    supaya secret dari Colab/GitHub Actions tetap menang.
    Mengembalikan dict berisi semua nilai .env yang terbaca.
    """
    path = Path(env_path) if env_path else DEFAULT_ENV_PATH
    values = {}
    if path.is_file():
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("export "):
                line = line[len("export "):].lstrip()
            if "=" not in line:
                continue
            key, _, val = line.partition("=")
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            values[key] = val
            os.environ.setdefault(key, val)
    # environment proses selalu masuk perhitungan
    for key, val in values.items():
        os.environ.setdefault(key, val)
    return values


class Env:
    """Akses terpusat ke konfigurasi dari .env / environment."""

    def __init__(self, env_path=None):
        load_env(env_path)
        self.hf_token = os.environ.get("HF_TOKEN", "")
        self.hf_username = os.environ.get("HF_USERNAME", "")
        self.supabase_url = os.environ.get("SUPABASE_URL", "").rstrip("/")
        self.supabase_anon_key = os.environ.get("SUPABASE_ANON_KEY", "")
        self.supabase_service_key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
        self.thumb_bucket = os.environ.get("SUPABASE_THUMB_BUCKET", "thumbnails")

    # -- repo HF dengan default dari PRD ---------------------------------
    @property
    def hf_refs_repo(self):
        return os.environ.get("HF_REFS_REPO") or f"{self.hf_username}/bg-refs"

    @property
    def hf_draft_repo(self):
        return os.environ.get("HF_DRAFT_REPO") or f"{self.hf_username}/bg-drafts"

    @property
    def hf_assets_repo(self):
        return os.environ.get("HF_ASSETS_REPO") or f"{self.hf_username}/bg-assets"

    # -- validasi ----------------------------------------------------------
    def missing(self, *names):
        """Daftar nama env yang kosong (untuk pesan error yang jelas)."""
        out = []
        for name in names:
            val = getattr(self, _ATTR_FOR_ENV[name], "") if name in _ATTR_FOR_ENV else os.environ.get(name, "")
            if not val:
                out.append(name)
        return out

    def require(self, *names):
        miss = self.missing(*names)
        if miss:
            raise SystemExit(
                "ERROR: env belum diisi: " + ", ".join(miss) + "\n"
                f"Salin {REPO_ROOT / '.env.example'} menjadi .env lalu isi nilainya.\n"
                "(Di Colab, env boleh dari Colab Secrets / environment variable.)"
            )

    # -- klien -------------------------------------------------------------
    def supabase(self):
        """Klien REST Supabase admin (service_role). Hanya untuk backend."""
        self.require("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY")
        return SupabaseRest(self.supabase_url, self.supabase_service_key)

    def hf_api(self):
        from huggingface_hub import HfApi

        self.require("HF_TOKEN", "HF_USERNAME")
        return HfApi(token=self.hf_token)


_ATTR_FOR_ENV = {
    "HF_TOKEN": "hf_token",
    "HF_USERNAME": "hf_username",
    "SUPABASE_URL": "supabase_url",
    "SUPABASE_ANON_KEY": "supabase_anon_key",
    "SUPABASE_SERVICE_ROLE_KEY": "supabase_service_key",
}


class SupabaseRest:
    """Klien REST minimal untuk PostgREST + Storage (service_role)."""

    def __init__(self, base_url, service_key):
        self.base_url = base_url.rstrip("/")
        self.service_key = service_key

    def _session(self):
        import requests

        s = requests.Session()
        s.headers.update({
            "apikey": self.service_key,
            "Authorization": f"Bearer {self.service_key}",
            "Content-Type": "application/json",
        })
        return s

    # -- PostgREST ---------------------------------------------------------
    def select(self, table, query):
        """GET /rest/v1/<table>?<query> → list[dict]. query = dict param."""
        s = self._session()
        r = s.get(f"{self.base_url}/rest/v1/{table}", params=query, timeout=60)
        r.raise_for_status()
        return r.json()

    def count(self, table, query=None):
        """Hitung baris secara exact (Prefer: count=exact via HEAD-like GET)."""
        s = self._session()
        params = dict(query or {})
        params["select"] = "id"
        r = s.head(
            f"{self.base_url}/rest/v1/{table}",
            params=params,
            headers={"Prefer": "count=exact"},
            timeout=60,
        )
        r.raise_for_status()
        content_range = r.headers.get("content-range", "")
        # format: "0-0/123"
        try:
            return int(content_range.split("/")[-1])
        except (ValueError, IndexError):
            return 0

    @staticmethod
    def _json_or_none(resp):
        # PostgREST/gateway kadang membalas body kosong untuk 2xx —
        # jangan crash hanya karena parsing respons.
        text = resp.text.strip()
        if not text:
            return None
        try:
            return resp.json()
        except Exception:
            return None

    def insert(self, table, row):
        s = self._session()
        r = s.post(f"{self.base_url}/rest/v1/{table}", json=row, timeout=60)
        r.raise_for_status()
        data = self._json_or_none(r)
        return data[0] if isinstance(data, list) and data else data

    def update(self, table, row_id, patch):
        s = self._session()
        r = s.patch(
            f"{self.base_url}/rest/v1/{table}",
            params={"id": f"eq.{row_id}"},
            json=patch,
            timeout=60,
        )
        r.raise_for_status()
        data = self._json_or_none(r)
        return data[0] if isinstance(data, list) and data else data

    def delete_where(self, table, query):
        s = self._session()
        r = s.delete(f"{self.base_url}/rest/v1/{table}", params=query, timeout=60)
        r.raise_for_status()

    # -- Storage -----------------------------------------------------------
    def storage_upload(self, bucket, path, data_bytes, content_type="image/webp"):
        """Upload objek ke bucket (upsert). path contoh: kampung/batch_01/x.webp"""
        s = self._session()
        s.headers.update({"x-upsert": "true"})
        url = f"{self.base_url}/storage/v1/object/{bucket}/{path}"
        r = s.post(url, data=data_bytes, headers={"Content-Type": content_type}, timeout=120)
        r.raise_for_status()
        return r.json()

    def storage_remove(self, bucket, paths):
        """Hapus daftar objek dari bucket. paths = list[str]."""
        if not paths:
            return
        s = self._session()
        r = s.delete(
            f"{self.base_url}/storage/v1/object/{bucket}",
            json={"prefixes": list(paths)},
            timeout=120,
        )
        r.raise_for_status()
