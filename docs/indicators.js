"use strict";
/* The high-frequency indicator heatmap, drawn from data/activity.json. Uses helpers from app.js. */

const HEAT = [[248, 105, 107], [255, 235, 132], [99, 190, 123]];  // weak, middle, strong
function heatColour(value, series) {
  const seen = series.values.filter(v => v != null).sort((a, b) => a - b);
  const low = seen[0], high = seen.at(-1);
  // surveys turn on 50; everything else on the middle reading of its own row
  const middle = series.kind === "pmi" ? Math.min(Math.max(50, low), high) : seen[Math.floor(seen.length / 2)];
  let at = value <= middle ? (middle === low ? 1 : (value - low) / (middle - low)) : 1 + (value - middle) / (high - middle || 1);
  if (series.kind === "low") at = 2 - at;  // lower is better
  const i = Math.min(1, Math.floor(at)), part = at - i;
  return `rgb(${HEAT[i].map((c, k) => Math.round(c + (HEAT[i + 1][k] - c) * part)).join(",")})`;
}

const monthName = m => new Date(m + "-01T00:00:00").toLocaleDateString("en-IN", {month: "short", year: "2-digit"});

function indicatorsPage() {
  const a = D.activity, h = D.heatmap;
  if (!a?.tables) return `<p class="muted">The indicator figures have not been loaded yet.</p>`;
  const images = (h?.tables || []).map(t => `<a href="data/heatmap/${esc(t.file)}" target="_blank" rel="noopener"><img src="data/heatmap/${esc(t.file)}" alt="${esc(t.title)}"></a>`).join("");
  const newer = h && h.issue > a.issue;
  const chosen = a.series[state.indicator];
  const chart = chosen ? card(esc(chosen.label), lineChart([{name: chosen.label, color: "var(--s1)",
    points: a.months.map((m, i) => [m + "-01", chosen.values[i]]).filter(p => p[1] != null)}], {height: 190, digits: 1, label: monthYear})) : "";
  const body = a.tables.map(t => `<tr class="section"><th colspan="${a.months.length + 1}"><span>${esc(t.title)}</span></th></tr>`
    + t.rows.map(key => {
      const s = a.series[key];
      return `<tr><th><button class="row ${state.indicator === key ? "on" : ""}" data-indicator="${key}" style="padding-left:${s.indent * 14}px">${esc(s.label)}</button></th>
        ${s.values.map(v => v == null ? "<td></td>" : `<td style="background:${heatColour(v, s)}">${v.toFixed(1)}</td>`).join("")}</tr>`;
    }).join("")).join("");
  setTimeout(() => { const box = document.querySelector(".heatwrap"); if (box) box.scrollLeft = box.scrollWidth; });  // newest months first in view
  return `<h2>High-frequency indicators</h2>
  <p class="muted">Year-on-year change in %, except PMI (an index: above 50 means expansion) and unemployment rates. Green is a row's stronger months, red its weaker ones.
  Tap a name to chart it.</p>
  ${newer ? `<div class="card heat"><p class="down">RBI has published a newer issue than the table below. Its own tables are here until the table is updated.</p>${images}</div>` : ""}
  ${chart}
  <div class="card heatwrap"><table class="heatmap"><tr><th></th>${a.months.map(m => `<th>${monthName(m)}</th>`).join("")}</tr>${body}</table></div>
  <p class="muted small">Figures as published in the Reserve Bank's ${monthName(a.issue)} Bulletin${h ? ` (${srcLink(h.url, "State of the Economy")})` : ""}, typed from its tables.
    Colours compare the 13 months shown, so they can differ from RBI's, which compare from April 2023. PMI readings belong to S&amp;P Global.</p>
  ${!newer && images ? `<details><summary>RBI's original tables, with its notes and sources</summary><div class="card heat">${images}</div></details>` : ""}`;
}

document.addEventListener("click", e => {
  const b = e.target.closest("button[data-indicator]");
  if (!b) return;
  state.indicator = state.indicator === b.dataset.indicator ? "" : b.dataset.indicator;
  const y = scrollY; render(); scrollTo(0, y);
});
