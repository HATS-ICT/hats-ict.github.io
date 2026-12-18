// Render notation as transparent, supersampled glyphs for the Skia video renderer.
import { mathjax } from "mathjax-full/js/mathjax.js";
import { TeX } from "mathjax-full/js/input/tex.js";
import { SVG } from "mathjax-full/js/output/svg.js";
import { liteAdaptor } from "mathjax-full/js/adaptors/liteAdaptor.js";
import { RegisterHTMLHandler } from "mathjax-full/js/handlers/html.js";
import { AllPackages } from "mathjax-full/js/input/tex/AllPackages.js";
import sharp from "sharp";
import { mkdir } from "node:fs/promises";

const adaptor = liteAdaptor();
RegisterHTMLHandler(adaptor);
const doc = mathjax.document("", {
  InputJax: new TeX({ packages: AllPackages }),
  OutputJax: new SVG({ fontCache: "none" }),
});
const out = new URL("../.astro/film/", import.meta.url);
await mkdir(out, { recursive: true });
const eq = {
  score: "s_{ij}=e^a\\,{\\color{#0066bc}{u_i^{\\top}u_j}}+b",
  loss: "\\mathcal{L}_{\\rm CECL}=-\\frac{1}{N}\\sum_{i=1}^N\\sum_{j\\ne i}\\log\\sigma\\!\\left({\\color{#008744}{m_{ij}}}\\,{\\color{#0066bc}{s_{ij}}}\\right)",
  pos: "m_{ij}=+1",
  neg: "m_{ij}=-1",
};
for (const [name,tex] of Object.entries(eq)) {
  const html = adaptor.outerHTML(doc.convert(tex, {display:true}));
  if (html.includes("merror")) throw new Error(html);
  let svg = html.match(/<svg[\s\S]+?<\/svg>/)[0].replaceAll("currentColor", "#0b1953");
  const [x,y,w,h] = svg.match(/viewBox="([^"]+)"/)[1].split(" ").map(Number);
  svg = svg.replace(/width="[^"]+"/, 'width="2800"').replace(/height="[^"]+"/, 'height="'+Math.round(2800*h/w)+'"');
  const file = new URL("cecl-"+name+".png",out);
  await sharp(Buffer.from(svg)).png().toFile((await import("node:url")).fileURLToPath(file));
}
