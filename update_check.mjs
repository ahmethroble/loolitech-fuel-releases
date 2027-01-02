// The person's part of an update, in the real app on GitHub's Windows: at the station (Station tools), or from afar (the
// station's web page over its own address). Invented station. node update_check.mjs <asked|afar> <station port> <new version>
import http from 'node:http';
import { readdirSync } from 'node:fs';
const [way, port, wanted] = process.argv.slice(2);
const base = `http://127.0.0.1:${port}`;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const say = (...t) => console.log(new Date().toISOString().slice(11, 19), 'CHECK', ...t);
const must = (ok, what) => { if (!ok) throw new Error(what); say('ok:', what); };
async function until(what, seconds, fn) {
  const end = Date.now() + seconds * 1000;
  let last;
  while (Date.now() < end) { last = await fn(); if (last) return last; await sleep(1000); }
  throw new Error(`waited ${seconds} s for: ${what}`);
}

// ---- the web page's calls, as the station's Administrator
let cookie = '';
// The app gives Odoo's cookie its own name (standalone/tally_policy.py), so two Odoo programs on one computer do not clash.
const SIGNED_IN = /^(loolitech_fuel_session|session_id)=/;
const plain = (path, body, type) => new Promise((done, bad) => {
  const headers = { 'Content-Type': type, 'Content-Length': Buffer.byteLength(body || '') };
  if (cookie) headers.Cookie = cookie;
  const q = http.request(base + path, { method: body ? 'POST' : 'GET', headers }, (r) => {
    let text = '';
    r.setEncoding('utf8').on('data', (d) => { text += d; }).on('end', () => {
      const set = (r.headers['set-cookie'] || []).filter((c) => SIGNED_IN.test(c)).at(-1);
      if (set) cookie = set.split(';')[0];
      done({ status: r.statusCode, to: r.headers.location, text });
    });
  });
  q.on('error', bad);
  q.end(body);
});
async function rpc(path, params) {
  const j = JSON.parse((await plain(path, JSON.stringify({ jsonrpc: '2.0', method: 'call', params }), 'application/json')).text);
  if (j.error) throw new Error(j.error.data?.message || j.error.message);
  return j.result;
}
// Each way to sign in by itself, and what the station does with it.
const who = { db: 'loolitech_fuel', login: 'admin', password: 'admin' };
const kept = () => { try { const d = `${process.env.LOCALAPPDATA}/com.loolitech.fuel/filestore-root/sessions`; return readdirSync(d, { recursive: true }).filter((f) => f.length > 80).length; } catch (e) { return e.code; } };
async function ways() {
  const good = {};
  const still = async (way) => { try { await state(); good[way] = cookie; return 'kept'; } catch (e) { return e.message; } };
  const f = await fetch(base + '/web/session/authenticate', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ jsonrpc: '2.0', method: 'call', params: who }) });
  const all = f.headers.getSetCookie().filter((c) => SIGNED_IN.test(c));
  cookie = all[0]?.split(';')[0] || '';
  say(`fetch: ${all.length} cookies, the same: ${new Set(all.map((c) => c.split(';')[0])).size === 1}, sign-in files ${kept()}`);
  const g = await fetch(base + '/web/dataset/call_kw/fuel.app.update/state', { method: 'POST', headers: { 'Content-Type': 'application/json', cookie }, body: JSON.stringify({ jsonrpc: '2.0', method: 'call', params: { model: 'fuel.app.update', method: 'state', args: [false], kwargs: {} } }) });
  const j = await g.json();
  say('fetch, then fetch:', j.error ? j.error.data?.message : 'kept');
  say('fetch, then a plain call:', await still('fetch'));
  cookie = '';
  await rpc('/web/session/authenticate', who);
  say('a plain sign-in:', await still('plain'), 'sign-in files', kept());
  // As a person: the sign-in page's own form.
  cookie = '';
  const page = (await plain('/web/login', '', 'text/html')).text;
  const csrf = page.match(/name="csrf_token" value="([^"]+)"/)?.[1] || '';
  const r = await plain('/web/login', new URLSearchParams({ csrf_token: csrf, login: who.login, password: who.password }).toString(), 'application/x-www-form-urlencoded');
  say(`the sign-in page: ${r.status} to ${r.to},`, await still('page'));
  must(!!good.page, 'a person who signs in on the page stays signed in');
  cookie = good.page;
}
const call = (model, method, ...args) => rpc(`/web/dataset/call_kw/${model}/${method}`, { model, method, args, kwargs: {} });
const state = (look = false) => call('fuel.app.update', 'state', look);
// A phone with its camera open says so every 20 seconds.
let camera;
async function photos(on) {
  clearInterval(camera);
  if (!on) return say('the photos are finished (the station waits 90 seconds more)');
  const sign = () => call('fuel.screen', 'camera_open', 'check-camera');
  await sign();
  camera = setInterval(() => sign().catch(() => {}), 20000);
  say('somebody is taking photos');
}

// ---- Station tools, through the window's own debugging port
let socket, id = 0;
const waiting = new Map();
async function connect() {
  const page = await until('the app window', 60, async () => {
    try { return (await (await fetch('http://127.0.0.1:9222/json')).json()).find((t) => t.type === 'page'); } catch { return null; }
  });
  socket = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((r, x) => { socket.onopen = r; socket.onerror = x; });
  socket.onmessage = (m) => { const d = JSON.parse(m.data); waiting.get(d.id)?.(d); waiting.delete(d.id); };
  socket.onclose = () => { for (const r of waiting.values()) r({ closed: true }); waiting.clear(); socket = null; };
}
const send = (method, params = {}) => new Promise((r) => {
  if (!socket) return r({ closed: true });
  waiting.set(++id, r);
  socket.send(JSON.stringify({ id, method, params }));
});
const look = async (expression) => {
  const d = await send('Runtime.evaluate', { expression, returnByValue: true });
  return d.closed ? undefined : d.result?.result?.value;
};
const text = (el) => look(`document.getElementById('${el}')?.textContent || ''`);
async function tools() {
  await connect();
  await send('Page.navigate', { url: 'http://tauri.localhost/tools.html' });
  await until('Station tools', 60, () => look(`location.pathname === '/tools.html' && !!document.getElementById('check-update')?.onclick`));
  await sleep(3000);
}

const seen = [];
const note = (phase) => { if (phase && seen.at(-1) !== phase) { seen.push(phase); say('shown:', phase); } };

async function asked() {
  await tools();
  await look(`document.getElementById('check-update').click()`);
  await until('the offer', 60, async () => (await text('update-status')).includes(wanted));
  say('offered:', await text('update-status'));
  await photos(true);
  await look(`document.getElementById('install-update').click()`);
  await until('waiting for the photos', 600, async () => {
    const t = await text('update-status');
    if (t === undefined) throw new Error('the app closed without waiting for the photos');
    note(t.replace(/[\d.,]+/g, '#'));
    if (/failed|was not|did not|could not|is not /i.test(t)) throw new Error(t);
    return t.includes('Someone is taking photos');
  });
  await sleep(15000);
  must((await text('update-status')).includes('Someone is taking photos'), 'the update waits while photos are taken');
  must((await fetch(base + '/web/login')).status === 200, 'the station works meanwhile');
  await photos(false);
  await until('the app to close for the installer', 300, async () => { const t = await text('update-status'); note(t?.replace(/[\d.,]+/g, '#')); return !socket || t === undefined; });
}

async function afar() {
  await until('the app speaks to the station', 60, async () => (await state()).here);
  const offered = async () => (await state()).offered === wanted;
  await until('the offer on the web page', 90, offered);
  must((await state()).allowed === false, 'updates from afar are off at first');
  let refused = '';
  await call('fuel.app.update', 'start', wanted).catch((e) => { refused = e.message; });
  must(/not allowed yet/.test(refused), `refused before it is allowed: ${refused}`);
  await tools();
  await look(`document.getElementById('afar-toggle').click()`);
  await until('allowed in Station tools', 60, async () => { const m = await text('afar-msg'); if (m) throw new Error(m); return (await text('afar-state')) === 'on'; });
  await until('the web page knows', 30, async () => (await state()).allowed);
  say('ok: allowed once in Station tools');
  const follow = (phase, seconds) => until(`phase ${phase}`, seconds, async () => {
    const s = await state();
    note(s.phase);
    if (s.phase === 'failed') throw new Error(s.error);
    return s.phase === phase;
  });
  await photos(true);
  await call('fuel.app.update', 'start', wanted);
  await follow('photos', 600);
  await sleep(15000);
  must((await state()).phase === 'photos', 'the update waits while photos are taken');
  await call('fuel.app.update', 'cancel');
  await follow('cancelled', 30);
  must((await fetch(base + '/web/login')).status === 200, 'cancelled from afar: the station goes on');
  await until('the cancelled update has ended', 30, async () => !(await state()).running);
  await call('fuel.app.update', 'start', wanted);
  await follow('photos', 600);
  await photos(false);
  await until('the station to stop for the installer', 300, async () => { try { const s = await state(); note(s.phase); if (s.phase === 'failed') throw new Error('FAILED ' + s.error); return false; } catch (e) { if (/FAILED/.test(e.message)) throw e; return true; } });
}

try {
  await ways();
  await (way === 'afar' ? afar() : asked());
  say('ok: the app closed for the installer; shown on the way:', seen.join(' | '));
  process.exit(0);
} catch (e) {
  console.log('FAILED', e.message, '| shown:', seen.join(' | '));
  process.exit(1);
}
