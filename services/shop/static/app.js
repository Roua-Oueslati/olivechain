/* OliveChain - boutique en ligne (JavaScript sans framework) */
const API = "/boutique/api";
const app = document.getElementById("app");
const fmt = (n) => Number(n).toFixed(2).replace(".", ",") + " DT";
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const GRADE = { EXTRA_VIERGE: "Extra vierge", VIERGE: "Vierge" };

/* ---------------- Panier (conservé dans le navigateur) ---------------- */
const cart = {
  load() { try { return JSON.parse(localStorage.getItem("oc-cart") || "[]"); } catch { return []; } },
  save(items) { try { localStorage.setItem("oc-cart", JSON.stringify(items)); } catch {} cart.badge(); },
  add(p, q) {
    const items = cart.load(); const it = items.find((i) => i.sku === p.sku);
    if (it) it.quantity = Math.min(it.quantity + q, p.stock); else items.push({ sku: p.sku, quantity: Math.min(q, p.stock) });
    cart.save(items); toast(`${p.name} ajouté au panier`);
  },
  set(sku, q) { let items = cart.load(); items = q > 0 ? items.map((i) => (i.sku === sku ? { ...i, quantity: q } : i)) : items.filter((i) => i.sku !== sku); cart.save(items); },
  clear() { cart.save([]); },
  badge() { document.getElementById("cart-count").textContent = cart.load().reduce((s, i) => s + i.quantity, 0); },
};

function toast(msg) {
  const t = document.getElementById("toast"); t.textContent = msg; t.classList.add("show");
  clearTimeout(toast._t); toast._t = setTimeout(() => t.classList.remove("show"), 2600);
}
async function api(path, opts) {
  const r = await fetch(API + path, { headers: { "Content-Type": "application/json" }, ...opts });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Erreur " + r.status);
  return data;
}

/* ---------------- Bouteille dessinée en SVG ---------------- */
const PALETTE = {
  chemlali: { glass: ["#3a5220", "#1d2b0e"], label: "#f6efd9", accent: "#b8901c" },
  chetoui: { glass: ["#2c4a2a", "#13230f"], label: "#eef3e2", accent: "#3f6b2f" },
  zarrazi: { glass: ["#5a3d14", "#2a1a06"], label: "#f7ead2", accent: "#a85a1c" },
  oueslati: { glass: ["#34442a", "#171f10"], label: "#f4ede0", accent: "#7a3e5a" },
  zalmati: { glass: ["#24403c", "#0f201d"], label: "#e9f2ef", accent: "#2f6f6a" },
};
let svgId = 0;
function bottle(p, opts = {}) {
  const pal = PALETTE[(p.variety || "").toLowerCase()] || PALETTE.chemlali;
  const id = "g" + ++svgId;
  const vol = Number(p.volume_l || 1);
  const bodyTop = vol >= 1 ? 150 : vol >= 0.75 ? 170 : 195;   // plus la bouteille est petite, plus elle est courte
  const labelY = bodyTop + 45, labelH = Math.min(120, 330 - labelY);
  const grey = opts.grey ? 'filter="url(#' + id + 'gr)"' : "";
  return `<svg class="b" viewBox="0 0 120 360" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Bouteille ${esc(p.name)}">
  <defs>
    <linearGradient id="${id}" x1="0" x2="1"><stop offset="0" stop-color="${pal.glass[1]}"/><stop offset=".35" stop-color="${pal.glass[0]}"/><stop offset=".7" stop-color="${pal.glass[1]}"/><stop offset="1" stop-color="#0b1206"/></linearGradient>
    <linearGradient id="${id}c" x1="0" x2="1"><stop offset="0" stop-color="#8a6a12"/><stop offset=".5" stop-color="#f1d77a"/><stop offset="1" stop-color="#8a6a12"/></linearGradient>
    <linearGradient id="${id}h" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".35"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
    <filter id="${id}gr"><feColorMatrix type="saturate" values="0"/></filter>
  </defs>
  <g ${grey}>
    <rect x="46" y="4" width="28" height="30" rx="4" fill="url(#${id}c)"/>
    ${[10, 16, 22, 28].map((y) => `<line x1="47" x2="73" y1="${y}" y2="${y}" stroke="#7a5c10" stroke-opacity=".35"/>`).join("")}
    <rect x="44" y="32" width="32" height="6" rx="2" fill="#6f5410"/>
    <path d="M49 38 L49 ${bodyTop - 55} C49 ${bodyTop - 25} 18 ${bodyTop - 20} 18 ${bodyTop + 10} L18 336 Q18 352 34 352 L86 352 Q102 352 102 336 L102 ${bodyTop + 10} C102 ${bodyTop - 20} 71 ${bodyTop - 25} 71 ${bodyTop - 55} L71 38 Z" fill="url(#${id})"/>
    <path d="M28 ${bodyTop + 14} L28 334" stroke="url(#${id}h)" stroke-width="7" stroke-linecap="round"/>
    <rect x="22" y="${labelY}" width="76" height="${labelH}" rx="5" fill="${pal.label}"/>
    <rect x="25.5" y="${labelY + 3.5}" width="69" height="${labelH - 7}" rx="3" fill="none" stroke="${pal.accent}" stroke-width="1.2"/>
    <text x="60" y="${labelY + 17}" text-anchor="middle" font-family="Inter,Arial" font-size="5.6" letter-spacing="1.6" fill="${pal.accent}" font-weight="700">OLIVECHAIN</text>
    <g transform="translate(60 ${labelY + 30})"><path d="M-12 4 C-4 -2 4 -2 12 4" stroke="${pal.accent}" stroke-width="1" fill="none"/><ellipse cx="-6" cy="0" rx="2.2" ry="4.5" transform="rotate(-50 -6 0)" fill="${pal.accent}"/><ellipse cx="6" cy="0" rx="2.2" ry="4.5" transform="rotate(50 6 0)" fill="${pal.accent}"/><circle cx="0" cy="3" r="2.6" fill="#2f3d1a"/></g>
    <text x="60" y="${labelY + 52}" text-anchor="middle" font-family="Cormorant Garamond,Georgia,serif" font-size="15" font-weight="700" fill="#2f3d1a">${esc(p.variety)}</text>
    <text x="60" y="${labelY + 63}" text-anchor="middle" font-family="Inter,Arial" font-size="5.6" fill="#555">${esc((p.region || "").toUpperCase())} · TUNISIE</text>
    <rect x="34" y="${labelY + 69}" width="52" height="11" rx="5.5" fill="${pal.accent}"/>
    <text x="60" y="${labelY + 76.6}" text-anchor="middle" font-family="Inter,Arial" font-size="5.4" font-weight="700" fill="#fff">${esc((GRADE[p.grade] || p.grade || "").toUpperCase())}</text>
    ${labelH > 95 ? `<text x="60" y="${labelY + 95}" text-anchor="middle" font-family="Inter,Arial" font-size="6" fill="#2f3d1a" font-weight="600">${vol < 1 ? Math.round(vol * 100) + " cl" : vol + " L"}</text>` : ""}
  </g></svg>`;
}
function media(p, grey) {
  return p.image_url ? `<img class="photo" src="${esc(p.image_url)}" alt="${esc(p.name)}">` : bottle(p, { grey });
}

/* ---------------- Pages ---------------- */
let products = [];
let filter = { variety: null, region: null };
const available = (p) => p.status === "EN_VENTE" && p.stock > 0;

function card(p) {
  const out = !available(p), withdrawn = p.status === "RETIRE";
  return `<article class="card ${withdrawn ? "withdrawn" : ""}">
    <a class="card-media" href="#/produit/${esc(p.sku)}">${media(p, withdrawn)}
      <span class="tag ${p.grade === "EXTRA_VIERGE" ? "gold" : ""}">${esc(GRADE[p.grade] || p.grade)}</span>
      ${withdrawn ? '<span class="tag red right">Retiré</span>' : p.status === "EXPORTE" ? '<span class="tag right">Exporté</span>' : p.stock === 0 ? '<span class="tag right">Épuisé</span>' : ""}
    </a>
    <div class="card-body">
      <div class="meta">📍 ${esc(p.region)} · ${esc(p.orchard || "")}</div>
      <h3><a href="#/produit/${esc(p.sku)}">${esc(p.variety)} ${esc(GRADE[p.grade] || "")}</a></h3>
      <div class="meta">${p.volume_l < 1 ? Math.round(p.volume_l * 100) + " cl" : p.volume_l + " L"} · Lot ${esc(p.batch_id)}${p.acidity != null ? " · acidité " + p.acidity + " %" : ""}</div>
      ${withdrawn ? `<div class="withdraw-note">⛔ Retiré de la vente : suspicion de fraude détectée sur ce lot.</div>` : ""}
      <div class="price-row">
        <div class="price">${fmt(p.price)}</div>
        <button class="btn btn-olive" ${out ? "disabled" : ""} data-add="${esc(p.sku)}">${withdrawn ? "Indisponible" : p.status === "EXPORTE" ? "Exporté" : p.stock === 0 ? "Épuisé" : "Ajouter"}</button>
      </div>
    </div></article>`;
}

function renderGrid() {
  const list = products.filter((p) => (!filter.variety || p.variety === filter.variety) && (!filter.region || p.region === filter.region));
  const el = document.getElementById("grid");
  if (!el) return;
  el.innerHTML = list.length ? list.map(card).join("")
    : `<div class="empty" style="grid-column:1/-1">Aucune huile en vente pour le moment.<br>Lancez <code>python scripts/demo.py catalogue</code> pour remplir la boutique.</div>`;
  const chips = (key, values) => values.map((v) => `<button class="chip ${filter[key] === v ? "on" : ""}" data-f="${key}" data-v="${esc(v)}">${esc(v)}</button>`).join("");
  const varieties = [...new Set(products.map((p) => p.variety))], regions = [...new Set(products.map((p) => p.region))];
  document.getElementById("chips").innerHTML = `<button class="chip ${!filter.variety && !filter.region ? "on" : ""}" data-f="all">Toutes</button>${chips("variety", varieties)}${chips("region", regions)}`;
}

async function loadProducts() {
  try { products = await api("/products"); } catch { products = []; }
}

async function home() {
  app.innerHTML = `
  <section class="hero"><div class="wrap hero-in">
    <div>
      <div class="eyebrow">Huiles d'olive de Tunisie · Récolte 2026</div>
      <h1>De l'olivier tunisien<br>à votre table, <em>sans détour.</em></h1>
      <p>Des huiles extra vierges de petits producteurs de Sfax, Béja, Kairouan et Gabès. Chaque bouteille porte un QR code : scannez-le et découvrez son verger, son moulin et son analyse de laboratoire.</p>
      <div class="hero-cta"><a class="btn btn-gold" href="#nos-huiles">Découvrir nos huiles</a><a class="btn btn-ghost" href="#/tracabilite">Comment ça marche</a></div>
    </div>
    <div class="hero-visual">
      ${bottle({ name: "Chétoui", variety: "Chetoui", region: "Béja", grade: "EXTRA_VIERGE", volume_l: 0.75 })}
      ${bottle({ name: "Chemlali", variety: "Chemlali", region: "Sfax", grade: "EXTRA_VIERGE", volume_l: 1 })}
      ${bottle({ name: "Zarrazi", variety: "Zarrazi", region: "Gabès", grade: "EXTRA_VIERGE", volume_l: 0.75 })}
      <div class="hero-glow"></div>
    </div>
  </div></section>
  <section class="trust"><div class="wrap trust-in">
    ${[["🌳", "Origine garantie", "Du verger à la bouteille, chaque étape est enregistrée"], ["🧪", "Analysée en laboratoire", "Acidité et peroxydes certifiés pour chaque lot"],
       ["🛡️", "Protégée contre la fraude", "Un lot suspect est retiré automatiquement de la vente"], ["📱", "QR code sur chaque bouteille", "Vérifiez l'authenticité en 2 secondes"]]
      .map(([i, b, s]) => `<div class="trust-item"><div class="trust-ico">${i}</div><div><b>${b}</b><span>${s}</span></div></div>`).join("")}
  </div></section>
  <section class="section" id="nos-huiles"><div class="wrap">
    <div class="section-head"><div><div class="eyebrow">La boutique</div><h2>Nos huiles d'olive</h2></div><div class="chips" id="chips"></div></div>
    <div class="grid" id="grid">${'<div class="skeleton"></div>'.repeat(4)}</div>
  </div></section>
  <section class="section" style="padding-top:10px"><div class="wrap">
    <div class="band">
      <div><div class="eyebrow">Authenticité</div><h2>Vous avez une bouteille OliveChain ?</h2><p>Saisissez le numéro de lot imprimé sur l'étiquette (ou scannez le QR code) pour voir son parcours complet.</p></div>
      <form class="verify-form" id="verify"><input name="lot" placeholder="Ex. OC-1A2B3C4D" aria-label="Numéro de lot"><button class="btn btn-gold">Vérifier</button></form>
    </div>
  </div></section>`;
  await loadProducts(); renderGrid();
  document.getElementById("verify").onsubmit = (e) => { e.preventDefault(); const v = e.target.lot.value.trim(); if (v) location.href = "/scan/" + encodeURIComponent(v); };
}

async function productPage(sku) {
  app.innerHTML = `<div class="wrap"><div class="skeleton" style="margin:30px 0;height:500px"></div></div>`;
  let p;
  try { p = await api("/products/" + encodeURIComponent(sku)); } catch (e) { app.innerHTML = `<div class="wrap"><h1 class="page-title">Produit introuvable</h1><a class="btn btn-olive" href="#/">Retour à la boutique</a></div>`; return; }
  const withdrawn = p.status === "RETIRE", out = !available(p);
  const vol = p.volume_l < 1 ? Math.round(p.volume_l * 100) + " cl" : p.volume_l + " L";
  app.innerHTML = `<div class="wrap">
    <div class="crumbs"><a href="#/">Boutique</a> / ${esc(p.region)} / ${esc(p.variety)}</div>
    <div class="pdp">
      <div>
        <div class="pdp-media">${media(p, withdrawn)}<span class="tag ${p.grade === "EXTRA_VIERGE" ? "gold" : ""}">${esc(GRADE[p.grade] || p.grade)}</span></div>
        <div class="qr-card">
          <img src="${API}/qr/${esc(p.batch_id)}.png" alt="QR code du lot ${esc(p.batch_id)}">
          <div><b>Scannez-moi</b><span>Ce QR code est imprimé sur chaque bouteille du lot <strong>${esc(p.batch_id)}</strong>. Il ouvre la fiche de traçabilité officielle.</span><br><a href="/scan/${esc(p.batch_id)}" target="_blank" style="color:var(--olive);font-weight:600;font-size:14px">Ouvrir la fiche de traçabilité →</a></div>
        </div>
      </div>
      <div>
        <div class="eyebrow" style="color:var(--olive)">${esc(p.region)} · Tunisie</div>
        <h1>${esc(p.variety)} ${esc(GRADE[p.grade] || "")}</h1>
        <div class="price">${fmt(p.price)} <small>/ ${vol}</small></div>
        <p>${esc(p.description)}</p>
        ${withdrawn ? `<div class="alert-red"><b>⛔ Produit retiré de la vente</b>Notre système de contrôle a détecté une incohérence sur ce lot : ${esc(p.blocked_reason)}. Par précaution, il ne peut plus être acheté.</div>` : ""}
        <div class="facts">
          <div class="fact"><span>Variété</span><b>${esc(p.variety)}</b></div>
          <div class="fact"><span>Acidité</span><b>${p.acidity != null ? p.acidity + " %" : "—"}</b></div>
          <div class="fact"><span>Contenance</span><b>${vol}</b></div>
          <div class="fact"><span>Verger</span><b>${esc(p.orchard || "—")}</b></div>
          <div class="fact"><span>Producteur</span><b>${esc(p.farmer || "—")}</b></div>
          <div class="fact"><span>Récolte</span><b>${esc(p.harvest_date || "—")}</b></div>
        </div>
        <div class="buy-row">
          <div class="qty"><button data-q="-1" aria-label="Moins">−</button><input id="qty" value="1" inputmode="numeric" aria-label="Quantité"><button data-q="1" aria-label="Plus">+</button></div>
          <button class="btn btn-gold" id="add" ${out ? "disabled" : ""}>${withdrawn ? "Indisponible" : p.status === "EXPORTE" ? "Lot exporté" : p.stock === 0 ? "Épuisé" : "Ajouter au panier"}</button>
        </div>
        ${!out ? `<div class="stock ${p.stock < 10 ? "low" : ""}">● ${p.stock < 10 ? "Plus que " + p.stock + " bouteilles" : "En stock (" + p.stock + " bouteilles)"}</div>` : ""}
        <h3 style="font-family:var(--serif);font-size:28px;margin:34px 0 0;color:var(--olive-deep)">Le parcours de cette bouteille</h3>
        <div id="trace" class="note">Chargement de l'historique…</div>
      </div>
    </div></div>`;
  const q = document.getElementById("qty");
  app.querySelectorAll("[data-q]").forEach((b) => (b.onclick = () => (q.value = Math.max(1, Math.min(p.stock || 1, (+q.value || 1) + +b.dataset.q)))));
  const add = document.getElementById("add"); if (add) add.onclick = () => cart.add(p, Math.max(1, +q.value || 1));
  try {
    const t = await api(`/products/${encodeURIComponent(sku)}/trace`);
    document.getElementById("trace").innerHTML = `${t.authentic ? '<span class="verified" style="margin-top:12px">✔ Origine vérifiée, aucune anomalie</span>' : '<span class="verified" style="background:#fbecea;color:var(--red);margin-top:12px">⚠ Anomalie détectée</span>'}
      <ul class="timeline" style="margin-top:16px">${t.timeline.map((s) => `<li><b>${esc(s.label)}</b><span>${esc(s.actor)}${s.where ? " · " + esc(s.where) : ""} · ${esc((s.date || "").slice(0, 10))}</span></li>`).join("")}</ul>`;
  } catch { document.getElementById("trace").textContent = "Historique momentanément indisponible."; }
}

async function cartPage() {
  await loadProducts();
  // Un article peut ne plus être dans la liste du catalogue (lot exporté, boutique remise à zéro...) :
  // on le recherche directement, et on retire du panier ce qui n'existe plus, pour que le compteur reste juste.
  const saved = cart.load(), items = [];
  for (const i of saved) {
    let p = products.find((x) => x.sku === i.sku);
    if (!p) { try { p = await api("/products/" + encodeURIComponent(i.sku)); } catch { p = null; } }
    if (p) items.push({ ...i, p });
  }
  if (items.length !== saved.length) {
    cart.save(items.map(({ p, ...i }) => i));
    if (saved.length) toast("Certains articles n'existent plus et ont été retirés du panier");
  }
  if (!items.length) {
    app.innerHTML = `<div class="wrap"><h1 class="page-title">Votre panier</h1><div class="empty">Votre panier est vide.<br><br><a class="btn btn-olive" href="#/">Découvrir nos huiles</a></div><div style="height:60px"></div></div>`; return;
  }
  const sub = items.reduce((s, i) => s + i.p.price * i.quantity, 0), ship = sub >= 100 ? 0 : 7;
  const blocked = items.some((i) => !available(i.p));
  app.innerHTML = `<div class="wrap"><h1 class="page-title">Votre panier</h1><div class="cart-layout"><div>
    ${items.map((i) => `<div class="cart-line"><div class="thumb">${media(i.p, i.p.status === "RETIRE")}</div>
      <div><h4>${esc(i.p.name)}</h4><div class="meta">${esc(i.p.region)} · Lot ${esc(i.p.batch_id)} · ${fmt(i.p.price)}</div>
      ${!available(i.p) ? `<div class="withdraw-note" style="color:var(--red);font-size:13px">⛔ Ce produit n'est plus disponible, retirez-le du panier.</div>` : ""}
      <button class="link" data-rm="${esc(i.sku)}">Retirer</button></div>
      <div style="text-align:right"><div class="qty"><button data-dec="${esc(i.sku)}">−</button><input value="${i.quantity}" readonly><button data-inc="${esc(i.sku)}">+</button></div><div style="font-weight:700;margin-top:8px">${fmt(i.p.price * i.quantity)}</div></div></div>`).join("")}
    </div>
    <aside class="summary"><h3 style="margin-top:0;font-family:var(--serif);font-size:26px">Récapitulatif</h3>
      <div class="line"><span>Sous-total</span><span>${fmt(sub)}</span></div>
      <div class="line"><span>Livraison</span><span>${ship ? fmt(ship) : "Offerte"}</span></div>
      ${ship ? `<div class="note">Plus que ${fmt(100 - sub)} pour la livraison offerte.</div>` : ""}
      <div class="line total"><span>Total</span><span>${fmt(sub + ship)}</span></div>
      <a class="btn btn-gold btn-block" style="margin-top:16px" href="#/commande" ${blocked ? 'onclick="return false" aria-disabled="true"' : ""}>${blocked ? "Retirez les produits indisponibles" : "Passer la commande"}</a>
    </aside></div></div>`;
  app.querySelectorAll("[data-rm]").forEach((b) => (b.onclick = () => { cart.set(b.dataset.rm, 0); cartPage(); }));
  app.querySelectorAll("[data-inc]").forEach((b) => (b.onclick = () => { const i = items.find((x) => x.sku === b.dataset.inc); cart.set(i.sku, Math.min(i.p.stock, i.quantity + 1)); cartPage(); }));
  app.querySelectorAll("[data-dec]").forEach((b) => (b.onclick = () => { const i = items.find((x) => x.sku === b.dataset.dec); cart.set(i.sku, i.quantity - 1); cartPage(); }));
}

async function checkoutPage() {
  const items = cart.load();
  if (!items.length) { location.hash = "#/panier"; return; }
  await loadProducts();
  const lines = items.map((i) => ({ ...i, p: products.find((x) => x.sku === i.sku) })).filter((i) => i.p);
  const sub = lines.reduce((s, i) => s + i.p.price * i.quantity, 0), ship = sub >= 100 ? 0 : 7;
  app.innerHTML = `<div class="wrap"><h1 class="page-title">Livraison et paiement</h1><div class="cart-layout">
    <form class="form" id="order">
      <div class="full"><label>Nom complet</label><input name="customer_name" required autocomplete="name" placeholder="Prénom et nom"></div>
      <div><label>E-mail</label><input name="email" type="email" required autocomplete="email" placeholder="vous@exemple.com"></div>
      <div><label>Téléphone</label><input name="phone" required autocomplete="tel" placeholder="+216 ..."></div>
      <div class="full"><label>Adresse</label><input name="address" required autocomplete="street-address" placeholder="Rue, numéro"></div>
      <div class="full"><label>Ville</label><input name="city" required autocomplete="address-level2" placeholder="Tunis, Sfax, Sousse..."></div>
      <div class="full"><label>Paiement</label><div class="pay"><input type="radio" checked style="width:auto"> <div><b>Paiement à la livraison</b><div class="note">Vous payez en espèces à la réception. (Le paiement en ligne n'est pas activé dans ce projet académique.)</div></div></div></div>
      <div class="full"><button class="btn btn-gold btn-block" id="pay">Confirmer la commande · ${fmt(sub + ship)}</button></div>
      <div class="full note" id="err" style="color:var(--red)"></div>
    </form>
    <aside class="summary"><h3 style="margin-top:0;font-family:var(--serif);font-size:26px">Votre commande</h3>
      ${lines.map((i) => `<div class="line"><span>${i.quantity} × ${esc(i.p.name)}</span><span>${fmt(i.p.price * i.quantity)}</span></div>`).join("")}
      <div class="line"><span>Livraison</span><span>${ship ? fmt(ship) : "Offerte"}</span></div>
      <div class="line total"><span>Total</span><span>${fmt(sub + ship)}</span></div>
    </aside></div></div>`;
  document.getElementById("order").onsubmit = async (e) => {
    e.preventDefault();
    const f = Object.fromEntries(new FormData(e.target)); const btn = document.getElementById("pay");
    btn.disabled = true; btn.textContent = "Validation…";
    try {
      const o = await api("/orders", { method: "POST", body: JSON.stringify({ ...f, items }) });
      cart.clear(); location.hash = "#/merci/" + o.order_number;
    } catch (err) {
      document.getElementById("err").textContent = err.message; btn.disabled = false; btn.textContent = "Réessayer";
    }
  };
}

async function thanksPage(num) {
  let o; try { o = await api("/orders/" + encodeURIComponent(num)); } catch { app.innerHTML = `<div class="wrap"><h1 class="page-title">Commande introuvable</h1></div>`; return; }
  app.innerHTML = `<div class="wrap success"><div class="check">✓</div>
    <h1 class="page-title" style="margin:0">Merci ${esc(o.customer_name.split(" ")[0])} !</h1>
    <p>Votre commande <b>${esc(o.order_number)}</b> est confirmée. Elle sera livrée à ${esc(o.city)} sous 48 à 72 h.</p>
    <div class="order-box">${o.items.map((i) => `<div class="row"><div><b>${i.quantity} × ${esc(i.name)}</b><div class="note">Lot ${esc(i.batch_id)}</div></div><a class="btn btn-line" href="/scan/${esc(i.batch_id)}" target="_blank">Traçabilité</a></div>`).join("")}
      <div class="row"><b>Total payé à la livraison</b><b>${fmt(o.total)}</b></div>
      <div class="row"><span>🎁 Points de fidélité gagnés</span><b>+${Math.floor(o.total)} points</b></div></div>
    <p class="note">Retrouvez vos points et vos commandes dans <a href="#/fidelite">votre espace fidélité</a> (100 points = 5 DT de remise).</p>
    <a class="btn btn-olive" href="#/">Continuer mes achats</a></div>`;
}

function tracePage() {
  app.innerHTML = `<div class="wrap prose"><h1 class="page-title">Notre traçabilité</h1>
    <p>Chaque bouteille OliveChain raconte son histoire. Cinq acteurs enregistrent chacun leur étape, et un système indépendant vérifie en permanence que tout est cohérent.</p>
    <div class="steps" style="margin:40px 0">
      ${[["L'agriculteur", "déclare sa récolte : verger, variété, kilos d'olives"], ["Le moulin", "presse les olives et déclare les litres d'huile obtenus"], ["Le laboratoire", "mesure l'acidité et certifie la catégorie"], ["L'embouteilleur", "crée le lot et imprime le QR code"], ["Vous", "scannez la bouteille et vérifiez tout"]]
        .map(([b, s]) => `<div class="step"><b>${b}</b><span>${s}</span></div>`).join("")}
    </div>
    <h2 style="font-family:var(--serif);font-size:36px;color:var(--olive-deep)">Protection contre la fraude</h2>
    <p>500 kg d'olives donnent environ 100 litres d'huile. Si un moulin déclare beaucoup plus, ou si un embouteilleur met en bouteille plus d'huile que ce qui a été pressé, notre système le détecte immédiatement : le lot est bloqué, <b>retiré automatiquement de la boutique</b>, et l'autorité de contrôle est alertée.</p>
    <a class="btn btn-gold" href="#/verifier">Vérifier une bouteille</a></div>`;
}

function verifyPage() {
  app.innerHTML = `<div class="wrap prose"><h1 class="page-title">Vérifier une bouteille</h1>
    <p>Scannez le QR code de l'étiquette avec l'appareil photo de votre téléphone, ou saisissez le numéro de lot ci-dessous.</p>
    <div class="band" style="grid-template-columns:1fr"><form class="verify-form" id="verify"><input name="lot" placeholder="Ex. OC-1A2B3C4D" aria-label="Numéro de lot"><button class="btn btn-gold">Vérifier</button></form></div></div>`;
  document.getElementById("verify").onsubmit = (e) => { e.preventDefault(); const v = e.target.lot.value.trim(); if (v) location.href = "/scan/" + encodeURIComponent(v); };
}

/* ---------------- Espace fidélité (données du CRM, service Customer) ---------------- */
const SEGMENT = { PROSPECT: "Prospect", NOUVEAU: "Nouveau client", REGULIER: "Client régulier", FIDELE: "Client fidèle", VIP: "Client VIP" };
function loyaltyPage() {
  app.innerHTML = `<div class="wrap prose"><h1 class="page-title">Mon espace fidélité</h1>
    <p>Chaque dinar dépensé vous rapporte 1 point. 100 points = 5 DT de remise sur votre prochaine commande.</p>
    <div class="band" style="grid-template-columns:1fr"><form class="verify-form" id="loyalty"><input name="email" type="email" placeholder="Votre e-mail de commande" aria-label="E-mail"><button class="btn btn-gold">Voir mes points</button></form></div>
    <div id="loyalty-out"></div><div style="height:60px"></div></div>`;
  document.getElementById("loyalty").onsubmit = async (e) => {
    e.preventDefault();
    const out = document.getElementById("loyalty-out");
    try {
      const c = await api("/fidelite?email=" + encodeURIComponent(e.target.email.value.trim()));
      out.innerHTML = `<div class="order-box" style="margin-top:24px">
        <div class="row"><b>Bonjour ${esc(c.first_name)}</b><b>${esc(SEGMENT[c.segment] || c.segment)}</b></div>
        <div class="row"><span>Points de fidélité</span><b>${c.loyalty_points} points (${fmt(Math.floor(c.loyalty_points / 100) * 5)} de remise)</b></div>
        <div class="row"><span>Commandes</span><b>${c.orders_count} · ${fmt(c.total_spent)}</b></div>
        ${c.favorite_variety ? `<div class="row"><span>Votre variété préférée</span><b>${esc(c.favorite_variety)}</b></div>` : ""}
        ${c.recall ? `<div class="row" style="color:#b3261e"><b>⚠ Une bouteille que vous avez achetée a été rappelée : notre service client va vous contacter.</b></div>` : ""}
        ${c.orders.map((o) => `<div class="row"><div><b>${esc(o.order_number)}</b><div class="note">${esc(o.date.slice(0, 10))}</div></div><span>${fmt(o.total)} · +${o.points} pts</span></div>`).join("")}
      </div>`;
    } catch (err) { out.innerHTML = `<div class="empty" style="margin-top:24px">${esc(err.message)}</div>`; }
  };
}

/* ---------------- Routeur ---------------- */
async function route() {
  const h = location.hash || "#/";
  if (h.startsWith("#nos-huiles")) return;
  window.scrollTo(0, 0);
  document.querySelectorAll(".nav a").forEach((a) => a.classList.toggle("active", a.getAttribute("href") === h));
  const [, page, arg] = h.split("/");
  if (page === "produit") return productPage(arg);
  if (page === "panier") return cartPage();
  if (page === "commande") return checkoutPage();
  if (page === "merci") return thanksPage(arg);
  if (page === "tracabilite") return tracePage();
  if (page === "verifier") return verifyPage();
  if (page === "fidelite") return loyaltyPage();
  return home();
}
document.addEventListener("click", (e) => {
  const add = e.target.closest("[data-add]");
  if (add) { const p = products.find((x) => x.sku === add.dataset.add); if (p) cart.add(p, 1); }
  const chip = e.target.closest("[data-f]");
  if (chip) {
    if (chip.dataset.f === "all") filter = { variety: null, region: null };
    else filter = { ...filter, [chip.dataset.f]: filter[chip.dataset.f] === chip.dataset.v ? null : chip.dataset.v };
    renderGrid();
  }
});
window.addEventListener("hashchange", route);
// Le catalogue se met à jour tout seul : un lot frauduleux disparaît de la vente en direct
setInterval(async () => { if (document.getElementById("grid")) { await loadProducts(); renderGrid(); } }, 8000);
// La fiche produit et le panier aussi : si un produit est retiré (fraude), la page se met à jour toute seule
let liveSig = "";
setInterval(async () => {
  const [, page, arg] = (location.hash || "#/").split("/");
  let skus = [];
  if (page === "produit" && arg) skus = [arg];
  else if (page === "panier") skus = cart.load().map((i) => i.sku);
  else { liveSig = ""; return; }
  const sig = page + ":" + (await Promise.all(skus.map((k) => api("/products/" + encodeURIComponent(k)).then((p) => p.status + p.stock, () => "x")))).join(",");
  if (liveSig && sig !== liveSig) { if (page === "produit") productPage(arg); else cartPage(); }
  liveSig = sig;
}, 3000);
cart.badge();
route();
