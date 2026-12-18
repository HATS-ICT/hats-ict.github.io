// TeX to self-contained inline SVG at build time (MathJax). The page ships no math fonts or scripts.
import { mathjax } from "mathjax-full/js/mathjax.js";
import { TeX } from "mathjax-full/js/input/tex.js";
import { SVG } from "mathjax-full/js/output/svg.js";
import { liteAdaptor } from "mathjax-full/js/adaptors/liteAdaptor.js";
import { RegisterHTMLHandler } from "mathjax-full/js/handlers/html.js";
import { AllPackages } from "mathjax-full/js/input/tex/AllPackages.js";

const adaptor = liteAdaptor();
RegisterHTMLHandler(adaptor);
const doc = mathjax.document("", {
  InputJax: new TeX({ packages: AllPackages }),
  OutputJax: new SVG({ fontCache: "local" }),
});

const escape = (s: string) => s.replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;");

/** Renders TeX to an SVG string with an accessible name. */
export function tex(source: string, label: string, display = false): string {
  const html = adaptor.outerHTML(doc.convert(source, { display }));
  return html.replace('role="img" focusable="false"', `role="img" focusable="false" aria-label="${escape(label)}"`);
}
