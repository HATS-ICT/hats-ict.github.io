// Renders the 1200 x 630 social card into ../media/og.png.
// Run `npm run build` first: the card uses the page's self-hosted fonts from dist/assets.
// The script writes dist/og-card.html, serves ./dist and ../media on 127.0.0.1 for one
// headless screenshot (`npx playwright screenshot`), and then stops the server.
import { spawn } from "node:child_process";
import { createReadStream, existsSync, readdirSync, statSync, writeFileSync } from "node:fs";
import { createServer } from "node:http";
import { dirname, extname, join, normalize, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

const SRC = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const DIST = join(SRC, "dist");
const MEDIA = resolve(SRC, "../media");
const OUT = join(MEDIA, "og.png");
const PLAYWRIGHT = process.env.PLAYWRIGHT_VERSION ?? "1.65.1";

// Kept in step with src/config.ts.
const TITLE = "The Allocentric Shift";
const SUBTITLE = "Multi-Ego Contrastive Perceptual Alignment from Coordinated Behavior";
const AUTHORS = ["Yunzhe Wang", "Soham Hans", "Volkan Ustun"];

const assets = existsSync(join(DIST, "assets")) ? readdirSync(join(DIST, "assets")) : [];
const font = (prefix) => {
  const f = assets.find((n) => n.startsWith(prefix) && n.endsWith(".woff2"));
  if (!f) throw new Error(`dist/assets has no ${prefix}*.woff2. Run \`npm run build\` first.`);
  return `/assets/${f}`;
};

const cells = Array.from({ length: 100 }, (_, k) => {
  const i = Math.floor(k / 10);
  const j = k % 10;
  const fill = i === j ? "#ffffff" : Math.floor(i / 5) === Math.floor(j / 5) ? "#b3261e" : "#ece9e4";
  const stroke = i === j ? ' stroke="#e7e5e4"' : "";
  return `<rect x="${j * 15 + 1}" y="${i * 15 + 1}" width="13" height="13" fill="${fill}"${stroke}/>`;
}).join("");

const card = `<!doctype html><html lang="en"><head><meta charset="utf-8"><title>${TITLE} social card</title><style>
@font-face{font-family:Newsreader;src:url(${font("newsreader-latin-wght")}) format("woff2");font-weight:200 800}
@font-face{font-family:Plex Sans;src:url(${font("ibm-plex-sans-latin-400")}) format("woff2");font-weight:400}
@font-face{font-family:Plex Mono;src:url(${font("ibm-plex-mono-latin-500")}) format("woff2");font-weight:500}
html,body{margin:0;width:1200px;height:630px;overflow:hidden;background:#faf9f6;color:#1c1917}
.top{display:flex;justify-content:space-between;align-items:flex-start;height:360px;box-sizing:border-box;padding:56px 64px 0}
.meta{display:flex;align-items:center;gap:16px;font:500 13px "Plex Mono",monospace;letter-spacing:.2em;text-transform:uppercase;color:#78716c}
.badge{border:1px solid #990000;color:#990000;padding:4px 10px;font-size:15px;letter-spacing:.18em}
h1{margin:24px 0 0;font:500 84px/0.98 Newsreader,serif;letter-spacing:-0.02em}
.sub{margin:16px 0 0;font:400 29px/1.3 Newsreader,serif;color:#57534e;max-width:46rem}
.authors{margin:22px 0 0;font:400 20px "Plex Sans",sans-serif;color:#44403c}
img{display:block;width:1200px;height:270px;object-fit:cover}
</style></head><body>
<div class="top"><div>
<div class="meta"><span class="badge">ICLR 2027</span><span>HATS Lab · USC Institute for Creative Technologies</span></div>
<h1>${TITLE}</h1><p class="sub">${SUBTITLE}</p><p class="authors">${AUTHORS.join(" · ")}</p>
</div><svg width="150" height="150" viewBox="0 0 150 150" aria-hidden="true" style="margin-top:8px;flex-shrink:0">${cells}</svg></div>
<img src="/media/ten-views-poster.webp" alt="">
</body></html>`;
writeFileSync(join(DIST, "og-card.html"), card);

const TYPES = { ".html": "text/html", ".woff2": "font/woff2", ".webp": "image/webp" };
const ROOTS = [
  ["/media/", MEDIA],
  ["/", DIST],
];
const server = createServer((req, res) => {
  const path = decodeURIComponent((req.url ?? "/").split("?")[0]);
  for (const [prefix, dir] of ROOTS) {
    if (!path.startsWith(prefix)) continue;
    const file = normalize(join(dir, path.slice(prefix.length)));
    if (!file.startsWith(dir + sep) || !existsSync(file) || !statSync(file).isFile()) break;
    res.writeHead(200, { "Content-Type": TYPES[extname(file)] ?? "application/octet-stream" });
    createReadStream(file).pipe(res);
    return;
  }
  res.writeHead(404).end();
});

server.listen(0, "127.0.0.1", () => {
  const url = `http://127.0.0.1:${server.address().port}/og-card.html`;
  const args = ["-y", `playwright@${PLAYWRIGHT}`, "screenshot", "--viewport-size=1200,630", "--wait-for-timeout=1000", url, OUT];
  spawn("npx", args, { stdio: "inherit" }).on("exit", (code) => {
    server.close();
    if (code !== 0) {
      console.error(`og: screenshot failed. If Chromium is missing, run \`npx playwright@${PLAYWRIGHT} install chromium\`.`);
      process.exit(code ?? 1);
    }
    console.log(`og: wrote ${OUT} (${statSync(OUT).size} bytes)`);
  });
});
