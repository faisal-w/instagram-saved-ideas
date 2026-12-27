// Download images/videos for a list of shortcodes (one per line), resumable.
// usage: node scripts/fetch_media.mjs <shortcodes.txt> [outdir]   (default outdir: $IG_DATA_DIR/media)
import fs from 'fs';
import path from 'path';
import { attach, sleep } from './lib/cdp.mjs';

const [, , listFile, outArg] = process.argv;
if (!listFile) { console.error('usage: node scripts/fetch_media.mjs <shortcodes.txt> [outdir]'); process.exit(1); }
const outDir = outArg || path.join(process.env.IG_DATA_DIR || 'data', 'media');
fs.mkdirSync(outDir, { recursive: true });

const ALPHA = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_';
const toPk = sc => [...sc].reduce((n, c) => n * 64n + BigInt(ALPHA.indexOf(c)), 0n).toString();
const largest = c => [...(c || [])].sort((a, b) => b.width - a.width)[0]?.url;

const cdp = await attach('instagram.com');
const metaPath = path.join(outDir, 'meta.json');
const meta = fs.existsSync(metaPath) ? JSON.parse(fs.readFileSync(metaPath, 'utf8')) : {};
const codes = fs.readFileSync(listFile, 'utf8').split(/\s+/).filter(Boolean);

for (const [n, sc] of codes.entries()) {
  if (meta[sc]?.files) continue;
  let it;
  try { it = (await cdp.igApi(`/api/v1/media/${toPk(sc)}/info/`)).items?.[0]; }
  catch (e) { meta[sc] = { error: e.message.slice(0, 80) }; continue; }
  const parts = it.carousel_media || [it];
  const files = [];
  for (const [i, p] of parts.slice(0, 4).entries()) {
    for (const [u, ext] of [[largest(p.image_versions2?.candidates), 'jpg'], [p.video_versions?.[0]?.url, 'mp4']]) {
      if (!u) continue;
      const res = await fetch(u);
      if (!res.ok) continue; // expired/removed CDN object
      const f = path.join(outDir, `${sc}_${i}.${ext}`);
      fs.writeFileSync(f, Buffer.from(await res.arrayBuffer()));
      files.push(f);
    }
  }
  meta[sc] = { files, user: it.user?.username, caption: it.caption?.text || '', duration: it.video_duration || null,
               accessibility: parts.map(p => p.accessibility_caption).filter(Boolean) };
  if (n % 10 === 0) { fs.writeFileSync(metaPath, JSON.stringify(meta, null, 1)); console.error(`${n + 1}/${codes.length}`); }
  await sleep(1200);
}
fs.writeFileSync(metaPath, JSON.stringify(meta, null, 1));
cdp.close();
console.log('done', Object.keys(meta).length, 'errors', Object.values(meta).filter(m => m.error).length);
