/*
 * BGbank — Web Kurasi (GitHub Pages, tanpa proses build)
 *
 * Fitur:
 *  - Login Supabase Auth (email/password, 1 akun admin)
 *  - Dashboard jumlah draft/approved/rejected/promoted
 *  - Filter bertingkat jenis (BG panjang/normal/prop) -> tema -> sub-tag
 *    (sub-tag hanya ditampilkan bila isinya > 5) + kategori/batch/status,
 *    pencarian teks server-side, grid pagination 24/halaman
 *  - Download gambar 4K asli lewat Edge Function `download-asset`
 *    (HF tetap private; token hanya di server)
 *  - Thumbnail dibaca dari bucket privat `thumbnails` via signed URL
 *  - Modal detail + kurasi cepat:
 *      A = approve, R = reject, 1-5 = rating, ←/→ = navigasi, Esc = tutup
 *      Notes auto-save (debounce + saat pindah/tutup gambar)
 *
 * KEAMANAN: file ini hanya memakai anon key (publik, dilindungi RLS).
 * service_role key TIDAK PERNAH boleh ada di frontend.
 */
(function () {
  "use strict";

  var PAGE_SIZE = 24;
  var SIGNED_URL_TTL_SECONDS = 3600; // 1 jam, cukup untuk satu sesi kurasi

  var config = window.BGBANK_CONFIG || {};
  var supabaseUrl = config.SUPABASE_URL || "";
  var anonKey = config.SUPABASE_ANON_KEY || "";
  var configIsPlaceholder =
    !supabaseUrl || supabaseUrl.indexOf("ISI-") !== -1 ||
    !anonKey || anonKey.indexOf("ISI_") !== -1;

  var $ = function (id) { return document.getElementById(id); };

  // ---------- state ----------
  var state = {
    user: null,
    page: 1,
    total: 0,
    items: [],          // baris halaman aktif: {row, signedUrl}
    modalIndex: -1,     // index di `items`, -1 = modal tertutup
    notesTimer: null,
    notesDirty: false,
    taxonomyRows: null, // cache baris ringan untuk hitungan filter bertingkat
    searchTimer: null,
    downloadingId: null,
    pending: {},        // filter dari URL hash, diterapkan setelah opsi dimuat
  };

  var client = null;
  if (!configIsPlaceholder && window.supabase) {
    client = window.supabase.createClient(supabaseUrl, anonKey);
  } else {
    $("setup-warning").classList.remove("hidden");
    $("view-login").classList.remove("hidden");
    $("login-email").disabled = true;
    $("login-password").disabled = true;
    return;
  }

  // Filter awal dari URL hash (kind/status/pencarian langsung; tema/sub-tag/
  // kategori/batch diterapkan setelah opsi dimuat oleh applyPendingFilters).
  state.pending = parseHash();
  if (["pano", "normal", "prop"].indexOf(state.pending.kind) !== -1) {
    $("filter-kind").value = state.pending.kind;
  }
  if (["", "draft", "ragu", "approved", "rejected", "promoted"].indexOf(state.pending.status || "") !== -1
      && state.pending.status) {
    $("filter-status").value = state.pending.status;
  }
  if (state.pending.q) $("filter-search").value = state.pending.q;

  // ---------- util tampilan ----------
  function setHidden(el, hidden) { el.classList.toggle("hidden", hidden); }

  function showError(el, message) {
    if (!message) { setHidden(el, true); el.textContent = ""; return; }
    el.textContent = message;
    setHidden(el, false);
  }

  function escapeHtml(text) {
    return String(text == null ? "" : text)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  function fileNameOf(path) {
    if (!path) return "";
    var parts = String(path).split("/");
    return parts[parts.length - 1];
  }

  function starsHtml(rating) {
    var out = "";
    for (var i = 1; i <= 5; i++) {
      out += i <= (rating || 0)
        ? '<span>★</span>'
        : '<span class="off">★</span>';
    }
    return out;
  }

  function formatDate(iso) {
    if (!iso) return "–";
    var d = new Date(iso);
    return isNaN(d.getTime()) ? iso : d.toLocaleString("id-ID");
  }

  var KIND_LABELS = { pano: "BG Panjang", normal: "BG Normal", prop: "Prop" };

  function humanize(slug) {
    if (!slug) return "";
    var text = String(slug).replace(/_/g, " ").trim();
    return text ? text.charAt(0).toUpperCase() + text.slice(1) : text;
  }

  function derivedKind(row) {
    if (row && (row.kind === "pano" || row.kind === "normal" || row.kind === "prop")) {
      return row.kind;
    }
    var c = String((row && row.category) || "").toLowerCase();
    if (c === "jalan_panjang" || c.indexOf("pano") === 0) return "pano";
    if (c.indexOf("prop") === 0) return "prop";
    return "normal";
  }

  function sizeLabel(row) {
    return row && row.width && row.height ? row.width + "×" + row.height : "";
  }

  function sanitizeSearch(text) {
    return String(text || "")
      .replace(/[%_*(),\\]/g, " ")
      .trim()
      .replace(/\s+/g, "");
  }

  function parseHash() {
    var out = {};
    try {
      var params = new URLSearchParams(String(location.hash || "").replace(/^#/, ""));
      params.forEach(function (value, key) { out[key] = value; });
    } catch (e) { /* hash lama/kosong diabaikan */ }
    return out;
  }

  function syncHash() {
    var f = currentFilters();
    var p = new URLSearchParams();
    if (f.kind) p.set("kind", f.kind);
    if (f.theme) p.set("theme", f.theme);
    if (f.subtag) p.set("subtag", f.subtag);
    if (f.category) p.set("category", f.category);
    if (f.batch) p.set("batch", f.batch);
    if (f.status && f.status !== "draft") p.set("status", f.status);
    if (f.q) p.set("q", f.q);
    var hash = p.toString();
    history.replaceState(null, "", hash ? "#" + hash : location.pathname + location.search);
  }

  // ---------- alur login ----------
  function showLoginView() {
    setHidden($("view-login"), false);
    setHidden($("view-app"), true);
    setHidden($("user-box"), true);
  }

  function showAppView() {
    setHidden($("view-login"), true);
    setHidden($("view-app"), false);
    setHidden($("user-box"), false);
    $("user-email").textContent = state.user ? state.user.email : "";
    refreshAll();
  }

  $("form-login").addEventListener("submit", function (ev) {
    ev.preventDefault();
    showError($("login-error"), "");
    client.auth
      .signInWithPassword({
        email: $("login-email").value.trim(),
        password: $("login-password").value,
      })
      .then(function (res) {
        if (res.error) {
          showError($("login-error"), "Login gagal: " + res.error.message);
        }
      });
  });

  $("btn-logout").addEventListener("click", function () {
    closeModal();
    client.auth.signOut();
  });

  client.auth.onAuthStateChange(function (_event, session) {
    state.user = session ? session.user : null;
    if (state.user) showAppView(); else showLoginView();
  });
  // tampilkan view yang benar untuk sesi yang sudah ada (refresh halaman)
  client.auth.getSession().then(function (res) {
    state.user = res.data && res.data.session ? res.data.session.user : null;
    if (state.user) showAppView(); else showLoginView();
  });

  // ---------- dashboard counts ----------
  function loadCounts() {
    var statuses = ["draft", "ragu", "approved", "rejected", "promoted"];
    return Promise.all(statuses.map(function (status) {
      return client
        .from("assets")
        .select("id", { count: "exact", head: true })
        .eq("status", status)
        .then(function (res) {
          var text = res.error ? "?" : String(res.count || 0);
          var card = $("count-" + status);
          if (card) card.textContent = text;
          var tabCount = $("tab-count-" + status);
          if (tabCount) tabCount.textContent = text;
        });
    }));
  }

  // ---------- tab Layak / Meragukan / Disetujui / Semua ----------
  function syncTabs() {
    var current = $("filter-status").value;
    document.querySelectorAll("#status-tabs .tab").forEach(function (tab) {
      tab.classList.toggle("active", tab.getAttribute("data-status") === current);
    });
  }

  document.querySelectorAll("#status-tabs .tab").forEach(function (tab) {
    tab.addEventListener("click", function () {
      $("filter-status").value = tab.getAttribute("data-status");
      syncTabs();
      state.page = 1;
      syncHash();
      loadPage();
    });
  });

  // ---------- opsi filter bertingkat (jenis -> tema -> sub-tag/kategori) ----------
  // Hitungan diambil dari baris ringan sekali query (skala saat ini ~1000 baris),
  // lalu di-cache di state.taxonomyRows; tombol Refresh memaksa ambil ulang.
  function countBy(rows, keyFn) {
    var counts = {};
    rows.forEach(function (r) {
      var key = keyFn(r);
      if (!key) return;
      counts[key] = (counts[key] || 0) + 1;
    });
    return counts;
  }

  function fillSelectCounted(selectEl, emptyLabel, entries) {
    var current = selectEl.value;
    selectEl.innerHTML = "";
    var empty = document.createElement("option");
    empty.value = "";
    empty.textContent = emptyLabel;
    selectEl.appendChild(empty);
    var valid = false;
    entries.forEach(function (entry) {
      var opt = document.createElement("option");
      opt.value = entry[0];
      opt.textContent = entry[1];
      selectEl.appendChild(opt);
      if (entry[0] === current) valid = true;
    });
    selectEl.value = valid ? current : "";
    return valid;
  }

  function setIfOption(selectEl, value) {
    if (!value) return;
    for (var i = 0; i < selectEl.options.length; i++) {
      if (selectEl.options[i].value === value) { selectEl.value = value; return; }
    }
  }

  function applyPendingFilters() {
    var p = state.pending || {};
    setIfOption($("filter-theme"), p.theme);
    setIfOption($("filter-subtag"), p.subtag);
    setIfOption($("filter-category"), p.category);
    setIfOption($("filter-batch"), p.batch);
    state.pending = {};
  }

  function smallSubtags(kind, theme) {
    var counts = countBy(state.taxonomyRows || [], function (r) {
      if (kind && derivedKind(r) !== kind) return null;
      if (theme && r.theme !== theme) return null;
      return r.subtag;
    });
    return Object.keys(counts).filter(function (s) {
      return counts[s] <= 5 && /^[a-z0-9_]+$/.test(s);
    });
  }

  function fillTaxonomyOptions(rows) {
    var kindCounts = countBy(rows, derivedKind);
    fillSelectCounted($("filter-kind"), "Semua jenis",
      ["pano", "normal", "prop"]
        .filter(function (k) { return kindCounts[k]; })
        .map(function (k) { return [k, KIND_LABELS[k] + " (" + kindCounts[k] + ")"]; }));

    var kind = $("filter-kind").value;
    var inKind = rows.filter(function (r) { return !kind || derivedKind(r) === kind; });
    var themeCounts = countBy(inKind, function (r) { return r.theme; });
    fillSelectCounted($("filter-theme"), "Semua tema",
      Object.keys(themeCounts).sort().map(function (t) { return [t, t + " (" + themeCounts[t] + ")"]; }));

    var theme = $("filter-theme").value;
    var inTheme = inKind.filter(function (r) { return !theme || r.theme === theme; });

    // Sub-tag hanya dimunculkan bila kelompoknya lebih dari 5 gambar;
    // sisanya digabung sebagai "Lainnya".
    var subCounts = countBy(inTheme, function (r) { return r.subtag; });
    var bigSubtags = Object.keys(subCounts).filter(function (s) { return subCounts[s] > 5; }).sort();
    var smallCount = inTheme.filter(function (r) {
      return !r.subtag || subCounts[r.subtag] <= 5;
    }).length;
    var subEntries = bigSubtags.map(function (s) {
      return [s, humanize(s) + " (" + subCounts[s] + ")"];
    });
    if (smallCount > 0) {
      subEntries.push(["__lainnya__", "Lainnya (≤5) (" + smallCount + ")"]);
    }
    fillSelectCounted($("filter-subtag"), "Semua sub-tag", subEntries);
    setHidden($("subtag-label"), bigSubtags.length === 0);

    var catCounts = countBy(inTheme, function (r) { return r.category; });
    fillSelectCounted($("filter-category"), "Semua kategori",
      Object.keys(catCounts).sort().map(function (c) {
        return [c, humanize(c) + " (" + catCounts[c] + ")"];
      }));

    var batchCounts = countBy(rows, function (r) { return r.batch_name; });
    fillSelectCounted($("filter-batch"), "Semua batch",
      Object.keys(batchCounts).sort().map(function (b) { return [b, b + " (" + batchCounts[b] + ")"]; }));
  }

  function loadTaxonomyOptions(force) {
    if (!force && state.taxonomyRows) {
      fillTaxonomyOptions(state.taxonomyRows);
      return Promise.resolve();
    }
    return client
      .from("assets")
      .select("kind,theme,subtag,category,batch_name")
      .limit(10000)
      .then(function (res) {
        if (res.error || !res.data) { state.taxonomyRows = state.taxonomyRows || []; return; }
        state.taxonomyRows = res.data;
        fillTaxonomyOptions(res.data);
      });
  }

  // ---------- grid + pagination ----------
  function currentFilters() {
    return {
      status: $("filter-status").value,
      batch: $("filter-batch").value,
      category: $("filter-category").value,
      kind: $("filter-kind").value,
      theme: $("filter-theme").value,
      subtag: $("filter-subtag").value,
      q: $("filter-search").value.trim(),
    };
  }

  function loadPage() {
    showError($("grid-error"), "");
    var f = currentFilters();
    var from = (state.page - 1) * PAGE_SIZE;
    var to = from + PAGE_SIZE - 1;

    var query = client
      .from("assets")
      .select("*", { count: "exact" })
      .order("created_at", { ascending: false })
      .range(from, to);
    if (f.status) query = query.eq("status", f.status);
    if (f.batch) query = query.eq("batch_name", f.batch);
    if (f.category) query = query.eq("category", f.category);
    if (f.kind) query = query.eq("kind", f.kind);
    if (f.theme) query = query.eq("theme", f.theme);
    if (f.subtag === "__lainnya__") {
      var small = smallSubtags(f.kind, f.theme);
      query = small.length
        ? query.or("subtag.is.null,subtag.in.(" + small.join(",") + ")")
        : query.is("subtag", null);
    } else if (f.subtag) {
      query = query.eq("subtag", f.subtag);
    }
    var searchTerm = sanitizeSearch(f.q);
    if (searchTerm) {
      query = query.or(
        "hf_draft_path.ilike.%" + searchTerm + "%,category.ilike.%" + searchTerm +
        "%,theme.ilike.%" + searchTerm + "%,subtag.ilike.%" + searchTerm +
        "%,batch_name.ilike.%" + searchTerm + "%,ref_image.ilike.%" + searchTerm + "%"
      );
    }

    return query.then(function (res) {
      if (res.error) {
        showError($("grid-error"), "Gagal memuat galeri: " + res.error.message);
        state.items = [];
        renderGrid();
        return;
      }
      state.total = res.count || 0;
      var rows = res.data || [];
      var paths = rows.map(function (r) { return r.thumb_path; }).filter(Boolean);
      if (!paths.length) {
        state.items = rows.map(function (r) { return { row: r, signedUrl: "" }; });
        renderGrid();
        return;
      }
      // Signed URL massal agar hemat request & bandwidth (bucket privat).
      return client.storage
        .from("thumbnails")
        .createSignedUrls(paths, SIGNED_URL_TTL_SECONDS)
        .then(function (signed) {
          var byPath = {};
          ((signed && signed.data) || []).forEach(function (s) {
            if (s && s.path) byPath[s.path] = s.signedUrl;
          });
          state.items = rows.map(function (r) {
            return { row: r, signedUrl: byPath[r.thumb_path] || "" };
          });
          renderGrid();
        });
    });
  }

  // Kurasi cepat langsung dari grid (tanpa buka modal). Klik tombol yang
  // sama lagi untuk mengembalikan status ke draft (undo).
  function quickSetStatus(item, status) {
    var prev = item.row.status;
    var next = prev === status ? "draft" : status;
    item.row.status = next;
    renderGrid();
    loadCounts();
    client
      .from("assets")
      .update({ status: next })
      .eq("id", item.row.id)
      .select()
      .then(function (res) {
        if (res.error) {
          item.row.status = prev;
          renderGrid();
          loadCounts();
          showError($("grid-error"), "Gagal mengubah status: " + res.error.message);
        } else if (res.data && res.data[0]) {
          item.row = res.data[0];
          renderGrid();
        }
      });
  }

  function renderGrid() {
    var grid = $("grid");
    grid.innerHTML = "";
    setHidden($("grid-empty"), state.items.length > 0);

    state.items.forEach(function (item, idx) {
      var r = item.row;
      var card = document.createElement("div");
      card.className = "card";
      card.tabIndex = 0;
      card.setAttribute("role", "button");
      card.setAttribute("aria-label", "Buka detail " + fileNameOf(r.hf_draft_path || r.thumb_path));
      var notesPreview = r.notes
        ? '<span class="card-note">“' + escapeHtml(String(r.notes).slice(0, 120)) + '”</span>'
        : "";
      var kind = derivedKind(r);
      var hasDims = !!(r.width && r.height);
      var mediaStyle = hasDims ? ' style="aspect-ratio:' + r.width + " / " + r.height + '"' : "";
      var mediaClass = hasDims ? "card-media" : "card-media is-auto";
      var subParts = [r.theme || "", r.subtag ? humanize(r.subtag) : "", r.time_of_day || "", sizeLabel(r)]
        .filter(Boolean);
      var subLine = subParts.length
        ? '<span class="card-sub">' + escapeHtml(subParts.join(" · ")) + "</span>"
        : "";
      card.className = "card" + (kind === "pano" ? " is-pano" : "") + (kind === "prop" ? " is-prop" : "");
      card.innerHTML =
        '<span class="' + mediaClass + '"' + mediaStyle + ">" +
          (item.signedUrl
            ? '<img loading="lazy" alt="" src="' + escapeHtml(item.signedUrl) + '">'
            : '<img alt="thumbnail tidak tersedia">') +
          '<button type="button" class="card-download-btn quick-download" title="Download gambar 4K" aria-label="Download gambar 4K">⬇</button>' +
        "</span>" +
        '<span class="card-body">' +
          '<span class="card-row">' +
            '<span class="badge" data-status="' + escapeHtml(r.status) + '">' + escapeHtml(r.status) + "</span>" +
            '<span class="badge-kind" data-kind="' + kind + '">' + escapeHtml(KIND_LABELS[kind]) + "</span>" +
            '<span class="stars">' + starsHtml(r.rating) + "</span>" +
          "</span>" +
          '<span class="card-name">' + escapeHtml(humanize(r.category)) + " · " + escapeHtml(fileNameOf(r.hf_draft_path || r.thumb_path)) + "</span>" +
          subLine +
          '<span class="card-name">' + escapeHtml(r.batch_name || "") + "</span>" +
          notesPreview +
          '<span class="card-actions">' +
            '<button type="button" class="btn btn-danger btn-sm quick-reject' +
              (r.status === "rejected" ? " is-active-reject" : "") + '">Reject</button>' +
            '<button type="button" class="btn btn-sm quick-ragu' +
              (r.status === "ragu" ? " is-active-ragu" : "") + '">Ragu</button>' +
            '<button type="button" class="btn btn-primary btn-sm quick-approve' +
              (r.status === "approved" ? " is-active-approve" : "") + '">Approve</button>' +
            '<button type="button" class="btn btn-ghost btn-sm quick-notes">' +
              (r.notes ? "Komentar ●" : "Komentar") + "</button>" +
          "</span>" +
        "</span>";
      card.addEventListener("click", function () { openModal(idx); });
      card.addEventListener("keydown", function (ev) {
        if (ev.target === card && (ev.key === "Enter" || ev.key === " ")) {
          ev.preventDefault();
          openModal(idx);
        }
      });
      card.querySelector(".quick-reject").addEventListener("click", function (ev) {
        ev.stopPropagation();
        quickSetStatus(item, "rejected");
      });
      card.querySelector(".quick-ragu").addEventListener("click", function (ev) {
        ev.stopPropagation();
        quickSetStatus(item, "ragu");
      });
      card.querySelector(".quick-approve").addEventListener("click", function (ev) {
        ev.stopPropagation();
        quickSetStatus(item, "approved");
      });
      card.querySelector(".quick-notes").addEventListener("click", function (ev) {
        ev.stopPropagation();
        openModal(idx); // openModal langsung fokus ke kotak komentar
      });
      card.querySelector(".quick-download").addEventListener("click", function (ev) {
        ev.stopPropagation();
        downloadAsset(item, ev.currentTarget);
      });
      grid.appendChild(card);
    });

    var totalPages = Math.max(1, Math.ceil(state.total / PAGE_SIZE));
    $("page-info").textContent =
      "Halaman " + state.page + " dari " + totalPages + " (" + state.total + " gambar)";
    $("grid-meta").textContent = state.items.length
      ? "Menampilkan " + state.items.length + " dari " + state.total
      : "";
    $("btn-prev-page").disabled = state.page <= 1;
    $("btn-next-page").disabled = state.page >= totalPages;
  }

  $("btn-prev-page").addEventListener("click", function () {
    if (state.page > 1) { state.page -= 1; loadPage(); }
  });
  $("btn-next-page").addEventListener("click", function () {
    var totalPages = Math.max(1, Math.ceil(state.total / PAGE_SIZE));
    if (state.page < totalPages) { state.page += 1; loadPage(); }
  });

  ["filter-status", "filter-batch", "filter-category", "filter-subtag"].forEach(function (id) {
    $(id).addEventListener("change", function () {
      syncTabs();
      state.page = 1;
      syncHash();
      loadPage();
    });
  });

  // Jenis/tema mengubah konteks opsi di bawahnya, jadi hitung ulang dulu.
  ["filter-kind", "filter-theme"].forEach(function (id) {
    $(id).addEventListener("change", function () {
      state.page = 1;
      loadTaxonomyOptions(false).then(function () {
        syncHash();
        loadPage();
      });
    });
  });

  $("filter-search").addEventListener("input", function () {
    if (state.searchTimer) clearTimeout(state.searchTimer);
    state.searchTimer = setTimeout(function () {
      state.page = 1;
      syncHash();
      loadPage();
    }, 400);
  });

  $("btn-refresh").addEventListener("click", function () { refreshAll(true); });

  function refreshAll(forceTaxonomy) {
    return loadTaxonomyOptions(!!forceTaxonomy)
      .then(function () {
        applyPendingFilters();
        return loadTaxonomyOptions(false);
      })
      .then(function () {
        return Promise.all([loadCounts(), loadPage()]);
      });
  }

  // ---------- download gambar 4K lewat Edge Function ----------
  function downloadErrorText(status, code) {
    if (code === "unauthorized") return "Sesi login habis, silakan login ulang lalu coba lagi.";
    if (code === "not_found") return "File gambar tidak ditemukan di gudang.";
    if (code === "upstream_error") return "Gudang HF sedang tidak bisa diakses, coba lagi sebentar.";
    if (code === "server_not_configured") return "Server download belum dikonfigurasi di Supabase.";
    return "Gagal download (HTTP " + (status || "?") + ").";
  }

  function reportDownloadError(message) {
    if (state.modalIndex >= 0) showError($("modal-error"), message);
    else showError($("grid-error"), message);
  }

  function downloadAsset(item, buttonEl) {
    if (!item || !item.row || state.downloadingId === item.row.id) return;
    var row = item.row;
    state.downloadingId = row.id;
    var restoreText = buttonEl ? buttonEl.textContent : "";
    if (buttonEl) {
      buttonEl.disabled = true;
      buttonEl.textContent = buttonEl.id === "btn-download" ? "Mengunduh…" : "…";
    }
    if (state.modalIndex >= 0) $("download-state").textContent = "Mengunduh gambar 4K…";

    function done() {
      state.downloadingId = null;
      if (buttonEl) { buttonEl.disabled = false; buttonEl.textContent = restoreText; }
      if (state.modalIndex >= 0) $("download-state").textContent = "";
    }

    client.auth.getSession().then(function (res) {
      var session = res.data && res.data.session;
      if (!session || !session.access_token) {
        done();
        reportDownloadError("Sesi login habis, silakan login ulang lalu coba lagi.");
        return null;
      }
      return fetch(supabaseUrl + "/functions/v1/download-asset?id=" + encodeURIComponent(row.id), {
        headers: { Authorization: "Bearer " + session.access_token, apikey: anonKey },
      }).then(function (resp) {
        if (!resp.ok) {
          return resp.json().catch(function () { return {}; }).then(function (body) {
            throw { status: resp.status, code: body && body.error };
          });
        }
        var match = String(resp.headers.get("Content-Disposition") || "")
          .match(/filename="?([^"]+)"?/i);
        var filename = match ? match[1] : fileNameOf(row.hf_draft_path || row.thumb_path);
        return resp.blob().then(function (blob) {
          var url = URL.createObjectURL(blob);
          var a = document.createElement("a");
          a.href = url;
          a.download = filename;
          document.body.appendChild(a);
          a.click();
          a.remove();
          setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
        });
      });
    }).then(done).catch(function (err) {
      done();
      reportDownloadError(downloadErrorText(err && err.status, err && err.code));
    });
  }

  $("btn-download").addEventListener("click", function () {
    downloadAsset(currentItem(), $("btn-download"));
  });

  // ---------- modal detail & kurasi ----------
  function currentItem() {
    if (state.modalIndex < 0 || state.modalIndex >= state.items.length) return null;
    return state.items[state.modalIndex];
  }

  function openModal(index) {
    state.modalIndex = index;
    state.notesDirty = false;
    renderModal();
    setHidden($("modal"), false);
    $("m-notes").focus();
  }

  function renderModal() {
    var item = currentItem();
    if (!item) return;
    var r = item.row;
    $("modal-title").textContent = fileNameOf(r.hf_draft_path || r.thumb_path);
    $("modal-counter").textContent =
      (state.modalIndex + 1) + " / " + state.items.length + " (halaman ini)";
    $("modal-img").src = item.signedUrl || "";
    $("m-status").textContent = r.status || "–";
    $("m-kind").textContent = KIND_LABELS[derivedKind(r)] || "–";
    $("m-theme").textContent = r.theme || "–";
    $("m-category").textContent = r.category || "–";
    $("m-subtag").textContent = r.subtag ? humanize(r.subtag) : "–";
    $("m-time").textContent = r.time_of_day || "–";
    $("m-size").textContent = sizeLabel(r) || "–";
    $("download-state").textContent = "";
    $("m-batch").textContent = r.batch_name || "–";
    $("m-seed").textContent = r.seed != null ? String(r.seed) : "–";
    $("m-model").textContent = r.model_name || "–";
    $("m-ref").textContent = r.ref_image || "(T2I — tanpa referensi)";
    $("m-created").textContent = formatDate(r.created_at);
    $("m-prompt").textContent = r.prompt || "–";
    $("m-negative").textContent = r.negative_prompt || "–";
    setHidden($("m-neg-wrap"), !r.negative_prompt);
    $("m-notes").value = r.notes || "";
    setSaveState("");
    showError($("modal-error"), "");

    // tombol rating 1–5
    var wrap = $("rating-buttons");
    wrap.innerHTML = "";
    for (var n = 1; n <= 5; n++) {
      (function (value) {
        var b = document.createElement("button");
        b.type = "button";
        b.className = "rating-btn" + (r.rating === value ? " active" : "");
        b.textContent = String(value);
        b.setAttribute("aria-label", "Rating " + value);
        b.addEventListener("click", function () { setRating(value); });
        wrap.appendChild(b);
      })(n);
    }

    $("btn-approve").className = "btn btn-primary" + (r.status === "approved" ? " is-active-approve" : "");
    $("btn-reject").className = "btn btn-danger" + (r.status === "rejected" ? " is-active-reject" : "");
    $("btn-ragu").className = "btn" + (r.status === "ragu" ? " is-active-ragu" : "");
    $("btn-modal-prev").disabled = state.modalIndex <= 0;
    $("btn-modal-next").disabled = state.modalIndex >= state.items.length - 1;
  }

  function closeModal() {
    if (state.modalIndex >= 0 && state.notesDirty) {
      saveNotesNow().then(function () {
        setHidden($("modal"), true);
        state.modalIndex = -1;
      });
      return;
    }
    setHidden($("modal"), true);
    state.modalIndex = -1;
  }

  function setSaveState(text) { $("modal-save-state").textContent = text; }

  // Simpan notes saja (dipanggil debounce & sebelum navigasi/tutup).
  function saveNotesNow() {
    var item = currentItem();
    if (!item || !state.notesDirty) return Promise.resolve();
    var notes = $("m-notes").value;
    setSaveState("Menyimpan…");
    return client
      .from("assets")
      .update({ notes: notes })
      .eq("id", item.row.id)
      .select()
      .then(function (res) {
        if (res.error) {
          setSaveState("");
          showError($("modal-error"), "Gagal menyimpan notes: " + res.error.message);
          return;
        }
        if (res.data && res.data[0]) item.row = res.data[0];
        else item.row.notes = notes;
        state.notesDirty = false;
        setSaveState("✓ Tersimpan");
      });
  }

  $("m-notes").addEventListener("input", function () {
    state.notesDirty = true;
    setSaveState("Mengetik…");
    if (state.notesTimer) clearTimeout(state.notesTimer);
    state.notesTimer = setTimeout(saveNotesNow, 900); // auto-save debounce
  });

  // Update parsial: hanya kolom yang berubah (notes ikut bila kotor).
  function patchCurrent(patch, after) {
    var item = currentItem();
    if (!item) return Promise.resolve();
    var payload = Object.assign({}, patch);
    var apply = function () {
      setSaveState("Menyimpan…");
      return client
        .from("assets")
        .update(payload)
        .eq("id", item.row.id)
        .select()
        .then(function (res) {
          if (res.error) {
            setSaveState("");
            showError($("modal-error"), "Gagal menyimpan: " + res.error.message);
            return;
          }
          if (res.data && res.data[0]) item.row = res.data[0];
          else Object.assign(item.row, payload);
          state.notesDirty = false;
          setSaveState("✓ Tersimpan");
          renderModal();
          renderGrid();
          loadCounts();
          if (after) after();
        });
    };
    if (state.notesDirty) {
      payload.notes = $("m-notes").value;
      return apply();
    }
    return apply();
  }

  function setRating(value) {
    patchCurrent({ rating: value });
  }

  function approveAndAdvance() {
    patchCurrent({ status: "approved" }, function () { goNext(); });
  }

  function rejectAndAdvance() {
    patchCurrent({ status: "rejected" }, function () { goNext(); });
  }

  $("btn-ragu").addEventListener("click", function () {
    var item = currentItem();
    if (!item) return;
    patchCurrent({ status: item.row.status === "ragu" ? "draft" : "ragu" });
  });
  $("btn-approve").addEventListener("click", approveAndAdvance);
  $("btn-reject").addEventListener("click", rejectAndAdvance);

  function goNext() {
    if (state.modalIndex < state.items.length - 1) {
      state.notesDirty = false;
      state.modalIndex += 1;
      renderModal();
    }
  }

  function goPrev() {
    if (state.modalIndex > 0) {
      state.notesDirty = false;
      state.modalIndex -= 1;
      renderModal();
    }
  }

  $("btn-modal-next").addEventListener("click", function () {
    saveNotesNow().then(goNext);
  });
  $("btn-modal-prev").addEventListener("click", function () {
    saveNotesNow().then(goPrev);
  });
  $("btn-modal-close").addEventListener("click", closeModal);
  $("modal").addEventListener("click", function (ev) {
    if (ev.target === $("modal")) closeModal();
  });

  // ---------- keyboard shortcut (A / R / 1–5 / ← / → / Esc) ----------
  document.addEventListener("keydown", function (ev) {
    var target = ev.target;
    var typing = target && (target.tagName === "TEXTAREA" || target.tagName === "INPUT" || target.tagName === "SELECT");
    if (ev.key === "/" && state.modalIndex < 0 && !typing) {
      ev.preventDefault();
      $("filter-search").focus();
      $("filter-search").select();
      return;
    }
    if (state.modalIndex < 0) return;

    if (ev.key === "Escape") { ev.preventDefault(); closeModal(); return; }
    if (typing) return; // saat mengetik notes/filter, huruf tidak jadi shortcut

    var key = (ev.key || "").toLowerCase();
    if (key === "a") { ev.preventDefault(); approveAndAdvance(); }
    else if (key === "r") { ev.preventDefault(); rejectAndAdvance(); }
    else if (key >= "1" && key <= "5") { ev.preventDefault(); setRating(Number(key)); }
    else if (ev.key === "ArrowRight") { ev.preventDefault(); saveNotesNow().then(goNext); }
    else if (ev.key === "ArrowLeft") { ev.preventDefault(); saveNotesNow().then(goPrev); }
  });
})();
