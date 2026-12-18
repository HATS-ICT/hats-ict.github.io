# The Allocentric Shift video

Both MP4s share a 3:32.5 timeline, stereo score, effects and on-screen narration.
The square version rearranges the recordings, chart annotations, demo and credits for a phone.

| File in `exports/` | Use |
| --- | --- |
| `allocentric-shift_16x9.mp4` | 1920 × 1080 for Hugging Face Daily Papers |
| `allocentric-shift_1x1.mp4` | 1080 × 1080 for LinkedIn |
| Matching PNGs | Title artwork for uploaders with a thumbnail option |

Only the two-pass web encode at `../../media/explainer.mp4` and the hero's separate WebP poster are published with the site. Social exports are local and ignored by Git. The poster uses the single-observation question to avoid repeating the title above the player.

## Render

From the Astro source directory (`_src`), first install the page dependencies using `npm ci` if needed. The renderer uses the same font files as the page. Use a Python 3.12 environment and run the following from `video/`.

```sh
python -m pip install -r requirements.txt
python story.py
python render.py --sheet 0 11 16 21 25 30 41 48 62 72 82 86 91 96 100 104 117 122 128 138 143 150 156 161 171 179 190 195 202 209
python render.py --score
python render.py
python verify.py
```

`--aspect wide` or `--aspect square` renders one layout. `--still 0 42 84` samples full-resolution frames. The waveform, preview sheets and diagnostic logs are stored in `../.astro/film/`. Run `--score` again after changing timing or sound. The wide render generates the web copy in the site's media folder, budgeting space for fast motion. Rebuild the page after rendering.

The files use AVC High, BT.709, 4:2:0, 30 frames per second, fast start and 48 kHz stereo AAC. The test decodes every frame and measures the encoded audio. It checks the closing codes at full width, 720 and 540 pixels wide against `PAGE_URL`, `LINKS.code` and `LINKS.dataset` from `src/config.ts`. Codes are checked for the exact destination text, independent of whether the pages are live.

## Story and sources

| Seconds | Visual and evidence |
| --- | --- |
| 0–23.75 | A soccer drill, delivery robots and autonomous cars introduce synchronized multi-ego video and the need for a self-supervised objective. These animations are illustrations. The soccer pitch and three camera projections use shared coordinates. |
| 23.75–38.75 | The observer and the crates illustrate [egocentric and allocentric reference frames](https://pmc.ncbi.nlm.nih.gov/articles/PMC8549915/). The player locations on the isometric map are illustrative. |
| 38.75–43.75 | The X-EGO-CS Dataset segment combines synchronized recordings from `ten-views.mp4`. Section 3 reports 273 hours, 101 matches and eight maps. |
| 43.75–68.75 | The encoder and projector produce normalized embeddings. The 9 × 9 example applies the team, round and time rule to three groups and excludes the diagonal. |
| 68.75–83.75 | We adapt [SigLIP](https://arxiv.org/abs/2303.15343) from image–text pairs to pairs of clips. Equation 1 is split into the score and objective. `equations.mjs` uses MathJax and Sharp in the page’s Node installation to render the notation automatically. |
| 83.75–101.25 | Figures 1 and 9 and Tables 1 and 7. Game logs supply the labels for 33 tasks. The Mirage illustration uses one real round, with two teammates at each bombsite. The interface mask uses the original 1280 × 720 rectangles. |
| 101.25–120 | Figure 4 and Tables 21–22. The 32 Mirage comparisons use `src/data/location_probe_cells.csv`. The four self-speed R² pairs come from `src/data/paper.ts`. |
| 120–151.25 | Table 4, Section 6 and Appendix L. We compare positive-pair rules, timing with matched group sizes and identical 23-way region tests. Five disjoint-region differences at +5 s come from `results/paper_data/restricted_forecast_pairs.csv`. |
| 151.25–163.75 | Figure 6. `similarity.json` contains distance edges, time offsets, B and C estimates and match-clustered intervals from `results/teammate_similarity/distance_time_results.json`. Section 5.5 reports the pooled far-pair scores. |
| 163.75–185 | Table 5 and Appendix J. The prompts use the published templates and vocabulary. We compute group means from `rank_changes.json`, an extract of the residuals in `results/paper_data/residualized_per_pair.csv`. |
| 185–200 | The separate ViZDoom test uses `vizdoom.mp4`. At 5M frames, Table 6 reports the interquartile mean of normalized evaluation return over three seeds. |
| 200–212.5 | The conclusion shows the self vs. other trade-off. The authors, University of Southern California and three QR links follow. |

### Mirage region plot

The video and homepage read `mirage.json`. To derive it again, run `python regions.py <path-to-mirage/trajectory>` with the X-EGO-CS Dataset. The input folders follow the match/player/round layout. The script samples the first tick of every ten, keeping 2,918,982 living-player positions with one of the 23 Mirage labels from `task_definitions.py`. Locations are projected onto a 16-unit grid, with north up. Each occupied cell takes the most frequent label after smoothing the square-root counts. The shapes approximate the regions, particularly where walkable surfaces overlap vertically. They are used only to illustrate the labels. Evaluation uses the game log’s place field.

The selected four-second track ends with the observer in Underpass and two teammates each at A and B. The blue dot marks the observer. The four green dots mark teammates. No names or player IDs are stored. The movement is sped up in the film. The isometric perspective drawing and the first-person recordings are separate illustrations.

The soundtrack is synthesized in `sound.py`. No game audio, speech or recorded music is used. The code in `story.py` prints the entire caption list, reading times and word counts.
