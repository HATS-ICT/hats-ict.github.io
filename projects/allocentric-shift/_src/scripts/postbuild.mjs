// Publishes the Astro build (./dist) into the Jekyll site folder (..).
//   - index.html gets Jekyll front matter (permalink /allocentric-shift/, no layout) and is
//     wrapped in {% raw %} so Liquid never parses it. The one exception is the lab's
//     analytics include, which replaces the x-jekyll-include marker in <head>.
//   - assets/ is mirrored, removing stale hashed files.
//   - ../media is the committed source of every video and image and is never touched.
import { cpSync, existsSync, mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const SRC = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const DIST = join(SRC, "dist");
const OUT = resolve(SRC, "..");
const PERMALINK = "/allocentric-shift/";

let html = readFileSync(join(DIST, "index.html"), "utf8");
if (/\{%-?\s*(raw|endraw)\s*-?%\}/.test(html)) throw new Error("build output contains a Liquid raw tag");

const marker = /<meta name="?x-jekyll-include"? content="?([\w.-]+\.html)"?\s*\/?>/g;
const includes = [...html.matchAll(marker)].map((m) => m[1]);
html = html.replace(marker, (_, file) => `{% endraw %}{% include ${file} %}{% raw %}`);

const frontMatter = `---\npermalink: ${PERMALINK}\nlayout: null\n---\n`;
writeFileSync(join(OUT, "index.html"), `${frontMatter}{% raw %}${html}{% endraw %}\n`);

const outAssets = join(OUT, "assets");
rmSync(outAssets, { recursive: true, force: true });
mkdirSync(outAssets, { recursive: true });
if (existsSync(join(DIST, "assets"))) cpSync(join(DIST, "assets"), outAssets, { recursive: true });

const bad = readdirSync(outAssets).filter((f) => /^[_.]/.test(f));
if (bad.length) throw new Error(`asset names Jekyll would skip: ${bad.join(", ")}`);

console.log(
  `postbuild: wrote ${join(OUT, "index.html")} (permalink ${PERMALINK}, includes: ${includes.join(", ") || "none"}) ` +
    `and ${readdirSync(outAssets).length} files in assets/`,
);
