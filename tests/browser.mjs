// Drives the real pages in headless Chrome against tests/fixture.py's invented
// films. No packages needed: node 22+ and Chrome. CHROME=/path overrides.
import {spawn, execFileSync} from 'node:child_process';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import net from 'node:net';
import {fileURLToPath} from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const CHROME = [process.env.CHROME, '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser'].find(p => p && fs.existsSync(p));
if(!CHROME){ console.error('Chrome not found. Set CHROME=/path/to/chrome.'); process.exit(2); }
const sleep = ms => new Promise(r => setTimeout(r, ms));
const freePort = () => new Promise(r => { const s = net.createServer().listen(0, '127.0.0.1', () => { const p = s.address().port; s.close(() => r(p)); }); });
async function until(f, ms = 12000){ const end = Date.now() + ms; while(Date.now() < end){ try{ const v = await f(); if(v) return v; }catch(e){} await sleep(60); } return null; }

const tmp = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'cinescope-test-'))), app = path.join(tmp, 'app');
fs.mkdirSync(app);
let srv, chrome, fails = 0, ran = 0;
const ok = (name, pass, extra = '') => { ran++; if(!pass) fails++; console.log(`${pass ? 'ok  ' : 'FAIL'} ${name}${pass || !extra ? '' : '  -> ' + extra}`); };

try{
  execFileSync('python3', [path.join(HERE, 'fixture.py'), app], {stdio: 'inherit'});
  const port = await freePort(), cport = await freePort(), base = `http://127.0.0.1:${port}`;
  // A dead proxy: a test must never reach letterboxd, even from a crawl it sets off.
  const env = {...process.env, http_proxy: 'http://127.0.0.1:9', https_proxy: 'http://127.0.0.1:9', no_proxy: '127.0.0.1,localhost'};
  srv = spawn('python3', ['pipeline/serve.py', '--port', port], {cwd: app, env, stdio: 'ignore', detached: true});
  chrome = spawn(CHROME, ['--headless=new', `--remote-debugging-port=${cport}`, `--user-data-dir=${tmp}/chrome`, '--window-size=1300,1000', 'about:blank'], {stdio: 'ignore'});
  const target = await until(async () => (await (await fetch(`http://127.0.0.1:${cport}/json`)).json()).find(t => t.type === 'page'));
  if(!target || !await until(async () => (await fetch(base + '/p/tester/pools')).ok)) throw Error('server or Chrome did not start');
  const ws = new WebSocket(target.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
  let id = 0; const wait = {}, errors = [];
  ws.onmessage = m => { const d = JSON.parse(m.data); if(d.id) wait[d.id]?.(d); if(d.method === 'Runtime.exceptionThrown') errors.push(d.params.exceptionDetails.exception?.description); };
  const cmd = (method, params = {}) => new Promise(r => { wait[++id] = r; ws.send(JSON.stringify({id, method, params})); });
  const js = async e => { const d = await cmd('Runtime.evaluate', {expression: e, awaitPromise: true, returnByValue: true}); if(d.result.exceptionDetails) throw Error(e + ': ' + d.result.exceptionDetails.exception?.description); return d.result.result.value; };
  const down = (key, repeat = false) => cmd('Input.dispatchKeyEvent', {type: 'keyDown', key, code: key, autoRepeat: repeat});
  const up = key => cmd('Input.dispatchKeyEvent', {type: 'keyUp', key, code: key});
  const press = async key => { await down(key); await sleep(90); await up(key); };
  const hold = async key => { await down(key); for(let i = 0; i < 8; i++){ await sleep(30); await down(key, true); } await up(key); };
  const click = sel => js(`document.querySelector(${JSON.stringify(sel)}).click()`);
  const text = sel => js(`document.querySelector(${JSON.stringify(sel)})?.innerText.trim() ?? null`);
  const has = sel => js(`!!document.querySelector(${JSON.stringify(sel)})`);
  const grades = async () => Object.fromEntries((await (await fetch(base + '/api/p/tester/grades')).json()).map(g => [g.slug, g]));
  const seen = async () => Object.values(await grades()).filter(g => g.status).length;
  await cmd('Runtime.enable'); await cmd('Page.enable');
  await cmd('Page.addScriptToEvaluateOnNewDocument', {source: "try{localStorage.setItem('cinescope-onboarded','1');sessionStorage.setItem('cinescope-ident','1')}catch(e){}"});
  const open = async (p, ready) => { await cmd('Page.navigate', {url: base + p}); if(!await until(() => js(`location.pathname===${JSON.stringify(p)}&&!!document.querySelector(${JSON.stringify(ready)})`))) throw Error(p + ' did not open'); };
  const title = async () => (await text('.focus h1.t'))?.toLowerCase()   /* css sets it in capitals */, armed = () => has('#cp.armed');
  const strip = () => js("[...document.querySelectorAll('#strip button')].map(b=>b.dataset.s)");
  // slug -> {year, count, reserve}, read from the page the way a browser gets it
  const cards = Object.fromEntries((JSON.parse((await (await fetch(base + '/p/tester/quiet/')).text()).split('\n').find(l => l.startsWith('const DATA = ')).slice(13).trim().replace(/;$/, '')).films).map(f => [f.slug, f]));

  console.log('\nGrading: two keys per film');
  await open('/p/tester/quiet/', '.focus'); await until(() => js("document.querySelector('#ident').hidden")); await sleep(300);
  let a = await title();
  await press('ArrowRight'); ok('one → only says "seen it"', await title() === a && await armed() && await seen() === 0);
  await press('ArrowRight'); ok('the second → grades it and moves on', await title() !== a && !await armed() && await until(async () => await seen() === 1));
  a = await title(); await hold('ArrowRight'); await sleep(150);
  ok('holding → still only says "seen it"', await title() === a && await armed(), 'now on ' + await title());
  await press('Escape'); ok('Esc takes the first key back', await title() === a && !await armed());
  await hold('ArrowLeft'); await sleep(150); ok('holding ← only says "haven’t seen"', await title() === a && await armed());
  await press('ArrowUp'); await sleep(250);
  const g1 = Object.values(await grades()).find(g => g.title.toLowerCase() === a); ok('← ↑ puts it on the watchlist', g1?.status === 'unseen' && g1.interest === 5, JSON.stringify(g1));
  a = await title(); await hold(' '); await sleep(150);
  ok('holding space passes one film, not several', (await text('#last .tt b')).toLowerCase() === a);
  ok('no stamp or slide-away on the poster', !await has('#main .stamp') && !await has('.ghost'));

  console.log('\nUndo');
  const n = await seen(); await click('#b-undo'); await sleep(300);
  ok('undo brings the film back', await title() === a && await seen() === n - 1);
  await press('ArrowRight'); await click('[data-k=ArrowLeft]'); await sleep(250); ok('keys and clicks mix', Object.values(await grades()).some(g => g.title.toLowerCase() === a && g.status === 'seen'));
  await press('z'); await sleep(250); ok('Z undoes too', await title() === a);
  ok('undo is beside the title, not in the header', await has('.focus #b-undo') && !await has('#hdr #b-undo'));

  console.log('\nFilters');
  const every = f => js('1').then(strip).then(s => s.length > 0 && s.every(x => f(cards[x])));
  const rare = f => f.count > 0 && f.count < 100000, old = f => +f.year < 2003;
  const s0 = await strip();
  ok('starts on any/all, without the reserve', await every(f => !f.reserve));
  await click('[data-a=cut][data-c=gems][data-v="1"]'); const s1 = await strip();
  ok('rare gems: only little-seen films, coming up too', await every(rare)); ok('the upcoming row changed', s1.join() !== s0.join());
  await click('[data-a=cut][data-c=old][data-v="1"]'); const s2 = await strip();
  ok('with nothing new: little-seen and before 2003', await every(f => rare(f) && old(f)) && s2.length >= 10, s2.length + ' films');
  await click('[data-a=cut][data-c=gems][data-v="0"]'); ok('nothing new alone: before 2003, any size', await every(old) && (await strip()).some(s => !rare(cards[s])));
  await press('n'); ok('N switches back to everything', await every(f => !f.reserve) && (await strip()).some(s => !old(cards[s])) && (await strip()).some(s => !rare(cards[s])));
  await press('g'); await open('/p/tester/quiet/', '.focus'); ok('the choice survives a reload', await every(rare)); await press('g');
  const s3 = await strip(); await press('Tab'); ok('Tab skips', (await strip())[0] === s3[1]);
  await press('g'); await press('g'); ok('switching deals the row afresh, skipped film last', (await strip())[0] === s3[1] && !(await strip()).includes(s3[0]));

  console.log('\nThe Web and the Wall');
  await open('/p/tester/try/web', '[data-st]'); await click('[data-st="0"]'); ok('picking a film asks what it was', await until(() => has('#fnote')));
  const idle = () => until(() => js('!busy'));
  await idle(); await js("document.querySelector('#fnote').focus()"); await cmd('Input.insertText', {text: 'loved how lonely it was, not the jokes'});
  await js("document.querySelector('.say[data-own]').requestSubmit()"); await sleep(50); await idle();
  ok('the note is read back', (await text('.nh'))?.includes('More: The loneliness') && (await text('.nh')).includes('Less: How stupid it is'), await text('.nh'));
  await click('[data-shut]'); await sleep(100); ok('the web draws', await has('#web .nd.f'));
  await click('.nd.f'); await js("document.activeElement.blur()"); await hold('1'); await idle(); ok('holding a number key reacts once', await js('S.reacts.length') === 2);
  await click('[data-shut]'); await click('[data-view=wall]'); ok('the wall fills', await until(() => js("document.querySelectorAll('.wall .tile').length>=12")));
  const n0 = await js('S.reacts.length'); await click('[data-addw]'); await sleep(50); await idle(); ok('one click adds a film', await js('S.reacts.length') === n0 + 1 && await js("document.querySelectorAll('.tray .ti').length") === n0 + 1);
  await click('.top .undoi'); await sleep(50); await idle(); ok('undo takes it out', await js('S.reacts.length') === n0);
  await js("document.querySelector('#name').value='From the web'"); await click('#keep');
  ok('keeping it opens a reel', await until(() => js("location.pathname==='/p/tester/from-the-web/'&&!!document.querySelector('.focus')"), 20000));
  const kept = path.join(app, 'profiles/tester/pools/from-the-web'); ok('the note is saved with the pool', fs.existsSync(kept + '/notes.json') && fs.readFileSync(kept + '/notes.json', 'utf8').includes('lonely'));

  console.log('\nStarting from three films');
  await open('/p/tester/new', '[data-add]'); await click('[data-add]'); await until(() => js("!document.querySelector('#deal').disabled")); await click('#deal'); await until(() => js('!!current()'));
  await hold('ArrowRight'); ok('holding → only answers "seen it"', await js("S.order.length===0&&S.pending==='R'")); await press('ArrowRight'); ok('the second key grades it', await js('S.order.length===1'));
  for(let i = 1; i < 12; i++){ await until(() => js('!!current()')); await js("key('ArrowLeft');key('ArrowRight')"); }
  ok('after 12, "Deal 12 more" is the main button', await until(() => has('#again.cta')));

  console.log('\nOther pages');
  for(const [p, sel] of [['/p/tester/pools', '.pc'], ['/p/tester/try', '.hub'], ['/p/tester/try/call', '.scene'], ['/p/tester/try/duel', '.side-b']]){ await open(p, 'body'); ok(p, await until(() => has(sel))); }
  ok('no script errors anywhere', !errors.length, errors.join('\n'));
}catch(e){ fails++; console.error('CRASH', e.message); }
finally{
  chrome?.kill(); try{ process.kill(-srv.pid); }catch(e){}
  await sleep(400); fs.rmSync(tmp, {recursive: true, force: true, maxRetries: 5});
}
console.log(`\n${ran - fails} of ${ran} passed`); process.exit(fails ? 1 : 0);
