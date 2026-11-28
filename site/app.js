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
      const [attr, key] = el.dataset.i18nAttr.split(":");
      el.setAttribute(attr, t(key));
    });
    document.querySelectorAll(".lang button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.lang === lang)));
    if (paintings.length) {
      $("#count").textContent = t("gallery.count", { n: paintings.length });
      document.querySelectorAll("#gallery img").forEach((img) => (img.alt = t("gallery.alt", { id: img.dataset.id })));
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

  // ---------- gallery ----------
  let paintings = [];
  const gallery = $("#gallery");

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
    });
    gallery.append(frag);
  }
  gallery.addEventListener("click", (e) => {
    const btn = e.target.closest("button[data-index]");
    if (btn) openLightbox(+btn.dataset.index);
  });

  // ---------- lightbox ----------
  const dlg = $("#lightbox"), lbImg = $("#lb-img");
  let current = 0;

  function renderLightbox() {
    const p = paintings[current];
    lbImg.src = p.medium;
    lbImg.alt = t("lightbox.title", { id: p.id });
    $("#lb-title").textContent = t("lightbox.title", { id: p.id });
    $("#lb-pos").textContent = t("lightbox.position", { i: current + 1, n: paintings.length });
    $("#lb-full").href = p.full;
    // warm the neighbours
    [current - 1, current + 1].forEach((j) => {
      if (paintings[j]) new Image().src = paintings[j].medium;
    });
  }
  function openLightbox(i) {
    current = i;
    if (!dlg.open) dlg.showModal();
    renderLightbox();
  }
  const go = (d) => {
    current = (current + d + paintings.length) % paintings.length;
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

  // ---------- init ----------
  applyLang();
  fetch("gallery.json")
    .then((r) => r.json())
    .then((m) => { paintings = m.paintings; buildGallery(); applyLang(); })
    .catch((err) => console.error("gallery.json failed", err));
})();
