// Debug helper: bring a tab of the debug Chrome to the front and save a screenshot.
// usage: node scripts/screenshot.mjs <tab-url-substring> <out.jpg> ["<js to run first>"]
import fs from 'fs';
import { attach, sleep } from './lib/cdp.mjs';

const [, , tab, out, pre] = process.argv;
const c = await attach(tab || 'ideas_dashboard');
await c.send('Page.bringToFront');
if (pre) await c.evaluate(pre);
await sleep(3500);
const s = await c.send('Page.captureScreenshot', { format: 'jpeg', quality: 70 });
fs.writeFileSync(out || 'screenshot.jpg', Buffer.from(s.result.data, 'base64'));
console.log(await c.evaluate("(()=>{const im=[...document.querySelectorAll('.tcard img,.banner img')];return im.filter(i=>i.naturalWidth>0).length+'/'+im.length+' collage images loaded'})()"));
c.close();
