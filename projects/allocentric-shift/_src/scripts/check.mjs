// Release checks for the published page (../index.html, ../assets, ../media). No dependencies.
//   1. Jekyll wrapping: exact front matter, {% raw %} around the body, and only known includes.
//   2. Links: every local URL resolves to a file in this repository or a Jekyll permalink,
//      every #fragment names an id, and no id repeats. External URLs are listed.
//      With --online, each external URL is also requested (HEAD, then GET on failure).
//   3. Jekyll file rules: no published file or folder name starts with "_" or ".".
//   4. Payload: committed size of the page, at most 40 MB in total and 5 MB per file
//      (the explainer video is exempt from the per-file limit).
// Exit code 1 on any failure.
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { dirname, join, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const SRC = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const PAGE_DIR = resolve(SRC, "..");
const REPO = resolve(PAGE_DIR, "../..");
const ORIGIN = "https://hats-ict.github.io";
const PERMALINK = "/allocentric-shift/";
const MB = 1024 * 1024;
const LIMITS = { total: 40 * MB, file: 5 * MB, exempt: new Set(["media/explainer.mp4"]) };
const online = process.argv.includes("--online");

const failures = [];
const fail = (msg) => failures.push(msg);
const ok = (msg) => console.log(`  ok  ${msg}`);

if (!existsSync(join(REPO, "_config.yml"))) throw new Error(`no Jekyll site at ${REPO}`);

// 1. Jekyll wrapping -------------------------------------------------------------------------
const published = readFileSync(join(PAGE_DIR, "index.html"), "utf8");
const front = `---\npermalink: ${PERMALINK}\nlayout: null\n---\n`;
if (!published.startsWith(`${front}{% raw %}`)) fail("index.html must start with the front matter and {% raw %}");
if (!published.trimEnd().endsWith("{% endraw %}")) fail("index.html must end with {% endraw %}");
const liquid = [...published.slice(front.length).matchAll(/\{%-?\s*(.*?)\s*-?%\}/g)].map((m) => m[1]);
const includes = [];
for (const tag of liquid) {
  const inc = tag.match(/^include\s+([\w.-]+)$/);
  if (inc) includes.push(inc[1]);
  else if (tag !== "raw" && tag !== "endraw") fail(`unexpected Liquid tag {% ${tag} %}`);
}
for (const f of includes) if (!existsSync(join(REPO, "_includes", f))) fail(`missing include _includes/${f}`);
const opens = liquid.filter((t) => t === "raw").length;
if (opens !== liquid.filter((t) => t === "endraw").length) fail("unbalanced raw and endraw tags");
ok(`front matter, ${opens} raw blocks, includes: ${includes.join(", ") || "none"}`);

const html = published.slice(front.length).replace(/\{%-?\s*(raw|endraw|include [\w.-]+)\s*-?%\}/g, "");

// 2. Links -----------------------------------------------------------------------------------
const ids = [...html.matchAll(/\sid="([^"]+)"/g)].map((m) => m[1]);
const dupes = [...new Set(ids.filter((id, i) => ids.indexOf(id) !== i))];
if (dupes.length) fail(`duplicate ids: ${dupes.join(", ")}`);
else ok(`${ids.length} ids, all unique`);

const urls = new Set();
for (const m of html.matchAll(/\s(?:src|href|poster)="([^"]+)"/g)) urls.add(m[1]);
// Meta content holds prose, colors and MIME types as well. Only URL-shaped values are links.
for (const m of html.matchAll(/\scontent="((?:https?:)?\/[^"]*)"/g)) urls.add(m[1]);
for (const m of html.matchAll(/\ssrcset="([^"]+)"/g)) for (const part of m[1].split(",")) urls.add(part.trim().split(/\s+/)[0]);
for (const css of readdirSync(join(PAGE_DIR, "assets")).filter((f) => f.endsWith(".css"))) {
  for (const m of readFileSync(join(PAGE_DIR, "assets", css), "utf8").matchAll(/url\(\s*["']?([^"')]+)["']?\s*\)/g)) {
    if (!m[1].startsWith("data:")) urls.add(m[1].startsWith("/") || /^https?:/.test(m[1]) ? m[1] : `/projects/allocentric-shift/assets/${m[1].replace(/^\.\//, "")}`);
  }
}

// Jekyll permalinks declared in front matter anywhere in the site sources.
const SKIP = new Set([".git", "_site", "node_modules", "vendor", ".jekyll-cache", ".bundle", "_src"]);
const permalinks = new Map();
(function walk(dir) {
  for (const e of readdirSync(dir, { withFileTypes: true })) {
    if (SKIP.has(e.name)) continue;
    const p = join(dir, e.name);
    if (e.isDirectory()) walk(p);
    else if (/\.(html|md|markdown)$/.test(e.name) && statSync(p).size < 4 * MB) {
      const fm = readFileSync(p, "utf8").match(/^---\r?\n([\s\S]*?)\r?\n---/);
      const link = fm?.[1].match(/^permalink:\s*["']?([^"'\s]+)/m);
      if (link) permalinks.set(link[1].replace(/\/?$/, "/"), relative(REPO, p));
    }
  }
})(REPO);

const resolveLocal = (path) => {
  const clean = decodeURIComponent(path.split(/[?#]/)[0]);
  const file = join(REPO, clean);
  if (clean.split("/").some((seg) => /^[_.]/.test(seg))) return null; // Jekyll would not publish it
  if (existsSync(file) && statSync(file).isFile()) return relative(REPO, file);
  if (existsSync(join(file, "index.html"))) return relative(REPO, join(file, "index.html"));
  if (existsSync(`${file.replace(/\/$/, "")}.html`)) return relative(REPO, `${file.replace(/\/$/, "")}.html`);
  return permalinks.get(clean.replace(/\/?$/, "/")) ?? null;
};

const external = [];
// Standalone project pages shouldn't send visitors to the host site's navigation.
for (const [, href] of html.matchAll(/<a\s[^>]*?href="([^"]+)"/g)) {
  const target = new URL(href, ORIGIN + PERMALINK);
  if (target.origin === ORIGIN && !target.pathname.startsWith(PERMALINK) &&
      !target.pathname.startsWith("/projects/allocentric-shift/")) {
    fail(`link leaves the project for the host site: ${href}`);
  }
}
let local = 0;
let fragments = 0;
for (const raw of [...urls].sort()) {
  const url = raw.replace(/&amp;/g, "&");
  if (url.startsWith("#")) {
    fragments++;
    if (!ids.includes(url.slice(1))) fail(`fragment ${url} has no matching id`);
  } else if (url.startsWith(ORIGIN + "/") || url.startsWith("/")) {
    const path = url.startsWith(ORIGIN) ? url.slice(ORIGIN.length) : url;
    if (path.startsWith("//")) external.push(`https:${path}`);
    else if (path === PERMALINK) local++;
    else if (resolveLocal(path)) local++;
    else fail(`local URL does not resolve: ${url}`);
  } else if (/^https?:\/\//.test(url)) external.push(url);
  else if (!/^(mailto:|data:|tel:)/.test(url)) fail(`relative URL (use an absolute path): ${url}`);
}
ok(`${local} local URLs resolve, ${fragments} fragments match ids`);
console.log(`  --  ${external.length} external URLs:`);
for (const u of external) console.log(`        ${u}`);

if (online) {
  for (const u of external) {
    let status = 0;
    try {
      status = (await fetch(u, { method: "HEAD", redirect: "follow" })).status;
      if (status >= 400) status = (await fetch(u, { redirect: "follow" })).status;
    } catch (e) {
      status = String(e.cause?.code ?? e.message);
    }
    const good = typeof status === "number" && status < 400;
    // LinkedIn answers automated requests with 999. Treat it as reachable but say so.
    if (status === 999) console.log(`  ??  ${status} ${u} (blocks automated requests)`);
    else if (good) ok(`${status} ${u}`);
    else fail(`external URL failed (${status}): ${u}`);
  }
}

// 3. Jekyll file rules and 4. payload ---------------------------------------------------------
const files = [];
(function walk(dir) {
  for (const e of readdirSync(dir, { withFileTypes: true })) {
    const p = join(dir, e.name);
    const rel = relative(PAGE_DIR, p).replaceAll("\\", "/");
    if (rel === "_src") continue; // build source, excluded by Jekyll and counted below
    if (/^[_.]/.test(e.name)) fail(`Jekyll would skip ${rel}`);
    if (e.isDirectory()) walk(p);
    else files.push({ rel, size: statSync(p).size });
  }
})(PAGE_DIR);

const srcFiles = [];
(function walk(dir) {
  for (const e of readdirSync(dir, { withFileTypes: true })) {
    if (["node_modules", "dist", ".astro"].includes(e.name)) continue;
    const p = join(dir, e.name);
    if (dir === join(SRC, "video") && ["exports", "__pycache__"].includes(e.name)) continue;
    if (e.isDirectory()) walk(p);
    else srcFiles.push({ rel: relative(PAGE_DIR, p), size: statSync(p).size });
  }
})(join(PAGE_DIR, "_src"));

const fmt = (n) => (n >= MB ? `${(n / MB).toFixed(2)} MB` : `${(n / 1024).toFixed(1)} KB`);
const sum = (list) => list.reduce((a, f) => a + f.size, 0);
const total = sum(files) + sum(srcFiles);
console.log("  --  published files:");
for (const f of files.sort((a, b) => b.size - a.size)) {
  console.log(`        ${fmt(f.size).padStart(9)}  ${f.rel}`);
  if (f.size > LIMITS.file && !LIMITS.exempt.has(f.rel)) fail(`${f.rel} is ${fmt(f.size)}, above the 5 MB per-file limit`);
}
console.log(`  --  published ${fmt(sum(files))} in ${files.length} files, source ${fmt(sum(srcFiles))} in ${srcFiles.length} files`);
if (total > LIMITS.total) fail(`committed payload ${fmt(total)} is above 40 MB`);
else ok(`committed payload ${fmt(total)} (limit 40 MB)`);

if (failures.length) {
  console.error(`\n${failures.length} check(s) failed:`);
  for (const f of failures) console.error(`  FAIL ${f}`);
  process.exit(1);
}
console.log("\nall checks passed");
