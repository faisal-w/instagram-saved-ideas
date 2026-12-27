// Minimal Chrome DevTools Protocol client (Node 22+, built-in WebSocket; no npm deps).
export const CDP_URL = process.env.CDP_URL || 'http://127.0.0.1:9222';
export const IG_APP_ID = '936619743392459'; // public web app id used by instagram.com

export async function attach(urlSubstring = 'instagram.com') {
  let tabs;
  try { tabs = await (await fetch(`${CDP_URL}/json/list`)).json(); }
  catch { throw new Error(`Chrome not reachable at ${CDP_URL}. Start it with --remote-debugging-port=9222 (see README).`); }
  const tab = tabs.find(t => t.type === 'page' && t.url.includes(urlSubstring));
  if (!tab) throw new Error(`No open tab whose URL contains "${urlSubstring}". Open it in the debug Chrome first.`);
  const ws = new WebSocket(tab.webSocketDebuggerUrl);
  await new Promise((ok, err) => { ws.onopen = ok; ws.onerror = err; });
  let id = 0; const pending = {};
  ws.onmessage = e => { const m = JSON.parse(e.data); if (pending[m.id]) { pending[m.id](m); delete pending[m.id]; } };
  const send = (method, params = {}) => new Promise(r => { const i = ++id; pending[i] = r; ws.send(JSON.stringify({ id: i, method, params })); });
  const evaluate = async expression => {
    const m = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
    if (m.result?.exceptionDetails) throw new Error(m.result.exceptionDetails.text);
    return m.result?.result?.value;
  };
  /** GET an instagram.com API path from inside the logged-in page (cookies + CSRF included). */
  const igApi = async path => {
    const v = JSON.parse(await evaluate(`(async()=>{const csrf=(document.cookie.match(/csrftoken=([^;]+)/)||[])[1]||'';
      const r=await fetch(${JSON.stringify(path)},{credentials:'include',headers:{'X-IG-App-ID':'${IG_APP_ID}','X-CSRFToken':csrf,'X-Requested-With':'XMLHttpRequest'}});
      return JSON.stringify({status:r.status,body:await r.text()});})()`));
    if (v.status !== 200) throw new Error(`${path} -> HTTP ${v.status} ${v.body.slice(0, 150)}`);
    return JSON.parse(v.body);
  };
  return { send, evaluate, igApi, close: () => ws.close() };
}

export const sleep = ms => new Promise(r => setTimeout(r, ms));
