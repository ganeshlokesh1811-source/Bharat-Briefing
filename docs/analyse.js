"use strict";
/* The "Analyse a company" page: upload annual reports, get checked statements in Excel. Uses helpers from app.js. */

const PDFJS = "https://cdn.jsdelivr.net/npm/pdfjs-dist@6.5.438/build/";
// Kept outside the page so that switching tabs does not lose a running job or its download
const analysis = {company: "", jobs: [], busy: false, worker: null, waiting: {}, download: null};

/* Finished workbooks are kept in this browser, so a company has to be uploaded only once */
function savedStore(mode, action) {
  return new Promise((resolve, reject) => {
    const open = indexedDB.open("bharat-analysis", 1);
    open.onupgradeneeded = () => open.result.createObjectStore("workbooks", {keyPath: "key"});
    open.onerror = () => reject(open.error);
    open.onsuccess = () => {
      const tx = open.result.transaction("workbooks", mode);
      const request = action(tx.objectStore("workbooks"));
      tx.oncomplete = () => { open.result.close(); resolve(request.result); };
      tx.onerror = () => { open.result.close(); reject(tx.error); };
    };
  });
}
// A Nifty 500 company is filed under its symbol, whichever way its name was typed
const listedAs = name => NAMES.find(n => [n.name, n.symbol].some(v => v.toLowerCase() === name.trim().toLowerCase()));
const savedKey = name => listedAs(name)?.symbol || name.trim().toLowerCase();

const downloadLink = (entry, label) => `<a class="button" href="${URL.createObjectURL(entry.blob)}" download="${esc(entry.file)}">⬇ ${label}</a>`;
const savedNote = e => `${e.files.length} report${e.files.length > 1 ? "s" : ""}, analysed ${day(e.date)} · ${e.failed ? `${e.failed} failed checks` : "no failed checks"}`;

// Fills the analysis box on a company page
async function showSaved(symbol) {
  const box = document.getElementById("analysisbox");
  if (!box) return;
  const entry = await savedStore("readonly", s => s.get(symbol)).catch(() => null);
  const reports = `<p class="small">Get the reports: <a href="https://www.screener.in/company/${encodeURIComponent(symbol)}/consolidated/#documents" target="_blank" rel="noopener">${esc(symbol)} documents on Screener ↗</a>. Download the annual reports you want, then add them here together.</p>`;
  box.innerHTML = entry
    ? `${downloadLink(entry, "Download analysis (Excel)")} <button data-analyse="${esc(symbol)}">Update with more reports</button><p class="muted small">${esc(savedNote(entry))}</p>`
    : `<button data-analyse="${esc(symbol)}">Add annual reports</button><p class="muted small">No analysis saved yet. Add this company's reports once and the download stays on this page, in this browser.</p>`;
  box.innerHTML += reports;
}

async function showSavedList() {
  const box = document.getElementById("savedlist");
  if (!box) return;
  const all = await savedStore("readonly", s => s.getAll()).catch(() => []);
  box.innerHTML = all.length ? `<h2>Saved analyses</h2><div class="card">${all.sort((a, b) => a.name.localeCompare(b.name)).map(e =>
    `<p>${downloadLink(e, esc(e.name))} <span class="muted small">${esc(savedNote(e))}</span> <button class="small" data-forget="${esc(e.key)}">Remove</button></p>`).join("")}</div>` : "";
}

// Where every piece of text sits on every page, which is what the Python code works from
async function readPositions(buffer, onPage) {
  const pdfjs = await import(PDFJS + "pdf.min.mjs");
  if (!pdfjs.GlobalWorkerOptions.workerPort) {
    const shim = URL.createObjectURL(new Blob([`import "${PDFJS}pdf.worker.min.mjs";`], {type: "text/javascript"}));
    pdfjs.GlobalWorkerOptions.workerPort = new Worker(shim, {type: "module"});
  }
  const task = pdfjs.getDocument({data: buffer});
  const pdf = await task.promise;
  const pages = [];
  for (let n = 1; n <= pdf.numPages; n++) {
    const page = await pdf.getPage(n);
    const view = page.getViewport({scale: 1});
    const content = await page.getTextContent();
    const items = content.items.filter(i => i.str && i.str.trim()).map(i => {
      const [x, y] = view.convertToViewportPoint(i.transform[4], i.transform[5]);
      return [+x.toFixed(1), +(x + i.width).toFixed(1), +(y - i.height).toFixed(1), i.str];
    });
    pages.push({width: view.width, height: view.height, items});
    page.cleanup();
    if (n % 20 === 0) onPage(n, pdf.numPages);
  }
  await task.destroy();
  return JSON.stringify(pages);
}

function analysisWorker() {
  if (!analysis.worker) {
    analysis.worker = new Worker("analyse/worker.js", {type: "module"});
    analysis.worker.onmessage = ({data}) => analysis.waiting[data.id]?.(data);
    analysis.worker.onerror = e => {
      Object.values(analysis.waiting).forEach(f => f({error: "The analysis engine could not start. Check your connection and reload the page." + (e.message ? ` (${e.message})` : "")}));
      analysis.worker = null;
    };
  }
  return analysis.worker;
}

async function analyseFiles(company, files) {
  analysis.busy = true;
  analysis.company = company;
  analysis.jobs = files.map(f => ({name: f.name, status: "Waiting…"}));
  drawJobs();
  for (const [index, file] of files.entries()) {
    const job = analysis.jobs[index];
    const update = change => { Object.assign(job, change); drawJobs(); };
    try {
      update({status: "Opening the report…"});
      const bytes = await file.arrayBuffer();
      const pages = await readPositions(bytes.slice(0), (n, total) => update({status: `Reading text: page ${n} of ${total}…`}));
      update({status: "Starting the analysis engine (the first time takes a minute)…"});
      const id = `${Date.now()}-${index}`;
      await new Promise(done => {
        analysis.waiting[id] = data => {
          if (data.status) return update({status: data.status});
          delete analysis.waiting[id];
          if (data.error) update({status: "", error: data.error});
          else {
            if (analysis.download) URL.revokeObjectURL(analysis.download.url);
            const type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet";
            analysis.download = {url: URL.createObjectURL(new Blob([data.workbook], {type})),
              name: data.result.workbook.split("/").pop()};
            const done_ = analysis.jobs.filter((j, i) => i < index && j.result);
            savedStore("readwrite", s => s.put({key: savedKey(company), name: listedAs(company)?.name || company,
              file: data.result.workbook.split("/").pop(), blob: new Blob([data.workbook], {type}), date: new Date().toISOString(),
              files: [...done_.map(j => j.name), file.name],
              failed: [...done_.map(j => j.result), data.result].reduce((n, r) => n + r.counts.FAIL, 0)}))
              .then(showSavedList).catch(() => {});
            update({status: "", result: data.result});
          }
          done();
        };
        analysisWorker().postMessage({id, company, name: file.name, pdf: bytes, pages}, [bytes]);
      });
    } catch (error) {
      update({status: "", error: error.name === "PasswordException" ? "This PDF is password protected." : error.message});
    }
  }
  analysis.busy = false;
  drawJobs();
}

function jobCard(job) {
  const r = job.result;
  if (job.error) return card(esc(job.name), `<p class="down">${esc(job.error)}</p>`);
  if (!r) return card(esc(job.name), `<p class="muted">${esc(job.status)}</p>`);
  return card(esc(job.name), `${r.added ? "" : "<p>This file was already analysed.</p>"}
    <div class="scroll"><table><tr><th>Statement</th><th class="l">Basis</th><th class="l">Pages</th><th>Lines</th><th class="l">Unit</th></tr>
    ${r.statements.map(s => `<tr><td>${esc(s.kind)}</td><td class="l">${esc(s.basis)}</td><td class="l">${esc(s.pages.join(", "))}</td><td>${s.lines}</td><td class="l">${esc(s.unit)}</td></tr>`).join("")}</table></div>
    <p>Checks: ${r.counts.PASS} passed, <span class="${r.counts.FAIL ? "down" : ""}">${r.counts.FAIL} failed</span>, ${r.counts.REVIEW} to review, ${r.counts["NOT CHECKED"]} not checked.</p>
    ${r.statements.length < 6 ? `<p class="muted small">Fewer than six statements were found. The missing ones are listed in the workbook.</p>` : ""}
    ${r.problems.length ? `<ul class="small">${r.problems.map(p => `<li>${esc(p)}</li>`).join("")}</ul>` : ""}`);
}

function drawJobs() {
  const out = document.getElementById("jobs");
  if (!out) return;
  const d = analysis.download;
  out.innerHTML = (d && !analysis.busy ? `<p><a class="button" href="${d.url}" download="${esc(d.name)}">⬇ Download Excel for ${esc(analysis.company)}</a></p>` : "")
    + analysis.jobs.map(jobCard).join("");
  const go = document.getElementById("go");
  if (go) go.disabled = analysis.busy;
}

function analysePage() {
  setTimeout(() => { drawJobs(); showSavedList(); });
  return `<h2>Analyse a company</h2>
  <p>Upload annual reports and get the balance sheet, profit and loss and cash flow statements in Excel, checked and with the page of every figure.
  Your files are read inside this browser and are not uploaded anywhere.</p>
  <form id="analyse" class="card">
    <p><label>Company name<br><input name="company" required size="38" list="analysenames" value="${esc(analysis.company)}" placeholder="e.g. Steel Authority of India"></label></p>
    <datalist id="analysenames">${NAMES.map(n => `<option value="${esc(n.name)}">`).join("")}</datalist>
    <p><label>Annual report PDFs (select several years together)<br><input name="files" type="file" accept="application/pdf" multiple required></label></p>
    <button id="go">Analyse</button>
  </form>
  <div id="jobs"></div>
  <div id="savedlist"></div>
  <p class="muted small">Not yet supported: scanned reports, quarterly results, notes and ratios. Banks and insurers are untested.
  Finished workbooks are kept in this browser. Select all the years together: a new run replaces the saved one.</p>`;
}

document.addEventListener("click", e => {
  const b = e.target.closest("button");
  if (!b) return;
  if (b.dataset.analyse) { analysis.company = D.companies[b.dataset.analyse][0]; analysis.jobs = []; analysis.download = null; location.hash = "analyse"; }
  if (b.dataset.forget && confirm("Remove this saved analysis?")) savedStore("readwrite", s => s.delete(b.dataset.forget)).then(showSavedList);
});

document.addEventListener("submit", e => {
  if (e.target.id !== "analyse" || analysis.busy) return;
  e.preventDefault();
  const form = e.target;
  analyseFiles(form.company.value.trim(), [...form.files.files]);
});
