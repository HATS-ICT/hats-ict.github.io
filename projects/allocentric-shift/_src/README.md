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
names an id and no id repeats, that the page has no navigation back to the host site,
that no published name starts with `_` or `.`, and the payload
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

- **Text** lives in `src/pages/index.astro`. The source references for the results are in the
  chart components and data files.
- **Numbers** for the charts live in `src/data/`. `location_probe_cells.csv` is a verbatim copy of
  the paper's `figures/data/location_probe_cells.csv` (Table 22). `paper.ts` holds the self-speed
  R² (Table 21), the match-held-out arms with encoder seeds (Table 4a, Tables 30-31), the ViZDoom
  returns (Table 6), the dataset statistics (Sec. 3) and the task suite (Table 1).
- **Hero links, authors and BibTeX entries** live in `src/config.ts`.
- **arXiv.** Set `ARXIV_ID` in `src/config.ts` (marked `TODO-ARXIV`) and rebuild. This enables the
  Paper button and adds the arXiv identifier to the JSON-LD and the `citation_pdf_url` meta tag.

### Explainer video

The hero plays `../media/explainer.mp4` on demand and uses `../media/explainer-poster.webp`.
The 3:32.5 video has on-screen narration, original instrumental music and sound effects.
The interactive ten-view clip in the dataset section is independent of the hero.
See [the render notes](video/README.md) to regenerate both social versions and check the QR codes.
Run `npm run build` and `npm run check` after replacing the hero files.

### Media

The committed files in `../media` were produced from the paper figures and the public X-EGO-CS Dataset
assets with ffmpeg, poppler (`pdftoppm`, `pdftocairo`), libwebp (`cwebp`) and svgo. To regenerate,
with `PAPER` pointing at the paper sources:

The dataset demo uses [X-EGO-CS Dataset](https://huggingface.co/datasets/wangyz1999/X-EGO-CS)
match `1-83d8c953-8d07-4aea-aa5d-ca1573fcf25c-1-1`, round 13, seconds 14 through 28.
The full-round link points to the earlier dataset demo, from a different round.

1. Select the ten matching rows of `manifest/clips.csv`, ordered by `side` and then `steamid`.
2. For each 1280 × 720 input at `video_path`, seek to `14 + video_offset_sec` seconds.
   Use `fps=24:start_time=0,scale=640:360:flags=lanczos,setsar=1` on each stream.
3. Combine with `xstack=inputs=10:grid=5x2:shortest=1` and encode 336 frames without audio.
   Use two-pass libx264 at 2870k, 24 fps, yuv420p, GOP 48, medium preset, faststart.
   The result is a 3200 × 720 loop under 5 MiB.

```
ffmpeg -ss 6 -i ten-views.mp4 -frames:v 1 -c:v libwebp -quality 90 ten-views-poster.webp

# Fig. 1 overview at two widths
pdftoppm -r 300 -png -singlefile "$PAPER/figures/overview.pdf" overview
cwebp -q 82 -resize 2400 0 overview.png -o overview-2400.webp
cwebp -q 82 -resize 1200 0 overview.png -o overview-1200.webp

# Fig. 6 and Fig. 7 as optimized SVG
pdftocairo -svg "$PAPER/figures/teammate_similarity.pdf" ts.svg && npx svgo ts.svg -o teammate-similarity.svg
pdftocairo -svg "$PAPER/figures/semantic_robustness.pdf" sr.svg && npx svgo sr.svg -o concept-ranks.svg

# ViZDoom demo (episode 000041, original 1184 × 320 MP4), poster and fallback still
ffmpeg -ss 1.4 -i vizdoom.mp4 -frames:v 1 -c:v libwebp -quality 90 vizdoom-poster.webp
cwebp -q 82 -resize 1200 0 "$PAPER/imgs/doom.jpg" -o vizdoom.webp
```

## Design notes

- The hero contains the project resource links. The project mark is used only as a favicon.
  The tactical illustration in `src/styles/field.svg` is decorative. The social card uses the hero.
- Space Grotesk, Inter and IBM Plex Mono are self-hosted. The hero uses mint and orange
  for the two teams. In charts, teal marks show CECL and slate marks show the baseline.
- The ten viewpoints share a single video and timeline. Selecting a tile changes the crop
  while preserving playback position. Each source tile is 640 × 360 pixels.
- Charts are SVG rendered at build time, with a hover and focus tooltip, keyboard access, and a
  data table for the location results. Math is rendered at build time to SVG with MathJax, so the
  page loads no math fonts or scripts.
- Motion respects `prefers-reduced-motion`. The ten-view loop plays only while visible and never
  automatically under reduced motion.
