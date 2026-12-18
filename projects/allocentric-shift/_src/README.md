# The Allocentric Shift: project page source

Source of the ICLR 2027 project page at <https://hats-ict.github.io/allocentric-shift/>.
The page is built with Astro and Tailwind CSS and published as static files inside the HATS lab
Jekyll site, which GitHub Pages builds natively.

## Layout

```
projects/allocentric-shift/
  index.html   generated, committed. Jekyll front matter sets permalink /allocentric-shift/
  assets/      generated, committed. CSS, fonts and scripts with hashed names
  media/       committed by hand. Videos, figures, author photos, social card
  _src/        this folder. Jekyll skips it because the name starts with "_"
```

Every file of the page is served under `/projects/allocentric-shift/`, and the page itself under
`/allocentric-shift/`. All URLs in the HTML are absolute paths, so both locations resolve.

## Commands

Run these from this folder with Node 20 or newer (tested with Node 22) and npm.

| Command | What it does |
|---|---|
| `npm ci` | Install the locked dependencies into `node_modules/` (untracked). |
| `npm run dev` | Development server at <http://127.0.0.1:4321/projects/allocentric-shift/>. `../media` is served at the production URLs. |
| `npm run build` | Build into `dist/`, then write `../index.html` and mirror `../assets/` (`scripts/postbuild.mjs`). |
| `npm run check` | Validate the built HTML (html-validate) and run the release checks below. |
| `npm run check:online` | Release checks plus an HTTP request to every external link. |
| `npm run og` | Render the 1200 x 630 social card into `../media/og.png` (needs `npm run build` first). |

`npm run check` (`scripts/check.mjs`) verifies the front matter and `{% raw %}` wrapping, that
every local URL resolves to a file or Jekyll permalink in this repository, that every `#fragment`
names an id and no id repeats, that no published name starts with `_` or `.`, and the payload
budget (40 MB in total, 5 MB per file, with the explainer video exempt from the per-file limit).

After building, commit `index.html`, `assets/` and any changed `media/` files together.

### Verify with Jekyll

From the repository root:

```
bundle exec jekyll build
# The page is at _site/allocentric-shift/index.html, its files at _site/projects/allocentric-shift/
bundle exec jekyll serve --host 127.0.0.1
# Then open http://127.0.0.1:4000/allocentric-shift/
```

## How the page fits into Jekyll

- `scripts/postbuild.mjs` prepends `permalink: /allocentric-shift/` and `layout: null`, and wraps
  the HTML in `{% raw %}` and `{% endraw %}` so Liquid leaves it unchanged.
- The lab's analytics snippet is the one Liquid include. The page head carries
  `<meta name="x-jekyll-include" content="google-analytics.html">`, which the postbuild step
  replaces with `{% include google-analytics.html %}` outside the raw block.
- Jekyll ignores files and folders whose names start with `_` or `.`, so build output must never use
  such names. The postbuild step and `npm run check` both enforce this.

## Updating content

- **Text** lives in `src/pages/index.astro`. Every number on the page comes from the camera-ready
  paper, and each section cites its source (Sec., Fig., Table, Appendix).
- **Numbers** for the charts live in `src/data/`. `location_probe_cells.csv` is a verbatim copy of
  the paper's `figures/data/location_probe_cells.csv` (Table 22). `paper.ts` holds the self-speed
  R² (Table 21), the match-held-out arms with encoder seeds (Table 4a, Tables 30-31), the ViZDoom
  returns (Table 6), the dataset statistics (Sec. 3) and the task suite (Table 1).
- **Links and authors** live in `src/config.ts`.
- **arXiv.** Set `ARXIV_ID` in `src/config.ts` (marked `TODO-ARXIV`) and rebuild. This enables the
  Paper button and adds the arXiv identifier to the JSON-LD and the `citation_pdf_url` meta tag.

### Explainer video

1. Encode the master (H.264 High profile, 1920 x 1080, yuv420p, AAC, at most 25 MB, faststart):

   ```
   ffmpeg -i master.mov -c:v libx264 -preset slow -crf 22 -maxrate 2M -bufsize 4M \
     -pix_fmt yuv420p -c:a aac -b:a 128k -movflags +faststart explainer.mp4
   ```

2. Save it as `../media/explainer.mp4`. Optionally add a 1920 x 1080 poster at
   `../media/explainer-poster.webp` and English captions at `../media/explainer.en.vtt`.
3. Run `npm run build` and `npm run check`, then commit `index.html` and the media files.

Until `explainer.mp4` exists, the slot shows a "Video coming soon" state. No code change is needed
when the file arrives.

### Media

The committed files in `../media` were produced from the paper figures and the public X-EGO-CS
assets with ffmpeg, poppler (`pdftoppm`, `pdftocairo`), libwebp (`cwebp`) and svgo. To regenerate,
with `PAPER` pointing at the paper sources:

```
# Ten-view loop from the X-EGO-CS dataset demo video: 1440 x 324, 24 fps, muted, at most 4 MB
ffmpeg -i multi-ego-sync-demo-pistol-h264.mp4 -an -vf "scale=1440:-2,fps=24" -c:v libx264 -preset slow \
  -b:v 440k -pass 1 -f mp4 /dev/null
ffmpeg -i multi-ego-sync-demo-pistol-h264.mp4 -an -vf "scale=1440:-2,fps=24" -c:v libx264 -preset slow \
  -b:v 440k -pass 2 -map_metadata -1 -movflags +faststart ten-views.mp4
ffmpeg -ss 20 -i ten-views.mp4 -frames:v 1 poster.png && cwebp -q 80 poster.png -o ten-views-poster.webp

# Fig. 1 overview at two widths
pdftoppm -r 300 -png -singlefile "$PAPER/figures/overview.pdf" overview
cwebp -q 82 -resize 2400 0 overview.png -o overview-2400.webp
cwebp -q 82 -resize 1200 0 overview.png -o overview-1200.webp

# Fig. 6 and Fig. 7 as optimized SVG
pdftocairo -svg "$PAPER/figures/teammate_similarity.pdf" ts.svg && npx svgo ts.svg -o teammate-similarity.svg
pdftocairo -svg "$PAPER/figures/semantic_robustness.pdf" sr.svg && npx svgo sr.svg -o concept-ranks.svg

# ViZDoom frame (Fig. 14) and author photos (256 x 256)
cwebp -q 82 -resize 1200 0 "$PAPER/imgs/doom.jpg" -o vizdoom.webp
```

## Design notes

- Type: Newsreader (display), IBM Plex Sans (text), IBM Plex Mono (labels), all self-hosted.
- Colors follow the lab site: paper `#faf9f6`, ink `#1c1917`, cardinal `#990000` for text accents.
  Chart marks use `#b3261e` for CECL and `#8f8a85` for the frozen baseline. The pair was checked
  with a palette validator (lightness band, chroma, color-vision-deficiency separation, and contrast
  of at least 3:1 against the surface), and the baseline also differs in shape (hollow ring).
- Charts are SVG rendered at build time, with a hover and focus tooltip, keyboard access, and a
  data table for the location results. Math is rendered at build time to SVG with MathJax, so the
  page loads no math fonts or scripts.
- Motion respects `prefers-reduced-motion`. The ten-view loop plays only while visible and never
  under reduced motion.
