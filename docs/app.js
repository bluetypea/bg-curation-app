/*
 * BGbank — Web Kurasi (GitHub Pages, tanpa proses build)
 *
 * Fitur:
 *  - Login Supabase Auth (email/password, 1 akun admin)
 *  - Dashboard jumlah draft/approved/rejected/promoted
 *  - Filter status + batch_name + category, grid pagination 24/halaman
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
      loadPage();
    });
  });

  // ---------- opsi filter (batch & kategori dari data) ----------
  function loadFilterOptions() {
    // Skala kurasi saat ini ratusan–ribuan baris; satu query ringan cukup.
    return client
      .from("assets")
      .select("batch_name, category")
      .limit(5000)
      .then(function (res) {
        if (res.error || !res.data) return;
        fillSelect($("filter-batch"), uniqueSorted(res.data.map(function (r) { return r.batch_name; })));
        fillSelect($("filter-category"), uniqueSorted(res.data.map(function (r) { return r.category; })));
      });
  }

  function uniqueSorted(values) {
    var seen = {};
    var out = [];
    values.forEach(function (v) {
      if (v && !seen[v]) { seen[v] = true; out.push(v); }
    });
    return out.sort();
  }

  function fillSelect(selectEl, values) {
    var current = selectEl.value;
    selectEl.innerHTML = '<option value="">Semua</option>';
    values.forEach(function (v) {
      var opt = document.createElement("option");
      opt.value = v;
      opt.textContent = v;
      selectEl.appendChild(opt);
    });
    if (values.indexOf(current) !== -1) selectEl.value = current;
  }

  // ---------- grid + pagination ----------
  function currentFilters() {
    return {
      status: $("filter-status").value,
      batch: $("filter-batch").value,
      category: $("filter-category").value,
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
      card.innerHTML =
        (item.signedUrl
          ? '<img loading="lazy" alt="" src="' + escapeHtml(item.signedUrl) + '">'
          : '<img alt="thumbnail tidak tersedia">') +
        '<span class="card-body">' +
          '<span class="card-row">' +
            '<span class="badge" data-status="' + escapeHtml(r.status) + '">' + escapeHtml(r.status) + "</span>" +
            '<span class="stars">' + starsHtml(r.rating) + "</span>" +
          "</span>" +
          '<span class="card-name">' + escapeHtml(r.category) + " · " + escapeHtml(fileNameOf(r.hf_draft_path || r.thumb_path)) + "</span>" +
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

  ["filter-status", "filter-batch", "filter-category"].forEach(function (id) {
    $(id).addEventListener("change", function () {
      syncTabs();
      state.page = 1;
      loadPage();
    });
  });

  $("btn-refresh").addEventListener("click", refreshAll);

  function refreshAll() {
    return Promise.all([loadCounts(), loadFilterOptions(), loadPage()]);
  }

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
    $("m-category").textContent = r.category || "–";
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
    if (state.modalIndex < 0) return;
    var target = ev.target;
    var typing = target && (target.tagName === "TEXTAREA" || target.tagName === "INPUT" || target.tagName === "SELECT");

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
