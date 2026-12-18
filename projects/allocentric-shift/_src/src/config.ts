import { existsSync } from "node:fs";
import { resolve } from "node:path";

/** URL prefix of every committed file of this page (the page itself is served at PAGE_URL). */
export const BASE = "/projects/allocentric-shift";
export const MEDIA = `${BASE}/media`;
export const PAGE_URL = "https://hats-ict.github.io/allocentric-shift/";
export const SITE_ORIGIN = "https://hats-ict.github.io";

/** Optional arXiv metadata for the ICLR 2027 paper, independent of its OpenReview link. */
export const ARXIV_ID: string | null = null; // TODO-ARXIV

export const LINKS = {
  paper: "https://openreview.net/forum?id=i1SbXixzzz",
  code: "https://github.com/HATS-ICT/allocentric-learn",
  dataset: "https://huggingface.co/datasets/wangyz1999/X-EGO-CS",
  pipeline: "https://github.com/wangyz1999/multi-ego-cs",
  doom: "https://github.com/HATS-ICT/X-Ego-DOOM",
} as const;

/**
 * The wide render in video/ produces a 212.5-second web encode and poster in ../media/.
 * Rebuild after rendering to include the video and any optional English caption track.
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
  "CECL learns from synchronized multi-ego video in the X-EGO-CS Dataset. A 33-task benchmark reveals a trade-off between locating others and estimating self-motion. ICLR 2027.";

export const BIBTEX = `@inproceedings{wang2027allocentric,
  title     = {The Allocentric Shift: Multi-Ego Contrastive Perceptual Alignment from Coordinated Behavior},
  author    = {Wang, Yunzhe and Hans, Soham and Ustun, Volkan},
  booktitle = {International Conference on Learning Representations (ICLR)},
  year      = {2027},
  url       = {${LINKS.paper}}
}`;

export const PRIOR_WORK = [
  {
    name: "GameplayQA",
    venue: "ACL 2026",
    entry: `@inproceedings{wang-etal-2026-gameplayqa,
  title     = {{GameplayQA}: A Benchmarking Framework for Decision-Dense {POV}-Synced Multi-Video Understanding of {3D} Virtual Agents},
  author    = {Wang, Yunzhe and Xu, Runhui and Zheng, Kexin and Zhang, Tianyi and Kogundi, Jayavibhav Niranjan and Hans, Soham and Ustun, Volkan},
  booktitle = {Proceedings of the 64th Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers)},
  publisher = {Association for Computational Linguistics},
  pages     = {34333--34355},
  year      = {2026},
  doi       = {10.18653/v1/2026.acl-long.1585}
}`,
  },
  {
    name: "X-Ego",
    venue: "arXiv 2025",
    entry: `@article{wang2025xego,
  title   = {{X-Ego}: Acquiring Team-Level Tactical Situational Awareness via Cross-Egocentric Contrastive Video Representation Learning},
  author  = {Wang, Yunzhe and Hans, Soham and Ustun, Volkan},
  journal = {arXiv preprint arXiv:2510.19150},
  year    = {2025},
  doi     = {10.48550/arXiv.2510.19150}
}`,
  },
  {
    name: "Egocentric Team AI",
    venue: "AAAI Symposium Series 2026",
    entry: `@inproceedings{hans2026egocentric,
  title     = {Egocentric Team {AI}: Enabling Tactical Reasoning from the Operator's View},
  author    = {Hans, Soham and Wang, Yunzhe and Ustun, Volkan},
  booktitle = {Proceedings of the AAAI Symposium Series},
  volume    = {8},
  number    = {1},
  pages     = {45--49},
  year      = {2026},
  doi       = {10.1609/aaaiss.v8i1.42516}
}`,
  },
] as const;
