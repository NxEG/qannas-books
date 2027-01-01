/* Render the client-side card for a list of books, so the Python guard can
   compare it with the server-rendered card. Reads app.js as text and exposes
   card() without booting the page. */
const fs = require("fs");
const path = require("path");

const src = fs.readFileSync(path.join(__dirname, "..", "assets", "app.js"), "utf8");
global.document = { readyState: "loading", addEventListener() {}, getElementById() { return null; },
  querySelectorAll() { return []; }, activeElement: { tagName: "BODY" } };
global.location = { search: "", pathname: "/" };
global.history = { replaceState() {} };
global.fetch = () => Promise.reject(new Error("not in the harness"));
global.window = global;

const patched = src.replace(/\}\)\(\);\s*$/, "globalThis.__card = card; globalThis.__cover = cover; })();");
if (patched === src) { console.error("could not expose card() from app.js"); process.exit(2); }
eval(patched);

const books = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const out = {};
for (const b of books) out[b.id] = globalThis.__card(b);
process.stdout.write(JSON.stringify(out));
