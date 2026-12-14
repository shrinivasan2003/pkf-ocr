/* PKF OCR — UI logic. Talks to Python through window.pywebview.api. */
(() => {
  const $ = (id) => document.getElementById(id);
  const state = { items: [], sel: null, tab: "result", page: 1, busy: false };
  let api = null;

  const fmtSize = (b) => (b > 1048576 ? (b / 1048576).toFixed(1) + " MB" : Math.max(1, Math.round(b / 1024)) + " KB");
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  function toast(msg, ms = 2600) {
    const t = $("toast");
    t.textContent = msg; t.hidden = false;
    clearTimeout(toast._t); toast._t = setTimeout(() => (t.hidden = true), ms);
  }

  // ---------- queue ----------
  function addFiles(list) {
    let added = 0;
    for (const f of list || []) {
      if (state.items.some((i) => i.path === f.path)) continue;
      state.items.push({ ...f, status: "queued" });
      added++;
    }
    if (!added && list && list.length) toast("Already in the list");
    if (!list || !list.length) toast("No supported documents found");
    renderQueue();
    if (state.sel === null && state.items.length) select(0);
    pump();
  }

  function renderQueue() {
    const q = $("queue");
    if (!state.items.length) { q.innerHTML = '<li class="empty">No documents yet</li>'; }
    else {
      q.innerHTML = state.items.map((it, i) => {
        const st = it.status === "done" ? [`Done · ${it.res.seconds}s`, "done"] : { queued: ["Waiting", ""], run: ["Reading…", "run"], err: ["Failed", "err"] }[it.status];
        return `<li data-i="${i}" class="${i === state.sel ? "sel" : ""}"><span class="nm" title="${esc(it.path)}">${esc(it.name)}</span><span class="st ${st[1]}">${st[0]}</span><span class="sz">${fmtSize(it.size)}${it.res && it.res.total_pages ? " · " + it.res.total_pages + " page" + (it.res.total_pages > 1 ? "s" : "") : ""}</span></li>`;
      }).join("");
    }
    $("saveAllBtn").disabled = !state.items.some((i) => i.status === "done");
  }

  async function pump() {
    if (state.busy) return;
    const it = state.items.find((i) => i.status === "queued");
    if (!it) return;
    state.busy = true;
    it.status = "run"; it.pages = $("pages").value.trim();
    renderQueue(); if (state.items[state.sel] === it) show();
    const r = await api.run(it.path, it.pages);
    if (r.ok) { it.status = "done"; it.res = r; } else { it.status = "err"; it.error = r.error; }
    state.busy = false;
    renderQueue(); if (state.items[state.sel] === it) show();
    pump();
  }

  function select(i) {
    state.sel = i; state.page = 1;
    renderQueue(); show();
  }

  // ---------- main pane ----------
  function setTab(t) {
    state.tab = t;
    document.querySelectorAll("#tabs button").forEach((b) => b.classList.toggle("on", b.dataset.tab === t));
    for (const p of ["result", "markdown", "text", "page"]) $("pane-" + p).hidden = p !== t;
    show();
  }

  function show() {
    const it = state.items[state.sel];
    const ready = it && it.status === "done";
    $("copyBtn").disabled = $("saveBtn").disabled = !ready;
    if (!it) {
      $("docName").textContent = "Open a document to begin"; $("docMeta").textContent = "";
      $("pane-result").innerHTML = '<div class="placeholder">Extracted text and tables appear here.</div>';
      $("mdOut").textContent = $("txtOut").textContent = ""; $("pageImg").removeAttribute("src");
      return;
    }
    $("docName").textContent = it.name;
    const r = it.res;
    $("docMeta").textContent = ready
      ? `${r.pages_read} of ${r.total_pages} page${r.total_pages > 1 ? "s" : ""} read · ${r.tables} table${r.tables === 1 ? "" : "s"} · ${r.seconds}s` +
        (r.filled_cells ? ` · ${r.filled_cells} empty table cell${r.filled_cells > 1 ? "s" : ""} filled by a second read: check against the page image` : "")
      : it.status === "err" ? "Could not read this document" : "Reading on this computer…";

    if (state.tab === "page") return showPage(it);
    const box = { result: $("pane-result"), markdown: $("mdOut"), text: $("txtOut") }[state.tab];
    if (it.status === "run" || it.status === "queued") {
      if (state.tab === "result") box.innerHTML = '<div class="spinner"></div><div class="placeholder" style="padding:0">Reading the document…</div>';
      else box.textContent = "Reading the document…";
      return;
    }
    if (it.status === "err") {
      const msg = '<div class="error-box">' + esc(it.error) + "</div>";
      if (state.tab === "result") box.innerHTML = msg; else box.textContent = it.error;
      return;
    }
    if (state.tab === "result") box.innerHTML = r.html || '<div class="placeholder">No text found on these pages.</div>';
    else if (state.tab === "markdown") box.textContent = r.text;
    else if (state.tab === "text") {
      if (it.plain != null) box.textContent = it.plain;
      else {
        box.textContent = "Building layout text…";
        api.plain_text(it.path, it.pages || "").then((p) => {
          it.plain = p.ok ? p.text : "Error: " + p.error;
          if (state.items[state.sel] === it && state.tab === "text") box.textContent = it.plain;
        });
      }
    }
  }

  async function showPage(it) {
    const total = (it.res && it.res.total_pages) || 1;
    state.page = Math.min(Math.max(1, state.page), total);
    $("pgLabel").textContent = `Page ${state.page} of ${it.res ? total : "?"}`;
    $("prevPg").disabled = state.page <= 1; $("nextPg").disabled = !it.res || state.page >= total;
    it.shots = it.shots || {};
    const img = $("pageImg");
    if (it.shots[state.page]) { img.src = it.shots[state.page]; return; }
    img.removeAttribute("src");
    const want = state.page;
    const r = await api.preview(it.path, want);
    if (r.ok && r.src) {
      it.shots[want] = r.src;
      if (state.items[state.sel] === it && state.page === want && state.tab === "page") img.src = r.src;
    } else if (!r.ok) toast(r.error);
  }

  // ---------- wiring ----------
  async function init() {
    api = window.pywebview.api;
    const info = await api.info();
    if (info.evaluation && info.show_evaluation) { $("evalBar").textContent = info.evaluation_notice; $("evalBar").hidden = false; }
    $("footCredit").textContent = info.credit;
    $("aboutBtn").hidden = !info.show_about;
    $("aboutVer").textContent = `Version ${info.version}` + (info.evaluation ? " · internal evaluation build" : "");
    $("aboutCredit").textContent = info.credit + " Licensed under the OCRia-nano Model License (below). LlamaIndex does not endorse this application.";
    $("modelLink").textContent = info.link;
    $("modelLink").onclick = () => api.open_link(info.link);
    if (!info.status.ok) {
      $("pane-result").innerHTML = '<div class="error-box">The OCR model files are missing or incomplete. Reinstall the application.</div>';
      $("openBtn").disabled = $("folderBtn").disabled = true;
    }

    $("openBtn").onclick = async () => addFiles(await api.pick_files());
    $("folderBtn").onclick = async () => { const l = await api.pick_folder(); if (l) addFiles(l); };
    $("clearBtn").onclick = () => {
      state.items = state.items.filter((i) => i.status === "run");
      state.sel = state.items.length ? 0 : null; renderQueue(); show();
    };
    $("queue").onclick = (e) => { const li = e.target.closest("li[data-i]"); if (li) select(+li.dataset.i); };
    $("tabs").onclick = (e) => { const b = e.target.closest("button[data-tab]"); if (b) setTab(b.dataset.tab); };
    $("prevPg").onclick = () => { state.page--; show(); };
    $("nextPg").onclick = () => { state.page++; show(); };

    $("copyBtn").onclick = async () => {
      const it = state.items[state.sel];
      const txt = state.tab === "text" && it.plain != null ? it.plain : it.res.text;
      try { await navigator.clipboard.writeText(txt); toast("Copied"); }
      catch { const ta = document.createElement("textarea"); ta.value = txt; document.body.appendChild(ta); ta.select(); document.execCommand("copy"); ta.remove(); toast("Copied"); }
    };
    $("saveBtn").onclick = (e) => { e.stopPropagation(); $("saveMenu").hidden = !$("saveMenu").hidden; };
    document.addEventListener("click", () => ($("saveMenu").hidden = true));
    $("saveMenu").onclick = async (e) => {
      const b = e.target.closest("button[data-kind]"); if (!b) return;
      $("saveMenu").hidden = true;
      const it = state.items[state.sel];
      const r = await api.save(it.path, b.dataset.kind, it.res.text);
      if (r.ok) { toast("Saved " + r.dest.split(/[\\/]/).pop()); api.reveal(r.dest); }
      else if (!r.cancelled) toast("Save failed: " + r.error, 5000);
    };
    $("saveAllBtn").onclick = async () => {
      const done = state.items.filter((i) => i.status === "done").map((i) => ({ path: i.path, text: i.res.text }));
      const r = await api.save_all(done);
      if (r.ok) { toast(`Saved ${r.files.length} files`); api.reveal(r.folder); }
      else if (!r.cancelled) toast("Save failed: " + r.error, 5000);
    };
    $("aboutBtn").onclick = async () => { $("licText").textContent = await api.licence(); $("about").showModal(); };

    // Drop highlight (the drop itself is handled in Python so full file paths are available).
    const drop = $("drop"); let depth = 0;
    document.addEventListener("dragenter", () => { depth++; drop.classList.add("over"); });
    document.addEventListener("dragleave", () => { if (--depth <= 0) { depth = 0; drop.classList.remove("over"); } });
    document.addEventListener("drop", () => { depth = 0; drop.classList.remove("over"); });
    const launch = await api.launch_files();
    if (launch.length) addFiles(launch);
  }

  window.addEventListener("error", (e) => api && api.js_error(e.message + " @" + e.lineno));
  window.addEventListener("unhandledrejection", (e) => api && api.js_error("rejection: " + (e.reason && (e.reason.stack || e.reason.message || e.reason))));
  window.App = { addFiles };
  if (window.pywebview && window.pywebview.api) init();
  else window.addEventListener("pywebviewready", init);
})();
