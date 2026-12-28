"use strict";
const D = window.DATA || {};
const $ = (s, el = document) => el.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const fmt = (v, d = 2) => v == null ? "–" : Number(v).toLocaleString("en-IN", {maximumFractionDigits: d, minimumFractionDigits: d});
const pct = v => v == null ? "–" : `<span class="${v > 0 ? "up" : v < 0 ? "down" : ""}">${v > 0 ? "+" : ""}${fmt(v)}%</span>`;
const day = s => new Date(s.slice(0, 10) + "T00:00:00").toLocaleDateString("en-IN", {day: "numeric", month: "short", year: "2-digit"});
const when = s => new Date(s).toLocaleString("en-IN", {day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "Asia/Kolkata"});
const store = {
  get: (k, d) => { try { return JSON.parse(localStorage.getItem("imt_" + k)) ?? d; } catch { return d; } },
  set: (k, v) => localStorage.setItem("imt_" + k, JSON.stringify(v)),
};

// Broker reports become items too, so search, saving and the watchlist work on them
const BROKER = (D.brokers || []).map(([date, company, broker, action, price, target, title, link]) => ({
  id: "br" + link.split("/").pop(), title: `${company}: ${broker}${action ? ` says ${action}` : ""}`,
  summary: [title, target ? `Target ₹${target}` : "", price ? `price at report ₹${price}` : ""].filter(Boolean).join(" · "),
  link, src: broker, cat: "Broker report", date: date + "T12:00:00+05:30"}));
const ITEMS = [...(D.filings || []), ...(D.policy || []), ...(D.news || []), ...BROKER];
const BY_ID = Object.fromEntries(ITEMS.map(i => [i.id, i]));
const state = {index: "Nifty 50", range: 365, years: 10, sector: "changes", days: 3, tier: "act", trendView: "industry", kind: "deep", industry: "All", hideRoutine: true, q: "", cat: "All", src: "All", watchOnly: false, limit: 60};

/* ---------- charts ---------- */
const charts = [];
function chartBox(draw) {
  const id = "c" + charts.length;
  charts.push({id, draw});
  return `<div id="${id}"></div>`;
}
function drawCharts() {
  for (const c of charts) { const el = document.getElementById(c.id); if (el) c.draw(el, Math.max(el.clientWidth, 260)); }
}
function tip(e, htmlText) {
  const t = $("#tip");
  if (!e) { t.hidden = true; return; }
  t.hidden = false; t.innerHTML = htmlText;
  const x = Math.min(e.clientX + 14, innerWidth - t.offsetWidth - 8);
  t.style.left = x + "px"; t.style.top = Math.max(8, e.clientY - t.offsetHeight - 10) + "px";
}
function ticks(min, max, n = 4) {
  if (min === max) { min -= 1; max += 1; }
  const raw = (max - min) / n, mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].find(m => m * mag >= raw) * mag;
  const out = [];
  for (let v = Math.floor(min / step) * step; v < max + step; v += step) out.push(+v.toFixed(8));
  return out;
}
const short = v => Math.abs(v) >= 1000 ? (v / 1000).toLocaleString("en-IN", {maximumFractionDigits: 1}) + "k" : +v.toFixed(2) + "";

// series: [{name, color, points: [[xLabel, value]]}], all sharing the same x labels
function lineChart(series, {height = 230, digits = 2, label = day} = {}) {
  const table = () => {
    const rows = series[0].points.map((p, i) => `<tr><td>${esc(label(p[0]))}</td>${series.map(s => `<td>${fmt(s.points[i]?.[1], digits)}</td>`).join("")}</tr>`).reverse().slice(0, 300);
    return `<details><summary>Table view</summary><div class="scroll"><table><tr><th>Date</th>${series.map(s => `<th>${esc(s.name)}</th>`).join("")}</tr>${rows.join("")}</table></div></details>`;
  };
  if (!series[0]?.points.length) return `<p class="muted">No data yet.</p>`;
  const legend = series.length > 1 ? `<div class="legend">${series.map(s => `<span><i style="background:${s.color}"></i>${esc(s.name)}</span>`).join("")}</div>` : "";
  return legend + chartBox((el, w) => {
    const all = series.flatMap(s => s.points.map(p => p[1])).filter(v => v != null);
    const t = ticks(Math.min(...all), Math.max(...all)), lo = t[0], hi = t.at(-1);
    const L = 44, R = 8, T = 8, B = 20, n = series[0].points.length;
    const x = i => L + (n === 1 ? .5 : i / (n - 1)) * (w - L - R);
    const y = v => T + (1 - (v - lo) / (hi - lo)) * (height - T - B);
    const grid = t.map(v => `<line x1="${L}" x2="${w - R}" y1="${y(v)}" y2="${y(v)}" stroke="var(--line)"/><text x="${L - 6}" y="${y(v) + 4}" text-anchor="end">${short(v)}</text>`).join("");
    const xs = [0, Math.floor((n - 1) / 2), n - 1].filter((v, i, a) => a.indexOf(v) === i)
      .map((i, k, a) => `<text x="${x(i)}" y="${height - 4}" text-anchor="${k === 0 ? "start" : k === a.length - 1 ? "end" : "middle"}">${esc(label(series[0].points[i][0]))}</text>`).join("");
    const paths = series.map(s => {
      let d = "", pen = "M";
      s.points.forEach((p, i) => { if (p[1] == null) { pen = "M"; return; } d += `${pen}${x(i).toFixed(1)} ${y(p[1]).toFixed(1)}`; pen = "L"; });
      return `<path d="${d}" fill="none" stroke="${s.color}" stroke-width="2" stroke-linejoin="round"/>` + (n === 1 ? `<circle cx="${x(0)}" cy="${y(s.points[0][1])}" r="4" fill="${s.color}"/>` : "");
    }).join("");
    el.innerHTML = `<svg viewBox="0 0 ${w} ${height}" height="${height}" role="img" aria-label="${esc(series.map(s => s.name).join(", "))}">${grid}${xs}${paths}<line class="x" y1="${T}" y2="${height - B}" stroke="var(--muted)" visibility="hidden"/><rect x="${L}" y="0" width="${w - L - R}" height="${height}" fill="transparent"/></svg>`;
    const svg = $("svg", el), cross = $(".x", el);
    svg.onpointermove = e => {
      const px = (e.clientX - svg.getBoundingClientRect().left) * (w / svg.getBoundingClientRect().width);
      const i = Math.max(0, Math.min(n - 1, Math.round((px - L) / (w - L - R) * (n - 1))));
      cross.setAttribute("x1", x(i)); cross.setAttribute("x2", x(i)); cross.setAttribute("visibility", "visible");
      tip(e, `<b>${esc(label(series[0].points[i][0]))}</b><br>` + series.map(s => `${esc(s.name)}: ${fmt(s.points[i]?.[1], digits)}`).join("<br>"));
    };
    svg.onpointerleave = () => { cross.setAttribute("visibility", "hidden"); tip(); };
  }) + table();
}

// rows: [[name, value]] drawn as horizontal bars around zero
function barChart(rows, suffix = "%") {
  return chartBox((el, w) => {
    const h = 22, L = Math.min(170, w * .42), R = 62;
    const lo = Math.min(0, ...rows.map(r => r[1])), hi = Math.max(0, ...rows.map(r => r[1]));
    const x = v => L + (v - lo) / (hi - lo || 1) * (w - L - R);
    el.innerHTML = `<svg viewBox="0 0 ${w} ${rows.length * h}" height="${rows.length * h}">` + rows.map((r, i) => {
      const [name, v] = r, y = i * h + 4, a = x(Math.min(0, v)), b = x(Math.max(0, v));
      return `<g data-t="${esc(name)}: ${fmt(v)}${suffix}"><rect x="0" y="${i * h}" width="${w}" height="${h}" fill="transparent"/><text x="0" y="${y + 11}">${esc(name)}</text><rect x="${a}" y="${y}" width="${Math.max(b - a, 1)}" height="14" rx="3" fill="${v >= 0 ? "var(--up)" : "var(--down)"}"/><text x="${w}" y="${y + 11}" text-anchor="end">${v > 0 ? "+" : ""}${fmt(v)}${suffix}</text></g>`;
    }).join("") + `<line x1="${x(0)}" x2="${x(0)}" y1="0" y2="${rows.length * h}" stroke="var(--muted)"/></svg>`;
    el.querySelectorAll("g").forEach(g => { g.onpointermove = e => tip(e, esc(g.dataset.t)); g.onpointerleave = () => tip(); });
  });
}

/* ---------- shared pieces ---------- */
// A rate holds until it is changed, so fill the weeks between changes to keep the time axis even
function weekly(changes) {
  const out = [], end = Date.parse(D.meta.updated.slice(0, 10));
  let i = 0;
  for (let t = Date.parse(changes[0][0]); ; t = Math.min(t + 7 * 864e5, end)) {
    const date = new Date(t).toISOString().slice(0, 10);
    while (i + 1 < changes.length && changes[i + 1][0] <= date) i++;
    out.push([date, changes[i][1]]);
    if (t >= end) return out;
  }
}
const series = name => D.indices?.[name] || [];
const since = (rows, days) => {
  if (!rows.length) return rows;
  const cut = new Date(new Date(rows.at(-1)[0]) - days * 864e5).toISOString().slice(0, 10);
  return rows.filter(r => r[0] >= cut);
};
const change = (rows, days) => {
  const w = since(rows, days);
  return w.length > 1 ? (w.at(-1)[1] / w[0][1] - 1) * 100 : null;
};
const card = (title, body, note = "") => `<section class="card"><h3>${title}</h3>${note ? `<div class="muted small">${note}</div>` : ""}${body}</section>`;
const srcLink = (url, name) => `Source: <a href="${esc(url)}" target="_blank" rel="noopener">${esc(name)}</a>`;
const NSE_IDX = () => srcLink("https://www.niftyindices.com/reports/daily-reports", "NSE daily index file");

const saved = () => store.get("saved", {});
// Which listed companies sit in the sector a policy item touches
function impact(i) {
  if (!i.change || !i.sector) return "";
  const all = D.companies || {};
  const names = (i.symbols ? i.symbols.filter(s => all[s])
    : Object.keys(all).filter(s => all[s][1] === i.sector && all[s][2]).slice(0, 8)).map(s => companyLink(s, all[s][0]));
  if (!names.length) return "";
  return `<p class="impact"><b>${esc(i.theme || i.sector)}</b> · ${i.symbols ? "Companies exposed" : "Large companies in this sector"}: ${names.join(", ")}${i.sides ? `. ${esc(i.sides)}` : ""}</p>`;
}

function itemRow(i, withNote = false) {
  const s = saved()[i.id];
  return `<div class="item"><button class="star" data-star="${esc(i.id)}" aria-label="${s ? "Remove from saved" : "Save"}">${s ? "★" : "☆"}</button><div>
    <a class="title" href="${esc(/^https?:/.test(i.link) ? i.link : "#")}" target="_blank" rel="noopener">${esc(i.title)}</a>
    <div class="muted small">${esc(i.src)} · ${esc(i.cat)} · ${i.cat === "Broker report" ? day(i.date) : when(i.date)}${i.official ? " · official" : ""}</div>
    ${i.summary ? `<p>${esc(i.summary)}</p>` : ""}
    ${impact(i)}
    ${withNote ? `<textarea class="note" rows="2" data-note="${esc(i.id)}" placeholder="Your note">${esc(s?.note)}</textarea>` : ""}
  </div></div>`;
}
const list = (items, empty = "Nothing here yet.") => items.length ? items.map(i => itemRow(i)).join("") : `<p class="muted">${empty}</p>`;

const watch = () => store.get("watch", []);
const watched = text => watch().some(w => text.toLowerCase().includes(w.toLowerCase()));

/* ---------- pages ---------- */
const PAPERWORK = /trading window|newspaper (publication|advertisement)|copy of newspaper|loss of share|duplicate share|share certificate|investor grievance|depositories and participants|regulation 74|compliance certificate|book closure|closure of register|loss\/ ?duplicate|cessation of rta|certificate under sebi/i;
function overview() {
  const rate = D.rates?.at(-1) || {};
  const tile = (label, value, sub) => `<div class="card tile"><span class="muted small">${label}</span><b>${value}</b><span class="small">${sub}</span></div>`;
  const idx = n => { const r = series(n).at(-1); return r ? tile(n.replace("NIFTY", "Nifty"), fmt(r[1]), `${pct(r[2])} · ${day(r[0])}`) : ""; };
  const rbi = (k, label, suffix = "%", d = 2) => rate[k] == null ? "" : tile(label, (suffix === "₹" ? "₹" : "") + fmt(rate[k], d) + (suffix === "%" ? "%" : ""), `<span class="muted">RBI, ${day(rate.date)}</span>`);
  const cmp = ["Nifty 50", "NIFTY Midcap 100", "NIFTY Smallcap 100"].map((n, k) => {
    const rows = since(series(n), 365);
    return {name: n.replace("NIFTY ", "").replace("Nifty 50", "Nifty 50"), color: `var(--s${k + 1})`, points: rows.map(r => [r[0], r[1] / rows[0][1] * 100])};
  });
  const latest = (arr, n = 7) => (arr || []).slice(0, n);
  const results = (D.filings || []).filter(i => watched(i.title)).slice(0, 8);
  return `<div class="tiles">${["Nifty 50", "Nifty Bank", "NIFTY Midcap 100", "NIFTY Smallcap 100", "India VIX"].map(idx).join("")}
    ${rbi("repo", "Policy repo rate")}${rbi("usdinr", "US dollar", "₹")}${rbi("gs10", "10-year G-sec (6.94% 2036)", "%", 3)}</div>
  <h2>The market at a glance</h2><div class="grid">
    ${card("One year, rebased to 100", lineChart(cmp, {digits: 1}), NSE_IDX())}
    ${card("Advances minus declines", lineChart([{name: "Net advances", color: "var(--s1)", points: (D.breadth || []).map(b => [b[0], b[1] - b[2]])}], {digits: 0}), "NSE main-board (EQ series) stocks")}
  </div>
  <h2>What matters now</h2><div class="card">${ranked(1).filter(r => r.tier === "act").slice(0, 8).map(signalRow).join("") || `<p class="muted">Nothing has reached "Act on" in the last 24 hours.</p>`}<p class="small"><a href="#signal">All signals</a></p></div>
  ${watch().length ? `<h2>Your watchlist</h2><div class="card">${list(results, "No recent filings from your watchlist.")}</div>` : ""}
  <h2>Latest</h2><div class="grid">
    ${card("RBI", list(latest((D.policy || []).filter(i => i.src === "RBI"))))}
    ${card("Company announcements", list(latest(D.filings)))}
    ${card("News and opinion", list(latest(D.news), "No media items yet. See the Sources page."))}
  </div>`;
}

function markets() {
  const names = Object.keys(D.indices || {});
  const rows = since(series(state.index), state.range);
  const line = (col, name) => lineChart([{name, color: "var(--s1)", points: rows.map(r => [r[0], r[col]])}]);
  const ranges = [[31, "1M"], [92, "3M"], [183, "6M"], [365, "1Y"], [1100, "3Y"]];
  const perf = names.filter(n => n !== "India VIX");
  const bars = days => perf.map(n => [n.replace(/^nifty /i, ""), days === 1 ? series(n).at(-1)?.[2] : change(series(n), days)]).filter(r => r[1] != null).sort((a, b) => b[1] - a[1]);
  const mv = D.movers || {gainers: [], losers: [], active: []};
  const stockTable = arr => `<div class="scroll"><table><tr><th>Symbol</th><th>Close ₹</th><th>Change</th><th>Turnover ₹ cr</th><th>Delivery %</th></tr>${arr.map(s => `<tr><td>${companyLink(s[0], s[0])}</td><td>${fmt(s[1])}</td><td>${pct(s[2])}</td><td>${fmt(s[3], 0)}</td><td>${fmt(s[4], 1)}</td></tr>`).join("")}</table></div>`;
  const bhav = srcLink("https://www.nseindia.com/all-reports", "NSE daily price file") + (mv.date ? ` · ${day(mv.date)}` : "");
  return `<div class="controls"><select id="index" aria-label="Index">${names.map(n => `<option ${n === state.index ? "selected" : ""}>${esc(n)}</option>`).join("")}</select>
    ${ranges.map(r => `<button data-range="${r[0]}" class="${state.range === r[0] ? "on" : ""}">${r[1]}</button>`).join("")}</div>
  <div class="grid">${card(`${esc(state.index)} close`, line(1, state.index), NSE_IDX())}
    ${state.index === "India VIX" ? "" : card("Price to earnings", line(3, "P/E"), NSE_IDX()) + card("Price to book", line(4, "P/B"), NSE_IDX()) + card("Dividend yield %", line(5, "Dividend yield"), NSE_IDX())}</div>
  <h2>Sectors and segments</h2><div class="grid">${card("Last session", barChart(bars(1)))}${card("One month", barChart(bars(31)))}${card("One year", barChart(bars(365)))}</div>
  <h2>Breadth and activity</h2><div class="grid">
    ${card("Share of stocks advancing %", lineChart([{name: "Advancing %", color: "var(--s1)", points: (D.breadth || []).map(b => [b[0], b[1] / (b[1] + b[2] + b[3]) * 100])}], {digits: 1}), bhav)}
    ${card("Cash market turnover ₹ crore", lineChart([{name: "Turnover", color: "var(--s1)", points: (D.breadth || []).map(b => [b[0], b[4]])}], {digits: 0}), "EQ series only")}</div>
  <h2>Stocks</h2><div class="grid">${card("Top gainers", stockTable(mv.gainers), "At least ₹10 crore traded · " + bhav)}${card("Top losers", stockTable(mv.losers), bhav)}${card("Most traded", stockTable(mv.active), bhav)}</div>
  <h2>Bulk and block deals</h2><div class="card"><div class="scroll" style="max-height:420px"><table><tr><th>Date</th><th class="l">Type</th><th class="l">Symbol</th><th class="l">Client</th><th class="l">Side</th><th>Quantity</th><th>Price ₹</th></tr>
    ${(D.deals || []).slice(0, 300).map(d => `<tr><td>${day(d[0])}</td><td class="l">${esc(d[1])}</td><td class="l">${companyLink(d[2], d[2])}</td><td class="l">${esc(d[3])}</td><td class="l">${esc(d[4])}</td><td>${fmt(d[5], 0)}</td><td>${fmt(d[6])}</td></tr>`).join("")}</table></div>
    <div class="muted small">${srcLink("https://www.nseindia.com/report-detail/display-bulk-and-block-deals", "NSE bulk and block deals")}</div></div>`;
}

function feedPage(items, {filings = false} = {}) {
  const cats = ["All", ...new Set(items.map(i => i.cat))];
  const srcs = ["All", ...new Set(items.map(i => i.src))];
  return `${filings ? `<div class="card" style="margin-bottom:12px"><h3>Watchlist</h3><div class="controls" style="margin:8px 0 0">
      ${watch().map(w => `<button data-unwatch="${esc(w)}" title="Remove">${esc(w)} ✕</button>`).join("")}
      <form id="addwatch" class="controls" style="margin:0"><input name="w" placeholder="Company name, e.g. Infosys" required><button>Add</button></form></div></div>` : ""}
  <div class="controls"><input type="search" id="q" placeholder="Search headlines and summaries" value="${esc(state.q)}">
    <select id="src" aria-label="Publisher">${srcs.map(s => `<option ${s === state.src ? "selected" : ""}>${esc(s)}</option>`).join("")}</select>
    ${filings ? `<button id="watchonly" class="${state.watchOnly ? "on" : ""}">Watchlist only</button>
    <button id="routine" class="${state.hideRoutine ? "on" : ""}">Hide routine paperwork</button>` : ""}</div>
  <div class="controls">${cats.map(c => `<button data-cat="${esc(c)}" class="${state.cat === c ? "on" : ""}">${esc(c)}</button>`).join("")}</div>
  <div class="card" id="results"></div>`;
}
function fillResults(items) {
  if (page() === "signal") return fillSignal();
  const q = state.q.toLowerCase();
  const hit = items.filter(i => (page() === "policy" ? inView(i) : page() === "research" ? inResearch(i) : state.cat === "All" || i.cat === state.cat) && (state.src === "All" || page() === "research" || i.src === state.src)
    && (!q || (i.title + " " + i.summary).toLowerCase().includes(q)) && (!state.watchOnly || watched(i.title))
    && !(page() === "filings" && state.hideRoutine && PAPERWORK.test(i.summary)));
  $("#results").innerHTML = `<div class="muted small">${hit.length} items</div>` + list(hit.slice(0, state.limit), "No matches.")
    + (hit.length > state.limit ? `<button id="more">Show more</button>` : "");
}

// Regulator and government items, plus press reports of policy changes
const policyItems = () => [...(D.policy || []), ...(D.news || []).filter(i => i.change)].sort((a, b) => b.date.localeCompare(a.date));
const VIEWS = {changes: "All policy changes", everything: "Everything, including routine notices"};
const inView = i => state.sector === "everything" ? true : state.sector === "changes" ? i.change : i.sector === state.sector && !i.routine;

function policyPage() {
  const items = policyItems(), srcs = ["All", ...new Set(items.map(i => i.src))];
  const count = {};
  for (const i of items) if (i.sector && !i.routine) count[i.sector] = (count[i.sector] || 0) + 1;
  const chip = (key, label) => `<button data-sector="${esc(key)}" class="${state.sector === key ? "on" : ""}">${esc(label)}</button>`;
  return `<div class="controls"><input type="search" id="q" placeholder="Search policy items" value="${esc(state.q)}">
    <select id="src" aria-label="Publisher">${srcs.map(s => `<option ${s === state.src ? "selected" : ""}>${esc(s)}</option>`).join("")}</select></div>
  <div class="controls">${Object.entries(VIEWS).map(v => chip(...v)).join("")}</div>
  <div class="controls">${Object.keys(count).sort().map(s => chip(s, `${s} (${count[s]})`)).join("")}</div>
  <p class="muted small">Sectors and companies are matched by keywords and NSE's industry list. They show who is exposed, not whether the change helps or hurts them; read the source.</p>
  <div class="card" id="results"></div>`;
}
const pageItems = () => page() === "policy" ? policyItems() : page() === "research" ? researchItems() : D[page()] || [];

/* ---------- research: what was written about which company or sector ---------- */
const DEEP = "Company and sector research";
const RESEARCH_CATS = [DEEP, "Economists & newsletters", "Fund house views", "Videos"];
const COMPANY_DOC = /investor presentation|analysts?\b.*\bmeet|institutional investor|con\.? ?call|transcript|credit rating/i;
const escapeRe = s => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
// What headlines call the companies whose listed names they rarely print in full
const ALIASES = {
  RELIANCE: "RIL", SBIN: "SBI|State Bank of India", TCS: "TCS", INFY: "Infosys", HINDUNILVR: "HUL|Hindustan Unilever",
  LT: "L&T|Larsen & Toubro", "M&M": "M&M|Mahindra & Mahindra", MARUTI: "Maruti", HCLTECH: "HCLTech|HCL Tech",
  SUNPHARMA: "Sun Pharma", ULTRACEMCO: "UltraTech", BHARTIARTL: "Airtel", KOTAKBANK: "Kotak Bank|Kotak Mahindra Bank",
  ONGC: "ONGC", IOC: "IndianOil|IOCL", BPCL: "BPCL", HINDPETRO: "HPCL", NTPC: "NTPC", ADANIENT: "Adani Enterprises",
  ADANIPORTS: "Adani Ports", TMPV: "Tata Motors", TATASTEEL: "Tata Steel", BAJFINANCE: "Bajaj Finance",
  INDIGO: "IndiGo", ETERNAL: "Eternal|Zomato", PAYTM: "Paytm", DRREDDY: "Dr Reddy's|Dr. Reddy's", LICI: "LIC",
  HAL: "HAL", BEL: "BEL", COALINDIA: "Coal India", POWERGRID: "Power Grid", JSWSTEEL: "JSW Steel",
};
const NAMES = Object.entries(D.companies || {}).filter(([, c]) => c[1])
  .map(([symbol, c]) => ({symbol, name: c[0], sector: c[1], re: new RegExp(`(^|[^A-Za-z])${escapeRe(c[0])}(?![A-Za-z])`, "i"),
    short: ALIASES[symbol] && new RegExp(`(^|[^A-Za-z&])(${ALIASES[symbol]})(?![A-Za-z&])`)}));  // short names must match case
const found = {};
const mentions = i => found[i.id] ||= NAMES.filter(n => n.re.test(`${i.title} ${i.summary}`) || n.short?.test(`${i.title} ${i.summary}`));
const sectorsOf = i => new Set([...mentions(i).map(n => n.sector), i.sector].filter(s => s && s !== "Other"));
const KINDS = {
  deep: ["Company and sector research", () => (D.news || []).filter(i => i.cat === DEEP)],
  broker: ["Broker reports", () => BROKER],
  views: ["Views and outlook", () => (D.news || []).filter(i => i.cat !== DEEP && RESEARCH_CATS.includes(i.cat))],
  news: ["Company news and columns", () => (D.news || []).filter(i => !RESEARCH_CATS.includes(i.cat) && mentions(i).length)],
  docs: ["Company documents", () => (D.filings || []).filter(i => COMPANY_DOC.test(`${i.title} ${i.summary}`))],
};
const researchItems = () => KINDS[state.kind][1]();
const inResearch = i => (state.industry === "All" || sectorsOf(i).has(state.industry)) && (!state.watchOnly || watched(`${i.title} ${i.summary}`));

function researchPage() {
  const industries = ["All", ...[...new Set(researchItems().flatMap(i => [...sectorsOf(i)]))].sort()];
  if (!industries.includes(state.industry)) industries.push(state.industry);
  const links = (D.meta?.directory || []).filter(d => ["Fund house views", "Economists and research", "On X", "Research"].includes(d[0]));
  return `<div class="controls">${Object.entries(KINDS).map(([k, v]) => `<button data-kind="${k}" class="${state.kind === k ? "on" : ""}">${v[0]}</button>`).join("")}</div>
  <div class="controls"><input type="search" id="q" placeholder="Search a company, sector or topic" value="${esc(state.q)}">
    <select id="industry" aria-label="Sector">${industries.map(s => `<option ${s === state.industry ? "selected" : ""}>${esc(s)}</option>`).join("")}</select>
    <button id="watchonly" class="${state.watchOnly ? "on" : ""}">Watchlist only</button></div>
  <div class="card" id="results"></div>
  <h2>Read at the source</h2><div class="card"><ul>${links.map(d => `<li><a href="${esc(d[2])}" target="_blank" rel="noopener">${esc(d[1])}</a> <span class="muted small">${esc(d[0])}</span></li>`).join("")}</ul>
  <div class="muted small">Save any report, post or video you find with Saved → Add your own link.</div></div>`;
}

/* ---------- signal ---------- */
const TIERS = {act: "Act on", know: "Worth knowing", rest: "Everything else"};
const votes = () => store.get("votes", {});
const kindOf = i => i.cat === "Broker report" ? "broker" : (D.filings || []).includes(i) ? "filing"
  : RESEARCH_CATS.includes(i.cat) ? "research" : (D.policy || []).includes(i) ? "policy" : "news";
const largeNames = new Set(Object.values(D.companies || {}).filter(c => c[2]).map(c => c[0]));
let storyCache;
const stories = () => storyCache ||= groupStories([...ITEMS].sort((a, b) => b.date.localeCompare(a.date)))
  .map(s => ({item: s.item, outlets: s.sources.size, kind: kindOf(s.item)}));

// Companies often file the same event several times; keep the best-ranked one
const onePerCompanyEvent = seen => r => {
  if (!(D.filings || []).includes(r.item)) return true;
  const key = `${r.item.title}|${r.why[0]}`;
  return !seen.has(key) && !!seen.add(key);
};

// Every story in the period, scored; the watchlist and your votes can change between calls
function ranked(days) {
  const since = Date.parse(D.meta?.updated || new Date()) - days * 864e5;
  const mine = votes(), bySource = {};
  for (const v of Object.values(mine)) bySource[v.src] = (bySource[v.src] || 0) + v.v;
  return stories().filter(s => Date.parse(s.item.date) >= since).map(({item, outlets, kind}) => ({item, ...scoreItem(item, {
    kind, outlets, largeCompany: mentions(item).some(n => largeNames.has(n.name)),
    watched: watched(`${item.title} ${item.summary}`), vote: mine[item.id]?.v || 0, sourceVotes: bySource[item.src] || 0,
  })})).sort((a, b) => b.score - a.score || b.item.date.localeCompare(a.item.date))
    .filter(onePerCompanyEvent(new Set()));
}

function signalRow(r) {
  const v = votes()[r.item.id]?.v || 0;
  const vote = (value, label) => `<button class="small ${v === value ? "on" : ""}" data-vote="${value}" data-id="${esc(r.item.id)}">${label}</button>`;
  return `<div class="ranked">${itemRow(r.item)}<div class="why small muted"><span>${esc(r.why.join(" · ") || "Nothing marks it as important")}</span><span>${vote(1, "Useful")} ${vote(-1, "Noise")}</span></div></div>`;
}

function signalPage() {
  return `<div class="controls">${[[1, "24 hours"], [3, "3 days"], [7, "7 days"]].map(d => `<button data-days="${d[0]}" class="${state.days === d[0] ? "on" : ""}">${d[1]}</button>`).join("")}
    <input type="search" id="q" placeholder="Search" value="${esc(state.q)}"></div>
  <div class="controls" id="tiers"></div>
  <p class="muted small">Ranked by fixed rules, not judgement: each item shows why it landed here, and nothing is deleted. Add companies to your watchlist on Company filings to lift them. Your Useful and Noise marks stay in this browser.</p>
  <div class="card" id="results"></div>`;
}
function fillSignal() {
  const q = state.q.toLowerCase();
  const all = ranked(state.days).filter(r => !q || `${r.item.title} ${r.item.summary}`.toLowerCase().includes(q));
  $("#tiers").innerHTML = Object.entries(TIERS).map(([k, label]) => `<button data-tier="${k}" class="${state.tier === k ? "on" : ""}">${label} (${all.filter(r => r.tier === k).length})</button>`).join("");
  const hit = all.filter(r => r.tier === state.tier);
  $("#results").innerHTML = (hit.length ? hit.slice(0, state.limit).map(signalRow).join("") : `<p class="muted">Nothing at this level in this period.</p>`)
    + (hit.length > state.limit ? `<button id="more">Show more</button>` : "");
}

function indicatorsPage() {
  const h = D.heatmap;
  if (!h?.tables?.length) return `<p class="muted">The indicator tables have not been collected yet.</p>`;
  const issue = new Date(h.issue + "-01T00:00:00").toLocaleDateString("en-IN", {month: "long", year: "numeric"});
  return `<h2>High-frequency indicators</h2>
  <p class="muted">The Reserve Bank's own heatmaps from its ${issue} Bulletin, shown as published. Green is each series' stronger months, red its weaker ones.
  Tap a table to open it full size. ${srcLink(h.url, "RBI, State of the Economy")}.</p>
  ${h.tables.map(t => `<div class="card heat"><a href="data/heatmap/${esc(t.file)}" target="_blank" rel="noopener"><img src="data/heatmap/${esc(t.file)}" alt="${esc(t.title)}"></a></div>`).join("")}
  <p class="muted small">Figures are compiled by RBI from the sources printed under each table. The PMI readings belong to S&amp;P Global.</p>`;
}

function economy() {
  const year = y => String(y);
  const cards = Object.values(D.macro || {}).map(m => {
    const last = m.points.at(-1);
    return card(`${esc(m.title)} <span class="muted">(${esc(m.unit)})</span>`,
      `<div class="tile"><b>${fmt(last[1])}</b></div>` + lineChart([{name: m.title, color: "var(--s1)", points: m.points}], {label: year, height: 180}),
      `${last[0]} · ${srcLink(m.url, "World Bank")}`);
  }).join("");
  const latest = D.rates?.at(-1) || {};
  const hist = key => {
    const h = D.history?.[key];
    if (!h) return "";
    const last = h.points.at(-1);
    const all = h.step ? weekly(h.points) : h.points;
    const rows = state.years ? since(all, state.years * 365) : all;
    const now = latest[key] != null && key !== "gs10" ? ` · RBI shows ${fmt(latest[key])} on ${day(latest.date)}` : "";
    return card(esc(h.title), `<div class="tile"><b>${fmt(last[1])}</b></div>` + lineChart([{name: h.title, color: "var(--s1)", points: rows}], {height: 190}),
      `${h.step ? "Last changed" : "Latest in series"} ${day(last[0])}${now} · ${srcLink(h.url, h.publisher)}`);
  };
  const ranges = [[1, "1Y"], [5, "5Y"], [10, "10Y"], [0, "All"]];
  return `<h2>Rates and currency</h2><div class="controls">${ranges.map(r => `<button data-years="${r[0]}" class="${state.years === r[0] ? "on" : ""}">${r[1]}</button>`).join("")}</div>
  <div class="grid">${["repo", "usdinr", "gs10", "mm3", "call"].map(hist).join("")}</div>
  <h2>Long-run indicators (annual)</h2><div class="grid">${cards}</div>`;
}

function savedPage() {
  const items = Object.values(saved()).sort((a, b) => b.item.date.localeCompare(a.item.date));
  return `<h2>Add your own link</h2><form id="addlink" class="controls">
    <input name="title" placeholder="Title" required><input name="link" type="url" placeholder="https://…" required>
    <input name="cat" placeholder="Tag, e.g. Banking"><button>Save</button></form>
  <div class="controls"><button id="copy">Copy list</button><button id="export">Export backup</button><label class="muted small">Restore: <input type="file" id="import" accept="application/json"></label></div>
  <div class="muted small">Saved items, notes and your watchlist stay in this browser. Export a backup to move them.</div>
  <h2>Saved (${items.length})</h2><div class="card">${items.length ? items.map(s => itemRow(s.item, true)).join("") : `<p class="muted">Tap ☆ on any item to keep it here.</p>`}</div>`;
}

function sourcesPage() {
  const rows = Object.values(D.status || {}).map(s => `<tr><td class="l">${esc(s.name)}</td><td class="l">${s.manual ? "Updated from your computer" : s.ok ? "✓ OK" : "✕ Failed"}</td><td>${s.count ?? "–"}</td><td>${s.lastOk ? when(s.lastOk) : "never"}</td><td class="l"><a href="${esc(s.url)}" target="_blank" rel="noopener">link</a></td></tr>`);
  const groups = {};
  for (const [g, name, url] of D.meta?.directory || []) (groups[g] ||= []).push(`<li><a href="${esc(url)}" target="_blank" rel="noopener">${esc(name)}</a></li>`);
  return `<h2>Automatic sources</h2><div class="card scroll"><table><tr><th>Source</th><th class="l">Last run</th><th>Items</th><th>Last success</th><th class="l">URL</th></tr>${rows.join("")}</table></div>
  <h2>Check by hand (no automatic feed)</h2><div class="grid">${Object.entries(groups).map(([g, li]) => card(esc(g), `<ul>${li.join("")}</ul>`)).join("")}</div>`;
}

const PAGES = {
  overview: ["Overview", overview], signal: ["Signal", signalPage], trends: ["Trends", trendsPage], indicators: ["Indicators", indicatorsPage], markets: ["Markets", markets],
  filings: ["Company filings", () => feedPage(D.filings || [], {filings: true})],
  policy: ["Policy by sector", policyPage],
  research: ["Research", researchPage], companies: ["Companies", companiesPage],
  news: ["News & opinion", () => feedPage(D.news || [])],
  economy: ["Economy", economy], saved: ["Saved", savedPage], sources: ["Sources", sourcesPage],
};
const page = () => {
  const key = location.hash.slice(1).split("/")[0];
  return key === "company" ? "companies" : PAGES[key] ? key : "overview";
};

function render() {
  const p = page();
  charts.length = 0; tip();
  $("#nav").innerHTML = Object.entries(PAGES).map(([k, v]) => `<a href="#${k}" class="${k === p ? "on" : ""}">${v[0]}</a>`).join("");
  $("#main").innerHTML = PAGES[p][1]();
  if (["signal", "filings", "policy", "news", "research"].includes(p)) fillResults(pageItems());
  drawCharts();
}

document.addEventListener("click", e => {
  const b = e.target.closest("button");
  if (!b) return;
  if (b.dataset.star) {
    const all = saved(), id = b.dataset.star;
    if (all[id]) { if (all[id].note && !confirm("Remove this item and its note?")) return; delete all[id]; }
    else if (BY_ID[id]) all[id] = {item: BY_ID[id], note: ""};
    store.set("saved", all);
    if (page() === "saved") render();
    else { b.textContent = all[id] ? "★" : "☆"; }
  } else if (b.dataset.range) { state.range = +b.dataset.range; render(); }
  else if (b.dataset.years) { state.years = +b.dataset.years; render(); }
  else if (b.dataset.days) { state.days = +b.dataset.days; state.limit = 60; render(); }
  else if (b.dataset.tier) { state.tier = b.dataset.tier; state.limit = 60; fillSignal(); }
  else if (b.dataset.vote) {
    const all = votes(), id = b.dataset.id, value = +b.dataset.vote;
    if (all[id]?.v === value) delete all[id]; else all[id] = {v: value, src: BY_ID[id]?.src};
    store.set("votes", all);
    if (page() === "signal") fillSignal(); else render();
  }
  else if (b.dataset.follow) {
    const name = b.dataset.follow;
    store.set("watch", watch().includes(name) ? watch().filter(w => w !== name) : [...watch(), name]); render();
  }
  else if (b.dataset.kind) { state.kind = b.dataset.kind; state.industry = "All"; state.limit = 60; render(); }
  else if (b.dataset.sector) { state.sector = b.dataset.sector; state.limit = 60; render(); }
  else if (b.dataset.cat) { state.cat = b.dataset.cat; state.limit = 60; render(); }
  else if (b.dataset.unwatch) { store.set("watch", watch().filter(w => w !== b.dataset.unwatch)); render(); }
  else if (b.id === "watchonly") { state.watchOnly = !state.watchOnly; render(); }
  else if (b.id === "routine") { state.hideRoutine = !state.hideRoutine; render(); }
  else if (b.id === "copy") {
    navigator.clipboard.writeText(Object.values(saved()).map(s => `${s.item.title}\n${s.item.link}${s.note ? `\nNote: ${s.note}` : ""}`).join("\n\n"))
      .then(() => { b.textContent = "Copied"; });
  } else if (b.id === "more") { state.limit += 100; fillResults(pageItems()); }
  else if (b.id === "export") {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([JSON.stringify({saved: saved(), watch: watch(), votes: votes()}, null, 2)], {type: "application/json"}));
    a.download = "tracker-backup.json"; a.click();
  }
});
document.addEventListener("keydown", e => {
  if (e.key === "/" && $("#q") && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) { e.preventDefault(); $("#q").focus(); }
});
document.addEventListener("input", e => {
  if (e.target.id === "q") { state.q = e.target.value; fillResults(pageItems()); }
  if (e.target.dataset.note) { const all = saved(); if (all[e.target.dataset.note]) { all[e.target.dataset.note].note = e.target.value; store.set("saved", all); } }
});
document.addEventListener("change", e => {
  if (e.target.id === "findco") {
    const wanted = e.target.value.trim().toLowerCase();
    const hit = NAMES.find(n => n.name.toLowerCase() === wanted || n.symbol.toLowerCase() === wanted)
      || NAMES.find(n => n.name.toLowerCase().startsWith(wanted));
    if (wanted && hit) location.hash = "company/" + encodeURIComponent(hit.symbol);
  }
  if (e.target.id === "index") { state.index = e.target.value; render(); }
  if (e.target.id === "industry") { state.industry = e.target.value; fillResults(pageItems()); }
  if (e.target.id === "src") { state.src = e.target.value; fillResults(pageItems()); }
  if (e.target.id === "import" && e.target.files[0]) e.target.files[0].text().then(t => {
    const d = JSON.parse(t);
    store.set("saved", {...saved(), ...d.saved}); store.set("votes", {...votes(), ...d.votes}); store.set("watch", [...new Set([...watch(), ...(d.watch || [])])]); render();
  }).catch(() => alert("That file is not a tracker backup."));
});
document.addEventListener("submit", e => {
  e.preventDefault();
  const f = Object.fromEntries(new FormData(e.target));
  if (e.target.id === "addwatch" && f.w.trim()) store.set("watch", [...new Set([...watch(), f.w.trim()])]);
  if (e.target.id === "addlink") {
    const id = "own" + Date.now(), all = saved();
    all[id] = {note: "", item: {id, title: f.title, link: f.link, cat: f.cat || "My link", src: "Added by me", summary: "", date: new Date().toISOString()}};
    store.set("saved", all);
  }
  render();
});
addEventListener("hashchange", () => { Object.assign(state, {q: "", cat: "All", src: "All", sector: "changes", industry: "All", watchOnly: false, limit: 60}); render(); scrollTo(0, 0); });
let resizeTimer; addEventListener("resize", () => { clearTimeout(resizeTimer); resizeTimer = setTimeout(render, 200); });
if (D.meta) $("#updated").textContent = "Updated " + when(D.meta.updated) + " IST";
render();
