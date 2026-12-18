// Renders the 1200 x 630 social card into ../media/og.png.
// Run `npm run build` first: the card uses the page's self-hosted fonts from dist/assets.
// The script writes dist/og-card.html, serves ./dist and ../media on 127.0.0.1 for one
// headless screenshot (`npx playwright screenshot`), and then stops the server.
import { spawn } from "node:child_process";
import { createReadStream, existsSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { createServer } from "node:http";
import { dirname, extname, join, normalize, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

const SRC = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const DIST = join(SRC, "dist");
const MEDIA = resolve(SRC, "../media");
const OUT = join(MEDIA, "og.png");
const PLAYWRIGHT = process.env.PLAYWRIGHT_VERSION ?? "1.65.1";

// Reuse the built title, author row, fonts and field illustration.
const html = readFileSync(join(DIST, "index.html"), "utf8");
const head = html.match(/<link rel="stylesheet"[^>]*>/g)?.join("");
const intro = html.match(/<div class="hero-intro">([\s\S]*?)<div class="actions">/)?.[1];
if (!head || !intro) throw new Error("The project header changed. Check the social card template.");

const card = `<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Social card</title>
${head}
<style>
  body { width: 1200px; height: 630px; overflow: hidden; }
  .hero { padding: 0; }
  .hero-intro { height: 360px; padding: 42px 0 0; }
  .hero-intro::before { inset: 0 0 -110px; }
  .authors { margin-top: 24px; }
  .affiliation { display: none; }
</style></head><body>
<div class="hero"><div class="hero-intro">${intro}</div>
<img src="/media/ten-views-poster.webp" width="1200" height="270" alt="">
</div></body></html>`;
writeFileSync(join(DIST, "og-card.html"), card);

const TYPES = { ".html": "text/html", ".woff2": "font/woff2", ".webp": "image/webp", ".css": "text/css", ".svg": "image/svg+xml" };
const ROOTS = [
  ["/media/", MEDIA],
  ["/projects/allocentric-shift/media/", MEDIA],
  ["/projects/allocentric-shift/", DIST],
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
  const args = ["-y", "--", `playwright@${PLAYWRIGHT}`, "screenshot", "--viewport-size=1200,630", "--wait-for-timeout=1000", url, OUT];
  // Under npm use the Node CLI directly so Windows does not need to spawn npx.cmd.
  const npm = process.env.npm_execpath;
  const screenshot = npm
    ? spawn(process.execPath, [npm, "exec", ...args], { stdio: "inherit" })
    : spawn("npx", args, { stdio: "inherit" });
  screenshot.on("exit", (code) => {
    server.close();
    if (code !== 0) {
      console.error(`og: screenshot failed. If Chromium is missing, run \`npx playwright@${PLAYWRIGHT} install chromium\`.`);
      process.exit(code ?? 1);
    }
    console.log(`og: wrote ${OUT} (${statSync(OUT).size} bytes)`);
  });
});
