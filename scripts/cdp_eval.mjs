// Debug helper: evaluate JS in a tab of the debug Chrome, optionally navigating first.
// usage: node scripts/cdp_eval.mjs <nav-url|-> "<js expression>" [tab-url-substring]
import { attach, sleep } from './lib/cdp.mjs';

const [, , nav, expr, tab] = process.argv;
const cdp = await attach(tab || 'instagram.com');
if (nav && nav !== '-') { await cdp.send('Page.navigate', { url: nav }); await sleep(7000); }
const v = await cdp.evaluate(expr || 'document.title');
console.log(typeof v === 'string' ? v : JSON.stringify(v, null, 1));
cdp.close();
