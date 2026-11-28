(() => {
  "use strict";
  const T = window.I18N;
  const SUPPORTED = Object.keys(T);
  const $ = (s, r = document) => r.querySelector(s);

  // ---------- i18n ----------
  const pickLang = () => {
    const q = new URLSearchParams(location.search).get("lang");
    if (SUPPORTED.includes(q)) return q;
    try { const s = localStorage.getItem("lang"); if (SUPPORTED.includes(s)) return s; } catch {}
    const nav = (navigator.languages || [navigator.language || "es"]).map((l) => l.slice(0, 2).toLowerCase());
    return nav.find((l) => SUPPORTED.includes(l)) || "es";
  };
  let lang = pickLang();
  const t = (key, vars = {}) =>
    (T[lang][key] ?? T.es[key] ?? key).replace(/\{(\w+)\}/g, (_, k) => vars[k] ?? "");

  function applyLang() {
    document.documentElement.lang = lang;
    document.title = t("meta.title");
    $('meta[name="description"]').content = t("meta.description");
    document.querySelectorAll("[data-i18n]").forEach((el) => (el.textContent = t(el.dataset.i18n)));
    document.querySelectorAll("[data-i18n-attr]").forEach((el) => {
      el.dataset.i18nAttr.split(";").forEach((pair) => {
        const [attr, key] = pair.split(":");
        el.setAttribute(attr, t(key));
      });
    });
    document.querySelectorAll(".lang button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.lang === lang)));
    if (paintings.length) {
      document.querySelectorAll("#gallery img").forEach((img) => (img.alt = t("gallery.alt", { id: img.dataset.id })));
      renderFilters();
      updateView();
      if ($("#lightbox").open) renderLightbox();
    }
  }
  document.querySelectorAll(".lang button").forEach((b) =>
    b.addEventListener("click", () => {
      lang = b.dataset.lang;
      try { localStorage.setItem("lang", lang); } catch {}
      applyLang();
    })
  );

  // ---------- theme ----------
  const root = document.documentElement;
  const setTheme = (th, save) => {
    root.dataset.theme = th;
    const m = $('meta[name="theme-color"]');
    if (m) m.content = th === "dark" ? "#17130f" : "#faf7f2";
    if (save) { try { localStorage.setItem("theme", th); } catch {} }
  };
  $("#theme-toggle").addEventListener("click", () =>
    setTheme(root.dataset.theme === "dark" ? "light" : "dark", true));
  // follow the system while the user has not chosen explicitly
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", (e) => {
    let saved = null;
    try { saved = localStorage.getItem("theme"); } catch {}
    if (!saved) setTheme(e.matches ? "dark" : "light", false);
  });

  // ---------- state ----------
  let paintings = [];
  let layers = [];           // from tags.json
  const active = new Set();  // active tag codes
  let view = [];             // indices into `paintings` currently visible
  const gallery = $("#gallery");
  const items = [];          // <li> per painting

  // ---------- gallery ----------
  function buildGallery() {
    const frag = document.createDocumentFragment();
    paintings.forEach((p, i) => {
      const ar = p.thumbWidth / p.thumbHeight;
      const li = document.createElement("li");
      li.style.setProperty("--ar", ar.toFixed(4));
      li.style.setProperty("--ar-grow", (ar * 100).toFixed(2));
      const btn = document.createElement("button");
      btn.type = "button";
      btn.dataset.index = i;
      const img = document.createElement("img");
      img.src = p.thumb; img.width = p.thumbWidth; img.height = p.thumbHeight;
      img.loading = i < 12 ? "eager" : "lazy"; img.decoding = "async"; img.dataset.id = p.id;
      img.addEventListener("load", () => img.classList.add("loaded"));
      if (img.complete) img.classList.add("loaded");
      btn.append(img); li.append(btn); frag.append(li);
      items.push(li);
    });
    gallery.append(frag);
  }
  gallery.addEventListener("click", (e) => {
    const btn = e.target.closest("button[data-index]");
    if (btn) openLightbox(+btn.dataset.index);
  });

  // ---------- filters ----------
  // A painting is shown when, for every layer that has active tags, it has at least one of them
  // (OR inside a level, AND across levels).
  const matches = (p) =>
    layers.every((l) => {
      const on = l.tags.filter((tg) => active.has(tg.code));
      return !on.length || on.some((tg) => p.tags.includes(tg.code));
    });

  function renderFilters() {
    const body = $("#filters-body");
    body.textContent = "";
    for (const l of layers) {
      const row = document.createElement("div");
      row.className = "filter-layer";
      const h = document.createElement("h3");
      h.textContent = l.title[lang] || l.title.es;
      row.append(h);
      for (const tg of l.tags) {
        const n = paintings.filter((p) => p.tags.includes(tg.code)).length;
        if (!n) continue;
        const b = document.createElement("button");
        b.type = "button";
        b.className = `chip ${l.code}`;
        b.dataset.code = tg.code;
        b.setAttribute("aria-pressed", String(active.has(tg.code)));
        b.append(tg.description[lang] || tg.description.es);
        const c = document.createElement("span");
        c.className = "n"; c.textContent = n;
        b.append(c);
        row.append(b);
      }
      body.append(row);
    }
  }
  $("#filters-body").addEventListener("click", (e) => {
    const b = e.target.closest(".chip");
    if (!b) return;
    const code = b.dataset.code;
    active.has(code) ? active.delete(code) : active.add(code);
    b.setAttribute("aria-pressed", String(active.has(code)));
    updateView();
    writeHash();
  });
  $("#filters-clear").addEventListener("click", () => {
    active.clear();
    renderFilters(); updateView(); writeHash();
  });

  function updateView() {
    view = [];
    paintings.forEach((p, i) => {
      const show = matches(p);
      items[i].hidden = !show;
      if (show) view.push(i);
    });
    const total = paintings.length;
    $("#count").textContent = active.size
      ? t("gallery.countFiltered", { n: view.length, total })
      : t("gallery.count", { n: total });
    $("#empty").hidden = view.length > 0;
    $("#filters-clear").hidden = active.size === 0;
    $("#filters-active").textContent = active.size ? `· ${t("filter.active", { n: active.size })}` : "";
  }

  // shareable filter state: #f=horses,framed
  function writeHash() {
    const h = active.size ? `#f=${[...active].join(",")}` : location.pathname + location.search;
    history.replaceState(null, "", h);
  }
  function readHash() {
    const m = /^#f=([\w,-]+)$/.exec(location.hash);
    if (!m) return;
    const known = new Set(layers.flatMap((l) => l.tags.map((tg) => tg.code)));
    m[1].split(",").forEach((c) => known.has(c) && active.add(c));
  }

  // ---------- lightbox (navigates within the current filtered view) ----------
  const dlg = $("#lightbox"), lbImg = $("#lb-img");
  let pos = 0; // position inside `view`

  function renderLightbox() {
    const p = paintings[view[pos]];
    lbImg.src = p.medium;
    lbImg.alt = t("lightbox.title", { id: p.id });
    $("#lb-title").textContent = t("lightbox.title", { id: p.id });
    $("#lb-pos").textContent = t("lightbox.position", { i: pos + 1, n: view.length });
    $("#lb-full").href = p.full;
    renderLightboxTags(p);
    [pos - 1, pos + 1].forEach((j) => {
      if (view[j] !== undefined) new Image().src = paintings[view[j]].medium;
    });
  }
  // Read-only context for the painting; clicking a tag filters the gallery by it.
  function renderLightboxTags(p) {
    const box = $("#lb-tags");
    box.textContent = "";
    for (const l of layers) {
      for (const tg of l.tags) {
        if (!p.tags.includes(tg.code)) continue;
        const b = document.createElement("button");
        b.type = "button";
        b.className = `chip ${l.code}`;
        b.dataset.code = tg.code;
        b.textContent = tg.description[lang] || tg.description.es;
        box.append(b);
      }
    }
  }
  $("#lb-tags").addEventListener("click", (e) => {
    const b = e.target.closest(".chip");
    if (!b) return;
    active.add(b.dataset.code);
    renderFilters(); updateView(); writeHash();
    $("#filters").open = true;
    keepOpen = true;
    dlg.close();
    $("#gallery-bar").scrollIntoView({ behavior: "smooth", block: "start" });
  });
  function openLightbox(index) {
    pos = Math.max(0, view.indexOf(index));
    if (!dlg.open) dlg.showModal();
    renderLightbox();
  }
  const go = (d) => {
    pos = (pos + d + view.length) % view.length;
    renderLightbox();
  };
  $("#lb-prev").addEventListener("click", () => go(-1));
  $("#lb-next").addEventListener("click", () => go(1));
  $("#lb-close").addEventListener("click", () => dlg.close());
  dlg.addEventListener("click", (e) => { if (e.target === dlg) dlg.close(); });
  dlg.addEventListener("keydown", (e) => {
    if (e.key === "ArrowLeft") go(-1);
    else if (e.key === "ArrowRight") go(1);
  });
  let sx = null; // swipe
  dlg.addEventListener("touchstart", (e) => { sx = e.touches[0].clientX; }, { passive: true });
  dlg.addEventListener("touchend", (e) => {
    if (sx === null) return;
    const dx = e.changedTouches[0].clientX - sx; sx = null;
    if (Math.abs(dx) > 50) go(dx > 0 ? -1 : 1);
  });

  // ---------- sticky bar: compact styling once it is pinned ----------
  // Entering the gallery (bar becomes pinned) collapses an open filter panel to save room;
  // the user can reopen it with a tap and it stays open until they scroll back above the gallery.
  let wasStuck = false;
  let keepOpen = false; // set when the panel was opened on purpose (tag clicked in lightbox)
  new IntersectionObserver(([e]) => {
    const stuck = !e.isIntersecting && e.boundingClientRect.top < 0;
    $("#gallery-bar").classList.toggle("stuck", stuck);
    if (stuck && !wasStuck && !keepOpen) $("#filters").open = false;
    if (!stuck) keepOpen = false;
    wasStuck = stuck;
  }).observe($("#bar-sentinel"));

  // ---------- init ----------
  applyLang();
  Promise.all([fetch("gallery.json").then((r) => r.json()), fetch("tags.json").then((r) => r.json())])
    .then(([g, tg]) => {
      paintings = g.paintings;
      layers = tg.layers;
      buildGallery();
      readHash();
      if (matchMedia("(max-width: 760px)").matches && !active.size) $("#filters").open = false;
      applyLang();
    })
    .catch((err) => console.error("data load failed", err));
})();
