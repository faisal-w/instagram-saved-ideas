// Download one thumbnail per post -> $IG_DATA_DIR/thumbs/<shortcode>.jpg (resumable, 6 parallel).
// Run right after export_saved.mjs: Instagram CDN URLs expire after a few days.
// usage: node scripts/fetch_thumbs.mjs [export.json]
import fs from 'fs';
import path from 'path';

const DATA = process.env.IG_DATA_DIR || 'data';
const posts = JSON.parse(fs.readFileSync(process.argv[2] || path.join(DATA, 'all_saved.json'), 'utf8'));
const dir = path.join(DATA, 'thumbs');
fs.mkdirSync(dir, { recursive: true });

const todo = posts.filter(p => p.thumb_url).map(p => ({ sc: p.url.split('/').filter(Boolean).pop(), u: p.thumb_url }))
  .filter(t => !fs.existsSync(path.join(dir, t.sc + '.jpg')));
let ok = 0, fail = 0, i = 0;
async function worker() {
  while (i < todo.length) {
    const t = todo[i++];
    try {
      const r = await fetch(t.u);
      const type = r.headers.get('content-type') || '';
      if (!r.ok || !type.startsWith('image')) throw new Error(r.status);
      fs.writeFileSync(path.join(dir, t.sc + '.jpg'), Buffer.from(await r.arrayBuffer()));
      ok++;
    } catch { fail++; }
    if ((ok + fail) % 250 === 0) console.error(`${ok + fail}/${todo.length}`);
  }
}
await Promise.all(Array.from({ length: 6 }, worker));
console.log(`thumbs: downloaded ${ok}, failed ${fail}, no url ${posts.filter(p => !p.thumb_url).length}, dir ${dir}`);
