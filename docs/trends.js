"use strict";
/* Which industries are borrowing faster or slower, from RBI's bank lending tables. Uses helpers from app.js. */

const TREND_VIEWS = {industry: ["Industries", "2"], sector: ["Services, loans to people, firm size", "III"]};
// Lines whose loans can swell because something got dearer, not because there is more activity
const PRICE_DRIVEN = /gold|gems|fertili[sz]er|edible oil|petroleum/i;
const SMALL = 20000;  // ₹ crore: below this a few loans move the percentage a lot

const monthYear = d => new Date(d + "T00:00:00").toLocaleDateString("en-IN", {month: "short", year: "2-digit"});
// the reading closest to a date, if one is within 45 days of it
function near(series, date) {
  const target = Date.parse(date);
  const [best] = Object.keys(series).sort((a, b) => Math.abs(Date.parse(a) - target) - Math.abs(Date.parse(b) - target));
  return best && Math.abs(Date.parse(best) - target) <= 45 * 864e5 ? series[best] : null;
}

function trendRows(kind) {
  const table = D.credit?.[kind] || {};
  const all = table[TREND_VIEWS[kind][1]];
  if (!all) return null;
  const latest = Object.keys(all.yoy).sort().at(-1);
  const year = +latest.slice(0, 4);
  // one reading a year (October, the point RBI's December Bulletin reports), then the latest
  const marks = [2022, 2023, 2024, 2025].filter(y => y < year).map(y => `${y}-10-25`).concat(latest);
  const before = `${year - 1}${latest.slice(4)}`;
  const rows = Object.entries(table).map(([code, line]) => {
    const now = line.yoy[latest];
    if (now == null) return null;
    const prior = near(line.yoy, before), allPrior = near(all.yoy, before), gap = now - all.yoy[latest];
    const shift = prior == null || allPrior == null ? null : gap - (prior - allPrior);
    const history = marks.map(d => d === latest ? now : near(line.yoy, d));
    const last4 = history.slice(-4);
    const status = now < 0 ? "Shrinking" : shift >= 5 && gap > 0 ? "Speeding up" : shift <= -5 ? "Slowing" : now < 2 ? "Stalled" : "In line";
    const size = line.levels[latest] ?? near(line.levels, latest);
    // "Others" means nothing on its own, so say what it is the rest of
    const parent = table[code.split(".").slice(0, -1).join(".")];
    const name = line.name === "Others" && parent ? `${parent.name}: the rest` : line.name;
    return {code, name, now, gap, shift, history, status, size,
      steady: last4.length === 4 && last4.every((v, i) => v != null && (!i || v > last4[i - 1])),
      catchAll: /^other (industries|services|infrastructure|personal)/i.test(line.name),
      note: PRICE_DRIVEN.test(line.name) ? "may be price, not volume" : size < SMALL ? "small base" : ""};
  }).filter(Boolean);
  return {rows, latest, marks, all: all.yoy[latest]};
}

/* ---------- the scorecard: several kinds of evidence side by side ---------- */
// credit: [table, line code]; activity and trade: series in data/activity.json; market: a sector in data/sectors.json
const THEMES = [
  {name: "Machinery and capital goods", credit: ["industry", "2.14.2"], activity: ["iip_capital"], trade: ["capital_imports"], market: "Capital Goods"},
  {name: "Vehicles and auto parts", credit: ["industry", "2.15"], activity: ["auto_production", "pv_retail", "auto_retail"], market: "Automobile and Auto Components"},
  {name: "Steel and metals", credit: ["industry", "2.13"], activity: ["crude_steel", "steel_use"], market: "Metals & Mining"},
  {name: "Cement", credit: ["industry", "2.12"], activity: ["cement"], market: "Construction Materials"},
  {name: "Construction", credit: ["industry", "2.17"], activity: ["cement", "steel_use"], market: "Construction"},
  {name: "Power", credit: ["industry", "2.18.1"], activity: ["power_demand"], market: "Power"},
  {name: "Oil and gas", credit: ["industry", "2.8"], activity: ["petroleum"], market: "Oil Gas & Consumable Fuels"},
  {name: "Ports, shipping and freight", credit: ["industry", "2.18.5"], activity: ["ports", "rail"], market: "Services", policy: "Services"},
  {name: "Aviation and hotels", credit: ["sector", "3.5"], activity: ["air_dom", "air_intl", "hotels"], market: "Aviation and hotels", policy: "Services"},
  {name: "Chemicals", credit: ["industry", "2.9"], market: "Chemicals"},
  {name: "Pharma and healthcare", credit: ["industry", "2.9.2"], market: "Healthcare"},
  {name: "Textiles", credit: ["industry", "2.4"], market: "Textiles"},
  {name: "Food and consumer staples", credit: ["industry", "2.2"], market: "Fast Moving Consumer Goods"},
  {name: "IT and software", credit: ["sector", "3.2"], market: "Information Technology"},
  {name: "Real estate", credit: ["sector", "3.8"], market: "Realty"},
  {name: "Telecom", credit: ["industry", "2.18.2"], market: "Telecommunication"},
  {name: "Roads", credit: ["industry", "2.18.3"]},
];
const ARROW = {up: "▲", down: "▼", flat: "▬"};
const signed = v => `${v > 0 ? "+" : ""}${fmt(v, 1)}%`;
const average = a => a.reduce((x, y) => x + y, 0) / a.length;

// The last three months available for a series, and the three before them
function recentMonths(key) {
  const s = D.activity.series[key];
  const points = s.values.map((v, i) => [D.activity.months[i], v]).filter(p => p[1] != null);
  return {label: s.label, last: points.slice(-3), now: average(points.slice(-3).map(p => p[1])), before: average(points.slice(-6, -3).map(p => p[1]))};
}

const LEGS = {
  money(theme) {
    if (!theme.credit) return null;
    const data = trendRows(theme.credit[0]);
    const row = data?.rows.find(r => r.code === theme.credit[1]);
    if (!row) return null;
    const dir = row.now < 2 || row.gap < -5 ? "down" : row.gap > 3 ? "up" : "flat";
    return {dir, short: signed(row.now), detail: [`${row.name}: bank loans ${signed(row.now)} in a year to ${day(data.latest)}, against ${signed(data.all)} for the whole group (RBI).`]};
  },
  activity: theme => monthlyLeg(theme.activity),
  trade: theme => monthlyLeg(theme.trade),
  market(theme) {
    const m = D.sectors?.sectors[theme.market], all = D.sectors?.market;
    if (!m || !all) return null;
    const gap = m.quarter - all.quarter;
    const dir = gap >= 3 && m.above >= 50 ? "up" : gap <= -3 && m.above < 50 ? "down" : "flat";
    return {dir, short: signed(m.quarter), detail: [
      `Typical stock ${signed(m.quarter)} in three months (all Nifty 500: ${signed(all.quarter)}) and ${signed(m.year)} in a year.`,
      `${m.above}% of ${m.stocks} stocks are above their 200-day average (NSE closes to ${day(D.sectors.date)}).`]};
  },
};
function monthlyLeg(keys) {
  if (!keys || !D.activity) return null;
  const all = keys.map(recentMonths), now = average(all.map(a => a.now));
  // an average can hide a turn: a latest month that goes the other way stops the leg counting
  const turned = all.filter(a => (now >= 7 && a.last.at(-1)[1] < 0) || (now <= 2 && a.last.at(-1)[1] >= 7));
  const dir = turned.length ? "flat" : now >= 7 ? "up" : now <= 2 ? "down" : "flat";
  return {dir, short: signed(now), warning: turned.length ? `latest month ${now >= 7 ? "fell" : "jumped"}: ${turned.map(a => a.label.toLowerCase()).join(", ")}` : "",
    detail: all.map(a =>
    `${a.label}: ${a.last.map(p => `${monthYear(p[0] + "-01")} ${signed(p[1])}`).join(", ")}. Three-month average ${signed(a.now)}, ${signed(a.before)} the three before.`)};
}

function verdict(legs) {
  const up = legs.filter(l => l?.dir === "up").length, down = legs.filter(l => l?.dir === "down").length;
  if (up && down) return ["Conflicting", 2];
  if (up >= 3) return ["Confirmed rising", 0];
  if (down >= 3) return ["Confirmed falling", 0];
  if (up) return ["Early: rising", 1];
  if (down) return ["Early: falling", 1];
  return ["No clear trend", 3];
}

// Company filings and policy changes from the last 30 days. Shown for context, not counted: the history is too short
function recentSignals(theme) {
  const industry = theme.policy || theme.market;
  const since = Date.parse(D.meta.updated) - 30 * 864e5;
  const fresh = i => Date.parse(i.date) >= since;
  const named = i => mentions(i).some(n => n.sector === industry);
  return {
    orders: (D.filings || []).filter(i => fresh(i) && /bagging|awarding of order|receiving of orders|capacity|capex|expansion/i.test(i.summary) && named(i)),
    policy: policyItems().filter(i => fresh(i) && i.change && i.sector === industry),
    brokers: BROKER.filter(i => fresh(i) && named(i)),
  };
}

function themeCard(theme, legs, call) {
  const signals = recentSignals(theme);
  const names = {money: "Money", activity: "Activity", trade: "Trade", market: "Market"};
  const chips = Object.entries(names).map(([k, label]) => {
    const leg = legs[k];
    return `<span class="leg ${leg ? leg.dir : "none"}">${label} ${leg ? `${ARROW[leg.dir]} ${leg.short}` : "no data"}</span>`;
  }).join("");
  const detail = Object.entries(names).map(([k, label]) => `<h3>${label}</h3>${legs[k] ? legs[k].detail.map(d => `<p class="small">${esc(d)}</p>`).join("") : `<p class="small muted">No source connected for this sector yet.</p>`}`).join("");
  const links = (title, items) => `<p class="small"><b>${title} (${items.length})</b></p>${items.slice(0, 4).map(i => `<p class="small"><a href="${esc(i.link)}" target="_blank" rel="noopener">${esc(i.title)}</a> <span class="muted">${esc(i.src)}, ${day(i.date)}</span></p>`).join("")}`;
  const warnings = Object.values(legs).map(l => l?.warning).filter(Boolean);
  const found = Object.values(legs).filter(Boolean);
  const agree = call.includes("rising") ? found.filter(l => l.dir === "up").length : call.includes("falling") ? found.filter(l => l.dir === "down").length : null;
  return `<details class="card theme"><summary><span class="theme-name">${esc(theme.name)}</span><span class="verdict">${call}${agree == null ? "" : ` <span class="muted small">${agree} of ${found.length}</span>`}</span><span class="legs">${chips}</span>
    ${warnings.map(w => `<span class="down small">⚠ ${esc(w)}</span>`).join("")}</summary>
    ${detail}<h3>Recent signals, last 30 days</h3><p class="small muted">Context only, not counted in the verdict.</p>
    ${links("Order, capacity and expansion filings", signals.orders)}${links("Policy changes", signals.policy)}${links("Broker reports", signals.brokers)}</details>`;
}

function scorecard() {
  const rows = THEMES.map(theme => {
    const legs = Object.fromEntries(Object.entries(LEGS).map(([k, f]) => [k, f(theme)]));
    const [call, rank] = verdict(Object.values(legs));
    return {theme, legs, call, rank};
  }).filter(r => Object.values(r.legs).some(Boolean)).sort((a, b) => a.rank - b.rank);
  const stale = D.activity && D.heatmap && D.heatmap.issue > D.activity.issue;
  return `<p class="muted">Each sector is tested against up to four kinds of evidence: bank lending (money), production and sales (activity), imports (trade) and share prices (market).
    A trend is <b>confirmed</b> when three or more agree and none disagrees, <b>early</b> with one or two, and <b>conflicting</b> when they point opposite ways. Tap a sector for the figures.</p>
  ${stale ? `<p class="down small">RBI has published newer activity figures (see Indicators). The activity and trade numbers here are still from the earlier issue.</p>` : ""}
  ${rows.map(r => themeCard(r.theme, r.legs, r.call)).join("")}
  <p class="muted small">▲ rising faster than its yardstick, ▼ falling or lagging, ▬ in between. Activity and imports are typed from RBI's heatmap tables (${D.activity ? D.activity.issue : "not loaded"} Bulletin) and averaged over three months.
    Exports are not covered yet. These are fixed rules, not judgement, and not advice.</p>`;
}

function trendsPage() {
  const view = state.trendView;
  const data = trendRows(view);
  if (!data) return `<p class="muted">The lending tables have not been collected yet.</p>`;
  const {rows, latest, marks} = data;
  const head = TREND_VIEWS[view][1];
  const sound = rows.filter(r => !r.note && !r.catchAll && r.code !== head && !["I", "II", "III"].includes(r.code));
  const item = r => `<p><b>${esc(r.name)}</b> <span class="${r.now < 0 ? "down" : ""}">${r.now > 0 ? "+" : ""}${fmt(r.now, 1)}%</span>
    <span class="muted small">₹${fmt(r.size, 0)} cr${r.shift == null ? "" : ` · ${r.shift > 0 ? "gained" : "lost"} ${fmt(Math.abs(r.shift), 0)} points on the average in a year`}</span></p>`;
  const pick = (title, note, list) => card(title, list.length ? list.slice(0, 6).map(item).join("") : `<p class="muted">None.</p>`, note);
  const columns = marks.map((d, i) => i === marks.length - 1 ? monthYear(latest) : `Oct ${d.slice(2, 4)}`);
  return `<h2>Sector scorecard</h2>
  ${scorecard()}
  <h2>Bank lending, line by line</h2>
  <p class="muted">Growth over one year in bank loans outstanding, to ${day(latest)}. All ${view === "industry" ? "industry" : "non-food lending"}: ${fmt(data.all, 1)}%.
  Borrowing can rise before growth shows in results, but it can also mean unsold stock, unpaid bills or higher costs: treat these as leads to check.</p>
  <div class="controls">${Object.entries(TREND_VIEWS).map(([k, v]) => `<button data-trendview="${k}" class="${view === k ? "on" : ""}">${v[0]}</button>`).join("")}</div>
  <div class="grid">
    ${pick("Speeding up", "Pulling away from the average compared with a year ago", sound.filter(r => r.status === "Speeding up").sort((a, b) => b.shift - a.shift))}
    ${pick("Building for years", "Growth higher at each of the last three readings", sound.filter(r => r.steady).sort((a, b) => b.now - a.now))}
    ${pick("Falling behind", "Shrinking, stalled or losing ground on the average", sound.filter(r => ["Shrinking", "Stalled", "Slowing"].includes(r.status)).sort((a, b) => a.now - b.now))}
  </div>
  <h2>Every line</h2><div class="card scroll"><table><tr><th>${view === "industry" ? "Industry" : "Sector"}</th><th>Loans ₹ cr</th>${columns.map(c => `<th>${c}</th>`).join("")}<th class="l">Now</th></tr>
    ${rows.map(r => `<tr><td>${"&nbsp;".repeat(Math.max(0, r.code.split(".").length - 2) * 4)}${esc(r.name)}${r.note ? ` <span class="muted small">(${r.note})</span>` : ""}</td><td>${fmt(r.size, 0)}</td>${r.history.map(v => `<td>${v == null ? "–" : fmt(v, 1)}</td>`).join("")}<td class="l">${r.status}</td></tr>`).join("")}
  </table><div class="muted small">Growth % over the previous year. – means not published or not collected. ${srcLink("https://www.rbi.org.in/Scripts/BS_ViewBulletin.aspx", "RBI Bulletin, sectoral deployment of bank credit")}.
    RBI moved its month-end reporting date from December 2025. Figures are not adjusted for prices and leave out bonds and other lenders.</div></div>`;
}

document.addEventListener("click", e => {
  const b = e.target.closest("button[data-trendview]");
  if (b) { state.trendView = b.dataset.trendview; render(); }
});
