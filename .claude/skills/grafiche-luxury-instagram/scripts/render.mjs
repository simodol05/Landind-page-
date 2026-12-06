// Fotografa una pagina HTML con Chromium: node render.mjs pagina.html out.png W H scala
import { createRequire } from "module";
const require = createRequire(import.meta.url);
let chromium;
try { ({ chromium } = require("playwright")); }
catch { ({ chromium } = require(require.resolve("playwright", { paths: [process.env.NODE_PATH || "", "/opt/node22/lib/node_modules", "/usr/lib/node_modules", "/usr/local/lib/node_modules"] }))); }

const [page, out, W, H, scala] = process.argv.slice(2);
const browser = await chromium.launch({ args: ["--allow-file-access-from-files", "--font-render-hinting=none"] });
const ctx = await browser.newContext({ viewport: { width: +W, height: +H }, deviceScaleFactor: +scala });
const p = await ctx.newPage();
await p.goto("file://" + page, { waitUntil: "load" });
await p.waitForFunction(() => window.__pronto === true, null, { timeout: 20000 });
await p.waitForTimeout(150);
await p.screenshot({ path: out, type: "png", clip: { x: 0, y: 0, width: +W, height: +H } });
await browser.close();
