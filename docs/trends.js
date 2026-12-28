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
  return `<h2>What is speeding up or slowing down</h2>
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
