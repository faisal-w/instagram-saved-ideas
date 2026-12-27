// Export every saved post (all pages) from the logged-in debug Chrome.
// usage: node scripts/export_saved.mjs [out.json]   (default: $IG_DATA_DIR/all_saved.json)
import fs from 'fs';
import path from 'path';
import { attach, sleep } from './lib/cdp.mjs';

const DATA = process.env.IG_DATA_DIR || 'data';
const out = process.argv[2] || path.join(DATA, 'all_saved.json');
fs.mkdirSync(path.dirname(out), { recursive: true });

// Smallest image >= 320px wide (cover of reels / first carousel slide). CDN URLs expire: download soon (fetch_thumbs.mjs).
const thumbOf = m => {
  const c = (m.image_versions2 || m.carousel_media?.[0]?.image_versions2)?.candidates || [];
  return [...c].sort((a, b) => a.width - b.width).find(x => x.width >= 320)?.url || c[0]?.url || null;
};
const norm = it => {
  const m = it.media || it;
  return {
    url: `https://www.instagram.com/${m.product_type === 'clips' ? 'reel' : 'p'}/${m.code}/`,
    creator: m.user?.username ?? null,
    creator_name: m.user?.full_name ?? null,
    caption: m.caption?.text || '',
    taken_at: m.taken_at ? new Date(m.taken_at * 1000).toISOString().slice(0, 10) : null,
    type: m.product_type || String(m.media_type ?? ''),
    collection_ids: m.saved_collection_ids || [],
    thumb_url: thumbOf(m),
  };
};

const cdp = await attach('instagram.com');
const posts = [];
let maxId = '', page = 0;
// No page cap on purpose: loop until Instagram says there is nothing more.
for (;;) {
  const d = await cdp.igApi('/api/v1/feed/saved/posts/' + (maxId ? `?max_id=${encodeURIComponent(maxId)}` : ''));
  posts.push(...(d.items || []).map(norm));
  page++;
  if (page % 10 === 0) console.error(`page ${page}: ${posts.length} posts`);
  if (!d.more_available || !d.next_max_id) { console.error(`END page ${page} more_available=${d.more_available}`); break; }
  maxId = d.next_max_id;
  await sleep(1200);
}
fs.writeFileSync(out, JSON.stringify(posts, null, 2));
cdp.close();
console.log(`saved ${posts.length} posts -> ${out}`);
