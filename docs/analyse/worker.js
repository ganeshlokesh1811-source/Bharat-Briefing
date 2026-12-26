/* Runs the Python analysis (analysis/fa) inside the browser, off the main thread. Files never leave the device. */
import {loadPyodide} from "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/pyodide.mjs";

const PYODIDE = "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/";
const PACKAGES = ["pdfminer.six==20260107", "pdfplumber==0.11.11", "openpyxl==3.1.5", "et-xmlfile==2.0.0"];
const MODULES = ["__init__", "numbers", "concepts", "checks", "extract", "store", "excel", "run"];

const ready = (async () => {
  const py = await loadPyodide({indexURL: PYODIDE});
  await py.loadPackage(["micropip", "pillow", "cryptography", "charset-normalizer"]);
  py.globals.set("packages", PACKAGES);
  await py.runPythonAsync(`
import micropip, sys, types
await micropip.install(packages.to_py(), deps=False)
# pdfplumber imports its page-drawing library at start; reading text never uses it
sys.modules.setdefault("pypdfium2", types.ModuleType("pypdfium2"))
`);
  py.FS.mkdirTree("/app/fa");
  for (const name of MODULES) {
    const response = await fetch(`../py/fa/${name}.py`, {cache: "no-cache"});
    if (!response.ok) throw new Error(`could not load ${name}.py`);
    py.FS.writeFile(`/app/fa/${name}.py`, await response.text());
  }
  py.runPython(`
import json, sys
sys.path.insert(0, "/app")
from fa.run import analyse

def run(company, path, name, pages_json, progress):
    try:
        result = analyse("/work", company, path, name, json.loads(pages_json), progress)
        return json.dumps(result)
    except ValueError as error:
        return json.dumps({"error": str(error)})
`);
  return py;
})();

let queue = Promise.resolve();
onmessage = event => { queue = queue.then(() => handle(event.data)); };

async function handle({id, company, name, pdf, pages}) {
  try {
    const py = await ready;
    postMessage({id, status: "Finding the statements…"});
    py.FS.mkdirTree("/in");
    py.FS.writeFile("/in/report.pdf", new Uint8Array(pdf));
    const run = py.globals.get("run");
    const result = JSON.parse(run(company, "/in/report.pdf", name, pages, (n, total) => postMessage({id, status: `Reading page ${n} of ${total}…`})));
    run.destroy();
    if (result.error) return postMessage({id, error: result.error});
    const workbook = py.FS.readFile(result.workbook);
    postMessage({id, result, workbook}, [workbook.buffer]);
  } catch (error) {
    postMessage({id, error: String(error.message || error).split("\n").filter(Boolean).pop()});
  }
}
