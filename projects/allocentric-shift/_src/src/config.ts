import { existsSync } from "node:fs";
import { resolve } from "node:path";

/** URL prefix of every committed file of this page (the page itself is served at PAGE_URL). */
export const BASE = "/projects/allocentric-shift";
export const MEDIA = `${BASE}/media`;
export const PAGE_URL = "https://hats-ict.github.io/allocentric-shift/";
export const SITE_ORIGIN = "https://hats-ict.github.io";

/** The new arXiv ID of the ICLR 2027 paper is pending. Set it here to enable the Paper button. */
export const ARXIV_ID: string | null = null; // TODO-ARXIV

export const LINKS = {
  paper: ARXIV_ID ? `https://arxiv.org/abs/${ARXIV_ID}` : null,
  code: "https://github.com/HATS-ICT/allocentric-learn",
  dataset: "https://huggingface.co/datasets/wangyz1999/X-EGO-CS",
  xego: "https://arxiv.org/abs/2510.19150",
  xegoCode: "https://github.com/HATS-ICT/x-ego",
  pipeline: "https://github.com/wangyz1999/multi-ego-cs",
  doom: "https://github.com/HATS-ICT/X-Ego-DOOM",
  gameplayqa: "/gameplayqa/",
  lab: "/",
} as const;

/**
 * Explainer video (about 90 s, self-hosted). Drop the encoded file at ../media/explainer.mp4
 * (optionally with ../media/explainer-poster.webp and English captions at ../media/explainer.en.vtt),
 * then rebuild. Until the file exists, the slot shows a "Video coming soon" state. Recommended
 * encode: H.264 High profile, 1920x1080, yuv420p, AAC audio, at most 25 MB (the rate cap keeps
 * 90 s under about 24 MB), with the moov atom first for progressive playback:
 *   ffmpeg -i master.mov -c:v libx264 -preset slow -crf 22 -maxrate 2M -bufsize 4M \
 *     -pix_fmt yuv420p -c:a aac -b:a 128k -movflags +faststart explainer.mp4
 */
export const EXPLAINER = {
  src: `${MEDIA}/explainer.mp4`,
  poster: `${MEDIA}/explainer-poster.webp`,
  captions: `${MEDIA}/explainer.en.vtt`,
} as const;

// Build scripts run from _src/, so ../media is the committed media folder.
const mediaFile = (name: string) => resolve(process.cwd(), "../media", name);
export const explainerState = () => ({
  video: existsSync(mediaFile("explainer.mp4")),
  poster: existsSync(mediaFile("explainer-poster.webp")),
  captions: existsSync(mediaFile("explainer.en.vtt")),
});

export const AUTHORS = [
  { name: "Yunzhe Wang", url: "https://yunzhe.wang/", photo: `${MEDIA}/yunzhe.webp` },
  { name: "Soham Hans", url: "https://www.linkedin.com/in/soham-hans-b6295215a/", photo: `${MEDIA}/soham.webp` },
  { name: "Volkan Ustun", url: "https://www.linkedin.com/in/volkan-ustun-9883a74/", photo: `${MEDIA}/volkan.webp` },
] as const;

export const TITLE = "The Allocentric Shift";
export const SUBTITLE = "Multi-Ego Contrastive Perceptual Alignment from Coordinated Behavior";
export const FULL_TITLE = `${TITLE}: ${SUBTITLE}`;
export const DESCRIPTION =
  "Cross-Ego Contrastive Learning aligns teammates' synchronized first-person views. On X-Ego-CS, 273 hours of Counter-Strike 2 gameplay, alignment makes other players' locations more predictable from one view at a cost to the observer's own motion. ICLR 2027.";

export const BIBTEX = `@inproceedings{wang2027allocentric,
  title     = {The Allocentric Shift: Multi-Ego Contrastive Perceptual Alignment from Coordinated Behavior},
  author    = {Wang, Yunzhe and Hans, Soham and Ustun, Volkan},
  booktitle = {International Conference on Learning Representations (ICLR)},
  year      = {2027}
}`;
