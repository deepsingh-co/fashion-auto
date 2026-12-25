// Downloads the free CC0 assets the pirate ship example uses (Poly Haven, https://polyhaven.com, licence CC0) into public/.
// They are not shipped inside the kit: run this once after `npm install`.
//   node scripts/fetch_assets.mjs            (skips files that are already there)
//   node scripts/fetch_assets.mjs --help
// Total download: about 20 MB (three 2k HDRI skies + one 1k cloth texture set).
import { mkdir, stat, writeFile } from "node:fs/promises";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..", "public");
const PH = "https://dl.polyhaven.org/file/ph-assets";
const tex = (name, kind, as) => ({ url: `${PH}/Textures/jpg/1k/${name}/${name}_${kind}_1k.jpg`, to: `tex/${name}_${as}_1k.jpg` });
const sky = (name) => ({ url: `${PH}/HDRIs/hdr/2k/${name}_2k.hdr`, to: `sky/${name}_2k.hdr` });

/** what the example needs: the sail weave (normal map) and the three skies (afternoon, night, dawn) */
const ASSETS = [
  tex("rough_linen", "diff", "col"), tex("rough_linen", "nor_gl", "nor"), tex("rough_linen", "rough", "rough"),
  sky("kloppenheim_06_puresky"), sky("rogland_moonlit_night"), sky("spruit_sunrise"),
];

if (process.argv.includes("--help") || process.argv.includes("-h")) {
  console.log(`fetch_assets.mjs: downloads ${ASSETS.length} CC0 files from Poly Haven into public/\n` + ASSETS.map((a) => `  ${a.to}  <-  ${a.url}`).join("\n"));
  process.exit(0);
}

const exists = async (p) => { try { return (await stat(p)).size > 0; } catch { return false; } };
let failed = 0;
for (const a of ASSETS) {
  const dest = join(ROOT, a.to);
  if (await exists(dest)) { console.log(`ok (already there)  ${a.to}`); continue; }
  try {
    const r = await fetch(a.url); if (!r.ok) throw new Error(`HTTP ${r.status}`);
    const buf = Buffer.from(await r.arrayBuffer()); await mkdir(dirname(dest), { recursive: true }); await writeFile(dest, buf);
    console.log(`downloaded  ${a.to}  (${(buf.length / 1e6).toFixed(1)} MB)`);
  } catch (e) { failed++; console.log(`FAILED  ${a.to}  ${e.message}  (download it by hand from ${a.url})`); }
}
process.exit(failed ? 1 : 0);
