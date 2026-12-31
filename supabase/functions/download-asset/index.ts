// download-asset — server perantara download gambar 4K dari Hugging Face.
//
// Alur: request dari web BGbank (GitHub Pages) -> function ini memeriksa
// login Supabase user -> mengambil path file dari tabel assets ->
// mengunduh file asli dari dataset HF private memakai HF_TOKEN yang
// hanya hidup sebagai secret server -> meneruskan stream file ke browser.
//
// HF_TOKEN tidak pernah dikirim ke browser dan tidak ada di kode frontend.
// Secret yang dibutuhkan (Supabase Dashboard -> Edge Functions -> Secrets):
//   HF_TOKEN      token HF (repo private bg-drafts / bg-assets)
//   HF_USERNAME   pemilik repo HF
// Opsional: HF_DRAFT_REPO / HF_ASSETS_REPO untuk override nama repo.

import { createClient } from "jsr:@supabase/supabase-js@2";

const corsHeaders: Record<string, string> = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, OPTIONS",
  "Access-Control-Allow-Headers": "authorization, apikey, content-type",
  "Access-Control-Expose-Headers": "Content-Disposition, Content-Length",
};

function jsonResponse(status: number, body: Record<string, string>): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { ...corsHeaders, "Content-Type": "application/json" },
  });
}

Deno.serve(async (req: Request): Promise<Response> => {
  if (req.method === "OPTIONS") {
    return new Response(null, { status: 204, headers: corsHeaders });
  }
  if (req.method !== "GET") {
    return jsonResponse(405, { error: "method_not_allowed" });
  }

  try {
    const authHeader = req.headers.get("Authorization") ?? "";
    const token = authHeader.replace(/^Bearer\s+/i, "").trim();
    if (!token) {
      return jsonResponse(401, { error: "unauthorized" });
    }

    const supabaseUrl = Deno.env.get("SUPABASE_URL") ?? "";
    const anonKey = Deno.env.get("SUPABASE_ANON_KEY") ?? "";
    if (!supabaseUrl || !anonKey) {
      return jsonResponse(500, { error: "server_not_configured" });
    }

    // Periksa login user (token dari sesi web). Anon key saja akan gagal di sini.
    const userClient = createClient(supabaseUrl, anonKey, {
      global: { headers: { Authorization: authHeader } },
      auth: { persistSession: false },
    });
    const { data: userData, error: userError } = await userClient.auth.getUser(token);
    if (userError || !userData?.user) {
      return jsonResponse(401, { error: "unauthorized" });
    }

    const id = new URL(req.url).searchParams.get("id") ?? "";
    if (!/^[0-9a-f]{8}-[0-9a-f-]{27,}$/i.test(id)) {
      return jsonResponse(400, { error: "invalid_id" });
    }

    const { data: asset, error: assetError } = await userClient
      .from("assets")
      .select("id,status,hf_draft_path,hf_perm_path")
      .eq("id", id)
      .maybeSingle();
    if (assetError || !asset) {
      return jsonResponse(404, { error: "not_found" });
    }

    const hfToken = Deno.env.get("HF_TOKEN") ?? "";
    const hfUsername = Deno.env.get("HF_USERNAME") ?? "";
    const draftRepo = Deno.env.get("HF_DRAFT_REPO") || (hfUsername ? `${hfUsername}/bg-drafts` : "");
    const assetsRepo = Deno.env.get("HF_ASSETS_REPO") || (hfUsername ? `${hfUsername}/bg-assets` : "");
    if (!hfToken || !draftRepo || !assetsRepo) {
      return jsonResponse(500, { error: "server_not_configured" });
    }

    const usePermanent = asset.status === "promoted" && !!asset.hf_perm_path;
    const repo = usePermanent ? assetsRepo : draftRepo;
    const path = usePermanent ? asset.hf_perm_path : asset.hf_draft_path;
    if (!path) {
      return jsonResponse(404, { error: "not_found" });
    }

    const encodedPath = path.split("/").map(encodeURIComponent).join("/");
    const hfUrl = `https://huggingface.co/datasets/${repo}/resolve/main/${encodedPath}`;
    const hfRes = await fetch(hfUrl, {
      headers: { Authorization: `Bearer ${hfToken}` },
      redirect: "follow",
    });
    if (!hfRes.ok || !hfRes.body) {
      console.error(`download-asset: HF upstream status ${hfRes.status} for asset ${id}`);
      return jsonResponse(502, { error: "upstream_error" });
    }

    const filename = path.split("/").pop()?.replace(/"/g, "") || "bg.webp";
    const headers: Record<string, string> = {
      ...corsHeaders,
      "Content-Type": hfRes.headers.get("Content-Type") || "image/webp",
      "Content-Disposition": `attachment; filename="${filename}"`,
    };
    const length = hfRes.headers.get("Content-Length");
    if (length) headers["Content-Length"] = length;

    return new Response(hfRes.body, { status: 200, headers });
  } catch (err) {
    console.error("download-asset error:", err);
    return jsonResponse(500, { error: "internal_error" });
  }
});
