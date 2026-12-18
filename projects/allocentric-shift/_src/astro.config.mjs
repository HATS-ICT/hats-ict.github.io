import { createReadStream, statSync } from "node:fs";
import { extname, join, normalize, sep } from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig } from "astro/config";
import tailwindcss from "@tailwindcss/vite";

// The page is served at /allocentric-shift/ (Jekyll permalink), and every asset lives
// under /projects/allocentric-shift/. Astro builds into ./dist, and scripts/postbuild.mjs
// copies index.html and assets/ one level up. Large media stay in ../media and are never
// copied, so the repository holds one copy of each video and image.
const BASE = "/projects/allocentric-shift";
const MEDIA_DIR = fileURLToPath(new URL("../media/", import.meta.url));

const MIME = {
  ".mp4": "video/mp4",
  ".webp": "image/webp",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".svg": "image/svg+xml",
};

/** "TenViews.astro_astro_type_script_index_0_lang" -> "tenviews", "index@_@astro.css" -> "index". */
function tidy(name) {
  const stem = name.replace(/\.[a-z0-9]+$/i, "").replace(/\.astro.*$/, "").replace(/@.*$/, "");
  return stem.toLowerCase().replace(/[^a-z0-9-]+/g, "-").replace(/^-+|-+$/g, "") || "asset";
}

/** Serves ../media at BASE/media/ during `astro dev`, so dev and production share URLs. */
function serveMedia() {
  return {
    name: "serve-project-media",
    configureServer(server) {
      server.middlewares.use(`${BASE}/media/`, (req, res, next) => {
        const rel = decodeURIComponent((req.url ?? "").split("?")[0]);
        const file = normalize(join(MEDIA_DIR, rel));
        if (!file.startsWith(MEDIA_DIR.replace(/[\\/]$/, "") + sep)) return next();
        try {
          const { size } = statSync(file);
          res.setHeader("Content-Type", MIME[extname(file)] ?? "application/octet-stream");
          res.setHeader("Content-Length", size);
          createReadStream(file).pipe(res);
        } catch {
          next();
        }
      });
    },
  };
}

export default defineConfig({
  site: "https://hats-ict.github.io",
  base: BASE,
  trailingSlash: "ignore",
  // Jekyll drops directories that start with an underscore, so the default `_astro` is renamed.
  build: { assets: "assets", inlineStylesheets: "never", format: "directory" },
  compressHTML: true,
  devToolbar: { enabled: false },
  server: { host: "127.0.0.1" },
  vite: {
    plugins: [tailwindcss(), serveMedia()],
    build: {
      assetsInlineLimit: 0,
      rollupOptions: {
        output: {
          // Readable hashed names that never start with "_" or ".", which Jekyll would skip.
          entryFileNames: (chunk) => `assets/${tidy(chunk.name)}.[hash].js`,
          chunkFileNames: (chunk) => `assets/${tidy(chunk.name)}.[hash].js`,
          assetFileNames: (asset) => `assets/${tidy(asset.names?.[0] ?? asset.name ?? "asset")}.[hash][extname]`,
        },
      },
    },
  },
});
