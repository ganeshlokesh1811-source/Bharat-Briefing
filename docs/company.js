"use strict";
/* One page per Nifty 500 company. Uses the helpers in app.js, which loads after this file. */

// The price file is large, so it is loaded only when a company page is opened
function loadPrices() {
  if (window.PRICES || document.getElementById("pricefile")) return;
  const script = document.createElement("script");
  script.id = "pricefile";
  script.src = "data/prices.js";
  script.onload = () => { if (page() === "companies") render(); };
  script.onerror = () => { window.PRICES = {days: [], stocks: {}}; render(); };
  document.head.append(script);
}

const companyLink = (symbol, text) => D.companies?.[symbol]?.[1]
  ? `<a href="#company/${encodeURIComponent(symbol)}">${esc(text)}</a>` : esc(text);

// NSE files are not adjusted for splits or bonus issues, so a very large overnight jump is flagged, not hidden
function priceHistory(symbol) {
  const rows = (window.PRICES?.stocks[symbol] || []).map((r, i) => r && [PRICES.days[i], ...r]).filter(Boolean);
  let jump = 0;
  for (let i = 1; i < rows.length; i++) { const ratio = rows[i][1] / rows[i - 1][1]; if (ratio < 0.65 || ratio > 1.6) jump = i; }
  return {rows, comparable: rows.slice(jump), jump: jump ? rows[jump][0] : null};
}

function companyList() {
  const listed = Object.entries(D.companies || {}).filter(([, c]) => c[1]).sort((a, b) => a[1][0].localeCompare(b[1][0]));
  const mine = listed.filter(([, c]) => watched(c[0]));
  const bySector = {};
  for (const [symbol, c] of listed) (bySector[c[1]] ||= []).push(companyLink(symbol, c[0]));
  return `<div class="controls"><input type="search" id="findco" list="colist" placeholder="Company name or NSE symbol, then press Enter" autocomplete="off">
    <datalist id="colist">${listed.map(([s, c]) => `<option value="${esc(c[0])}">${esc(s)}</option>`).join("")}</datalist></div>
  ${mine.length ? `<h2>Your watchlist</h2><div class="card">${mine.map(([s, c]) => companyLink(s, c[0])).join(" · ")}</div>` : ""}
  <h2>Nifty 500 by sector</h2><div class="card">${Object.keys(bySector).sort().map(k => `<details><summary>${esc(k)} (${bySector[k].length})</summary><p>${bySector[k].join(" · ")}</p></details>`).join("")}</div>`;
}

function companiesPage() {
  const symbol = decodeURIComponent(location.hash.split("/")[1] || "");
  const company = D.companies?.[symbol];
  if (!company?.[1]) return companyList();
  loadPrices();
  setTimeout(() => showSaved(symbol));
  const [name, sector] = company;
  const about = i => mentions(i).some(n => n.symbol === symbol);
  const recent = arr => arr.filter(about).sort((a, b) => b.date.localeCompare(a.date));
  const {rows, comparable, jump} = priceHistory(symbol);
  const last = rows.at(-1);
  const closes = comparable.map(r => [r[0], r[1]]);
  const tile = (label, value, sub = "") => `<div class="card tile"><span class="muted small">${label}</span><b>${value}</b><span class="small">${sub}</span></div>`;
  const move = (label, days) => {
    const covers = closes.length && Date.parse(closes.at(-1)[0]) - Date.parse(closes[0][0]) >= (days - 7) * 864e5;
    return tile(label, covers ? pct(change(closes, days)) : "–", covers ? "" : `<span class="muted">not enough history</span>`);
  };
  const shown = since(closes, Math.min(state.range, 400));
  const source = srcLink("https://www.nseindia.com/all-reports", "NSE daily price file");
  const chart = (title, col, digits) => card(title, lineChart([{name: title, color: "var(--s1)", points: since(comparable.map(r => [r[0], r[col]]), Math.min(state.range, 400))}], {digits}), source);
  const prices = !window.PRICES ? `<p class="muted">Loading prices…</p>` : !last ? `<p class="muted">No price history for this company.</p>` : `
    <div class="tiles">${tile("Last close", "₹" + fmt(last[1]), `${pct((last[1] / last[2] - 1) * 100)} · ${day(last[0])}`)}
      ${move("1 month", 31)}${move("6 months", 183)}${move("1 year", 365)}
      ${tile("Turnover", "₹" + fmt(last[3], 0) + " cr", "last session")}${tile("Delivery", last[4] == null ? "–" : fmt(last[4], 1) + "%", "shares kept, not day-traded")}</div>
    ${jump ? `<p class="muted small">The price jumped on ${day(jump)}, probably a split, bonus or demerger. Charts and returns start from that day.</p>` : ""}
    <div class="controls" style="margin-top:14px">${[[31, "1M"], [92, "3M"], [183, "6M"], [400, "1Y"]].map(r => `<button data-range="${r[0]}" class="${Math.min(state.range, 400) === r[0] || (r[0] === 400 && state.range === 365) ? "on" : ""}">${r[1]}</button>`).join("")}</div>
    <div class="grid">${shown.length ? chart("Closing price ₹", 1, 2) + chart("Delivery %", 4, 1) + chart("Turnover ₹ crore", 3, 1) : ""}</div>`;

  const signals = ranked(30).filter(r => r.tier !== "rest" && about(r.item)).slice(0, 8);
  const policy = policyItems().filter(i => i.change && i.sector === sector).slice(0, 6);
  const brokers = recent(BROKER);
  const deals = (D.deals || []).filter(d => d[2] === symbol);
  const section = (title, items, empty) => `<h2>${title} <span class="muted small">(${items.length})</span></h2><div class="card">${list(items.slice(0, 15), empty)}</div>`;
  return `<p class="small"><a href="#companies">← All companies</a></p>
  <h2>${esc(name)} <span class="muted small">${esc(symbol)} · ${esc(sector)}</span></h2>
  <div class="controls"><button data-follow="${esc(name)}" class="${watch().includes(name) ? "on" : ""}">${watch().includes(name) ? "✓ On your watchlist" : "Add to watchlist"}</button>
    <a href="https://www.nseindia.com/get-quotes/equity?symbol=${encodeURIComponent(symbol)}" target="_blank" rel="noopener">Quote and financials on NSE</a></div>
  <h2>Financial analysis</h2><div class="card" id="analysisbox"></div>
  ${prices}
  <h2>Signals, last 30 days</h2><div class="card">${signals.map(signalRow).join("") || `<p class="muted">Nothing above the noise.</p>`}</div>
  ${section("Company filings", recent(D.filings || []), "None collected yet. Filing history builds up from 25 December 2026.")}
  ${section("Broker reports", brokers, "No broker report listed in the last 30 days.")}
  ${section("Research and views", recent((D.news || []).filter(i => RESEARCH_CATS.includes(i.cat))), "Nothing that names this company.")}
  ${section("News", recent([...(D.news || []).filter(i => !RESEARCH_CATS.includes(i.cat)), ...(D.policy || [])]), "No news that names this company.")}
  ${section(`Policy changes in ${esc(sector)}`, policy, "None recorded.")}
  <h2>Bulk and block deals</h2><div class="card scroll">${deals.length ? `<table><tr><th>Date</th><th class="l">Type</th><th class="l">Client</th><th class="l">Side</th><th>Quantity</th><th>Price ₹</th></tr>${deals.map(d => `<tr><td>${day(d[0])}</td><td class="l">${esc(d[1])}</td><td class="l">${esc(d[3])}</td><td class="l">${esc(d[4])}</td><td>${fmt(d[5], 0)}</td><td>${fmt(d[6])}</td></tr>`).join("")}</table>` : `<p class="muted">None in the last 30 days.</p>`}</div>`;
}
