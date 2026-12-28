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
  const down = (key, repeat = false) => cmd('Input.dispatchKeyEvent', {type: 'keyDown', key, code: key, autoRepeat: repeat, ...(key === 'Enter' ? {text: '\r', windowsVirtualKeyCode: 13} : {})});
  const up = key => cmd('Input.dispatchKeyEvent', {type: 'keyUp', key, code: key});
  const press = async key => { await down(key); await sleep(90); await up(key); };
  const hold = async key => { await down(key); for(let i = 0; i < 8; i++){ await sleep(30); await down(key, true); } await up(key); };
  // Clicks where a mouse would: if something lies over the middle of the element, that's a failure.
  const click = async sel => {
    const q = JSON.stringify(sel), top = `(() => { const e = document.querySelector(${q}); if(!e) return 'missing'; let r = e.getBoundingClientRect(); if(r.top < 0 || r.bottom > innerHeight){ e.scrollIntoView({block: 'center', behavior: 'instant'}); r = e.getBoundingClientRect(); } const t = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2); return t && (e.contains(t) || t.contains(e) && t.closest('button,a') === e) ? 'clear' : 'covered by ' + (t ? t.tagName + '.' + t.className : 'nothing'); })()`;
    if(!await until(async () => await js(top) === 'clear', 2500)){ ok('can click ' + sel, false, await js(top)); }
    await js(`document.querySelector(${q}).click()`);
  };
  const text = sel => js(`document.querySelector(${JSON.stringify(sel)})?.innerText.trim() ?? null`);
  const has = sel => js(`!!document.querySelector(${JSON.stringify(sel)})`);
  const grades = async () => Object.fromEntries((await (await fetch(base + '/api/p/tester/grades')).json()).map(g => [g.slug, g]));
  const seen = async () => Object.values(await grades()).filter(g => g.status).length;
  await cmd('Runtime.enable'); await cmd('Page.enable');
  await cmd('Page.addScriptToEvaluateOnNewDocument', {source: "try{localStorage.setItem('cinescope-onboarded','1');sessionStorage.setItem('cinescope-ident','1')}catch(e){}"});
  const open = async (p, ready) => { await cmd('Page.navigate', {url: base + p}); if(!await until(() => js(`location.pathname===${JSON.stringify(p.split('?')[0])}&&document.readyState==='complete'&&!!document.querySelector(${JSON.stringify(ready)})`))) throw Error(p + ' did not open'); };
  const title = async () => (await text('.focus h1.t'))?.toLowerCase()   /* css sets it in capitals */, armed = () => has('#cp.armed');
  // What's coming up, best first, as the Reel tab lists it.
  const strip = async () => { await js("document.querySelector('[data-tab=reel]').click()"); const r = await js("[...document.querySelectorAll('[data-a=tile]')].filter(b=>!b.querySelector('.vb')).map(b=>b.dataset.s)"); await js("document.querySelector('[data-tab=grade]').click()"); return r; };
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
  ok('the card names three actors', /^With [^,]+(, [^,]+){0,2}$/.test(await text('.focus .cast')), await text('.focus .cast'));
  ok('no row of films under the card', !await has('#strip'));
  ok('no stamp or slide-away on the poster', !await has('#main .stamp') && !await has('.ghost'));

  console.log('\nUndo');
  const n = await seen(); await click('#b-undo'); await sleep(300);
  ok('undo brings the film back', await title() === a && await seen() === n - 1);
  await press('ArrowRight'); await click('[data-k=ArrowLeft]'); await sleep(250); ok('keys and clicks mix', Object.values(await grades()).some(g => g.title.toLowerCase() === a && g.status === 'seen'));
  await press('z'); await sleep(250); ok('Z undoes too', await title() === a);
  ok('undo is beside the title, not in the header', await has('.focus #b-undo') && !await has('#hdr #b-undo'));

  console.log('\nFilters');
  const every = f => js('1').then(strip).then(s => s.length > 0 && s.every(x => f(cards[x])));
  const rare = f => f.count > 0 && f.count < 100000, dec = (...ds) => f => ds.includes(Math.max(1940, Math.floor(f.year / 10) * 10));
  const filt = async sel => { if(!await has('.fbody')) await click('[data-a=filters]'); await click(sel); };
  const s0 = await strip();
  ok('starts on everything, without the reserve, filters folded away', await every(f => !f.reserve) && !await has('.fbody'));
  await click('[data-a=filters]'); ok('Filters opens rare gems and nine decades', await has('.fbody [data-a=gems]') && await js("document.querySelectorAll('.fbody [data-a=dec]').length===9&&/pre-1950/i.test(document.querySelector('.fbody [data-a=dec]').innerText)"));
  await click('.fbody [data-a=gems][data-v="1"]'); ok('it stays open while you choose', await has('.fbody')); const s1 = await strip();
  ok('rare gems: only little-seen films, coming up too', await every(rare)); ok('the upcoming films changed', s1.join() !== s0.join());
  await filt('[data-a=dec][data-v="1970"]'); ok('with the 1970s: little-seen and from the 70s', await every(f => rare(f) && dec(1970)(f)) && (await strip()).length >= 5, (await strip()).length + ' films');
  await filt('[data-a=dec][data-v="1990"]'); ok('two decades at once', await every(f => rare(f) && dec(1970, 1990)(f)) && (await strip()).some(s => dec(1970)(cards[s])) && (await strip()).some(s => dec(1990)(cards[s])));
  await filt('[data-a=gems][data-v="0"]'); ok('decades alone: any size', await every(dec(1970, 1990)) && (await strip()).some(s => !rare(cards[s])));
  ok('the button counts what is on', (await text('.fbtn')).includes('2')); await open('/p/tester/quiet/', '.focus'); ok('the choice survives a reload', await every(dec(1970, 1990)));
  await filt('[data-a=nofilter]'); ok('clearing brings everything back', await every(f => !f.reserve) && (await strip()).length >= s0.length - 1); await press('Escape'); ok('Esc folds it away', !await has('.fbody'));
  const s3 = await strip(); await press('Tab'); ok('Tab skips', (await strip())[0] === s3[1]);
  await press('g'); await press('g'); ok('switching deals again, skipped film last', (await strip())[0] === s3[1] && (await strip()).at(-1) === s3[0]);

  console.log('\nWatchlist');
  const names = () => js("[...document.querySelectorAll('.list:not(.picks .list) .lvl')].map(x=>x.textContent)");
  await press('ArrowLeft'); await press('ArrowUp'); await press('ArrowLeft'); await press('ArrowRight'); await sleep(200);
  ok('one tab for both lists', await js("[...document.querySelectorAll('#tabs button')].map(b=>b.dataset.tab).join()==='grade,list,sort,reel'"));
  await click('[data-tab=list]'); ok('both show, labelled Watchlist and Like', (await names()).join() === 'Watchlist,Watchlist,Like', (await names()).join());
  await click('[data-a=love][data-v="1"]'); ok('only the ones I love', (await names()).join() === 'Watchlist,Watchlist');
  await cmd('Page.reload'); await sleep(300); await until(() => has('.lhead')); ok('the choice is kept', (await names()).join() === 'Watchlist,Watchlist'); await click('[data-a=love][data-v="0"]'); await click('[data-a=promote]'); await sleep(200);
  ok('↑ Watchlist moves a like up', (await names()).join() === 'Watchlist,Watchlist,Watchlist'); await click('[data-a=demote]'); await sleep(200); ok('↓ Like moves one back down', (await names()).join() === 'Watchlist,Watchlist,Like'); ok('the word shortlist is gone', !/shortlist/i.test(await js('document.body.innerText'))); await click('[data-tab=grade]');

  console.log('\nThe Web and the Wall');
  const idle = () => until(() => js('!!R&&!busy')), web = () => js("JSON.stringify(web.map(t=>t&&[t.id,t.films.map(f=>f.slug)]))").then(JSON.parse);
  await js("try{sessionStorage.setItem('cinescope-view','web')}catch(e){}"); await open('/p/tester/new?view=web', '[data-st]'); await click('[data-st="0"]'); await idle();
  ok('picking a film opens its web, with no questions', await until(() => has('#web .nd.f')) && !await has('.pan'));
  ok('no earlier picks above it, no reel below it', !await has('.tray') && !await has('.reelbox') && !await has('.strip'));
  ok('the name starts blank, asking to be filled in', await js("(()=>{const n=document.querySelector('#name');return n.value===''&&n.placeholder==='Name this pool'})()"));
  await click('#keep'); ok('and keeping without one asks for it', /name/i.test(await text('#kerr')) && await js("document.activeElement.id==='name'")); await js('document.activeElement.blur()');
  ok('naming and keeping are at the top', await js("document.querySelector('#name').getBoundingClientRect().bottom<110&&document.querySelector('#keep').getBoundingClientRect().bottom<110"));
  const w0 = await web(), spot = () => js("JSON.stringify([...document.querySelectorAll('.nd.t')].map(n=>[n.querySelector('[data-cut]').dataset.cut,n.style.left,n.style.top]))").then(JSON.parse), p0 = await spot();
  await click(`.nd [data-cut="${w0[1][0]}"]`); await sleep(60); await idle(); await sleep(500); const w1 = await web(), p1 = await spot();
  ok('× grows a new branch in its place and leaves every other one alone', w1[1] && w1[1][1].length > 0 && !w0.some(t => t[0] === w1[1][0]) && w0.every((t, i) => i === 1 || JSON.stringify(t) === JSON.stringify(w1[i])), JSON.stringify([w0, w1])); ok('and nothing moves', p1.length === p0.length && p1.every(p => p0.some(q => q.slice(1).join() === p.slice(1).join())));
  await press('z'); await sleep(60); await idle(); ok('undo puts the same branch back', JSON.stringify(await web()) === JSON.stringify(w0));
  await click('[data-renew]'); await sleep(60); await idle(); const w3 = await web(), had = w0.flatMap(t => t[1]);
  ok('Refresh web brings new branches and new films', w3.length > 0 && w3.every(t => t[1].length > 0) && w3.some(t => !w0.some(o => o[0] === t[0])) && w3.every(t => t[1].every(s => !had.includes(s))), JSON.stringify([w0, w3]));
  await press('z'); await sleep(60); await idle(); ok('and undo brings the old web back', JSON.stringify(await web()) === JSON.stringify(w0));
  const f1 = w0[0][1][0]; await click(`.nd.f[data-film="${f1}"]`); await hold('ArrowRight'); ok('holding → only says "seen it"', await js("armed==='R'&&!!open&&S.reacts.length===1"));
  await press('Escape'); ok('Esc takes the first key back', await js('armed===null&&!!open')); await click('.addn summary'); await js("document.querySelector('#fnote').focus()"); await cmd('Input.insertText', {text: 'loved how lonely it was, not the jokes'}); await press('Enter');
  await press('ArrowRight'); await press('ArrowUp'); await idle();
  ok('→ ↑ grades it and closes, no follow-up question', await js(`(()=>{const r=S.reacts.find(r=>r.slug==='${f1}');return !open&&!document.querySelector('.pan')&&r.v.side==='R'&&r.v.lv===5&&r.note.startsWith('loved how')})()`));
  ok('the note is read back', (await text('.nh'))?.includes('More: The loneliness') && (await text('.nh')).includes('Less: How stupid it is'), await text('.nh'));
  const w2 = await web(); ok('grading swaps only that film', w0.every((t, i) => w2[i][0] === t[0] && t[1].every(s => s === f1 || w2[i][1].includes(s))) && !w2.flat(2).includes(f1), JSON.stringify([w0, w2]));
  const f2 = await js("document.activeElement.dataset.film||''"); ok('the next film is ready', !!f2); await press('ArrowRight'); const f3 = await js('document.activeElement.dataset.film'); ok('arrows walk the web', !!f3 && f3 !== f2);
  await js('document.activeElement.click()'); await press('ArrowLeft'); await press('ArrowLeft'); await idle(); ok('← ← is not for me', await js(`(()=>{const v=S.reacts.find(r=>r.slug==='${f3}').v;return v.side==='L'&&v.lv<=2})()`));
  await click('#views [data-go=wall]'); ok('the wall fills', await until(() => js("document.querySelectorAll('.wall .tile').length>=12")));
  ok('Show different films is upper right, level with the search', await js("(()=>{const b=document.querySelector('[data-fresh]').getBoundingClientRect(),q=document.querySelector('#q').getBoundingClientRect(),w=document.querySelector('#wall').getBoundingClientRect();return Math.abs((b.top+b.bottom)-(q.top+q.bottom))<6&&Math.abs(b.right-w.right)<2&&b.bottom<=w.top})()"));
  ok('every film on the wall has an × you can see', await js("[...document.querySelectorAll('.wall .tile')].every(t=>{const x=t.querySelector('.pass');return x&&+getComputedStyle(x).opacity>.5&&x.getBoundingClientRect().width>=24})"));
  const nx = await js('S.reacts.length'), sx = await js("document.querySelector('[data-passw]').dataset.passw"); await idle(); await click('[data-passw]'); await sleep(50); await idle(); ok('× takes a film off the wall', await js(`!document.querySelector('.wall [data-slug="${sx}"]')&&S.reacts.find(r=>r.slug==='${sx}').kind==='no'`)); await press('z'); await sleep(50); await idle(); ok('and undo forgets it', await js('S.reacts.length') === nx);
  const n0 = await js('S.reacts.length'); await idle(); await click('[data-addw]'); await sleep(50); await idle(); ok('one click adds a film', await js('S.reacts.length') === n0 + 1);
  await click('.top .undoi'); await sleep(50); await idle(); ok('undo takes it out', await js('S.reacts.length') === n0);
  await js("document.querySelector('#name').value='From the web';document.querySelector('#name').dispatchEvent(new Event('input',{bubbles:true}))"); await click('#keep');
  ok('keeping it opens a reel', await until(() => js("location.pathname==='/p/tester/from-the-web/'&&!!document.querySelector('.focus')"), 20000));
  const kept = path.join(app, 'profiles/tester/pools/from-the-web'); ok('the note is saved with the pool', fs.existsSync(kept + '/notes.json') && fs.readFileSync(kept + '/notes.json', 'utf8').includes('lonely'));

  console.log('\nFilters in every view');
  const all = Object.fromEntries(fs.readFileSync(path.join(app, 'data/films.jsonl'), 'utf8').trim().split('\n').map(l => JSON.parse(l)).map(f => [f.slug, {year: +f.year, count: f.rating_count}]));
  const fits = (l, f) => l.length > 0 && l.every(s => f(all[s])), onWeb = async () => (await web()).filter(Boolean).flatMap(t => t[1]), onWall = () => js("[...document.querySelectorAll('.wall .tile[data-slug]')].map(t=>t.dataset.slug)");
  await js("sessionStorage.setItem('cinescope-view','web')"); await open('/p/tester/new?view=web', '[data-st]'); ok('no filters before there is anything to filter', await js("document.querySelector('#flt').hidden")); await click('[data-st="0"]'); await idle(); await until(() => has('#web .nd.f'));
  const n1 = await js('S.reacts.length'); await click('#flt .fbtn'); ok('Filters opens on the web, with counts', await has('.fbody [data-a=gems]') && await js("document.querySelectorAll('.fbody [data-a=dec] small').length===9"));
  await click('.fbody [data-a=gems][data-v="1"]'); await sleep(60); await idle(); ok('the web shows only rare gems', fits(await onWeb(), rare), (await onWeb()).join()); ok('and what you said stays', await js('S.reacts.length') === n1);
  await click('.fbody [data-a=dec][data-v="1990"]'); await sleep(60); await idle(); ok('and only the 1990s', fits(await onWeb(), f => rare(f) && dec(1990)(f)), (await onWeb()).join());
  await press('Escape'); ok('Esc folds it away, web still there', !await has('.fbody') && await has('#web .nd.f'));
  await press('z'); await sleep(60); await idle(); if(await js('S.reacts.length') < n1){ await click('[data-st="0"]'); await sleep(60); await idle(); } ok('undo never brings back a film the filters hide', fits(await onWeb(), f => rare(f) && dec(1990)(f)), (await onWeb()).join());
  await click('#views [data-go=wall]'); await until(async () => (await onWall()).length > 0); ok('the wall has the same filters on', fits(await onWall(), f => rare(f) && dec(1990)(f)) && (await text('.fbtn')).includes('2'), (await onWall()).join());
  await press('g'); await sleep(60); await idle(); ok('G works here too', fits(await onWall(), dec(1990)) && (await onWall()).some(s => !rare(all[s])));
  await click('#views [data-go=seed]'); await until(() => js("document.readyState==='complete'&&typeof current==='function'&&!!current()")); ok('the card has them on as well', await js("(()=>{const y=+current().year;return y>=1990&&y<2000})()") && await js("S.queue.every(f=>+f.year>=1990&&+f.year<2000)"));
  await click('#flt .fbtn'); await click('.fbody [data-a=dec][data-v="1980"]'); await click('.fbody [data-a=dec][data-v="1990"]'); await until(() => js('!!current()')); ok('changing them there deals again', await js("S.queue.length>0&&S.queue.every(f=>+f.year>=1980&&+f.year<1990)"));
  await click('.fbody [data-a=nofilter]'); await until(() => js('!!current()')); await press('Escape'); ok('clearing works', await js("!cutOn()&&!document.querySelector('.fbtn b')"));
  await sleep(700); for(const d of (await (await fetch(base + '/api/p/tester/pools')).json()).drafts) await fetch(base + '/api/p/tester/drafts/' + d.id + '/delete', {method: 'POST', body: '{}'}).then(r => r.text());   // read replies, or node's fetch can crash

  console.log('\nSwitching between seed & grade and the web');
  const go = async v => { await click(`#views [data-go=${v}]`); if(!await until(() => js(`document.readyState==='complete'&&!!document.querySelector('#views [data-go=${v}].on')`))) throw Error('did not switch to ' + v); await sleep(150); };
  const drafts = async () => (await (await fetch(base + '/api/p/tester/pools')).json()).drafts;
  await open('/p/tester/new', '[data-add]'); ok('one button leads to the web, no "three ways"', (await text('#viaweb')).toLowerCase() === 'seed via related web' && !(await text('body')).toLowerCase().includes('three new ways'));
  await click('[data-add]'); await sleep(100); await until(() => js("!document.querySelector('#deal').disabled&&!!S.sugg")); await click('#deal'); await until(() => js('!!current()'));
  await js("key('ArrowRight');key('ArrowUp')"); await until(() => js('!!current()')); await js("key('ArrowLeft');key('ArrowDown')"); await until(() => js('!!current()')); await js("key('ArrowLeft');key('ArrowRight')");
  const seed0 = await js('S.seeds[0].slug'), v0 = await js('JSON.stringify(S.order.map(s=>[s,S.verdicts[s].side,S.verdicts[s].lv]))'), [lovedOne, neverOne] = JSON.parse(v0).map(x => x[0]);
  await go('web'); await until(() => js('!!R&&!busy'));
  ok('the web opens with the same films', await js(`S.reacts.some(r=>r.slug==='${seed0}'&&r.w>0)&&S.reacts.some(r=>r.slug==='${lovedOne}'&&r.w===1)&&S.reacts.some(r=>r.slug==='${neverOne}'&&r.w===-1)`));
  await js(`mine('${lovedOne}')`); await click('.addn summary'); await js("document.querySelector('#fnote').focus()"); await cmd('Input.insertText', {text: 'loved how lonely it was'}); await click('[data-shut]'); await sleep(50); await until(() => js('!busy&&!open'));
  await click('#views [data-go=wall]'); await until(() => has('[data-addw]')); const added = await js("document.querySelector('[data-addw]').dataset.addw"); await click('[data-addw]'); await sleep(50); await until(() => js('!busy'));
  await go('seed'); await until(() => js('!!current()'));
  const v1 = JSON.parse(await js('JSON.stringify(S.order.map(s=>[s,S.verdicts[s].side,S.verdicts[s].lv]))'));
  ok('grades come back exactly as given', JSON.parse(v0).every(x => v1.some(y => y.join() === x.join())), JSON.stringify(v1)); ok('a film added in the web counts as graded', v1.some(x => x[0] === added)); ok('it reopens on grading, with the seed film', await js(`S.stage==='reel'&&S.seeds.length===1&&S.seeds[0].slug==='${seed0}'`));
  ok('what the web heard steers the deal', await js("told()&&S.web.beliefs.lonely>0"));
  await click('#undo'); await sleep(50); await go('web'); await until(() => js('!!R&&!busy'));
  ok('an undo in one view holds in the other', !await js(`S.reacts.some(r=>r.slug==='${added}')`)); ok('the note is still there', await js(`S.reacts.find(r=>r.slug==='${lovedOne}').note==='loved how lonely it was'`));
  await cmd('Page.reload'); await sleep(400); await until(() => js('!!R&&!busy')); ok('a reload keeps it all', await js(`S.reacts.find(r=>r.slug==='${lovedOne}').note==='loved how lonely it was'`));
  ok('one draft, resuming in the web', await until(async () => { const d = await drafts(); return d.length === 1 && d[0].view === 'web'; }, 3000)   /* autosave waits half a second */, JSON.stringify(await drafts()));
  await go('seed'); await until(() => js('!!current()')); await js("document.querySelector('#name').value='Both ways'"); await click('#go'); await until(() => js("location.pathname==='/p/tester/both-ways/'&&!!document.querySelector('.focus')"), 20000);
  const bw = path.join(app, 'profiles/tester/pools/both-ways/notes.json'), g2 = await grades();
  ok('keeping it saves the note and the grades', fs.existsSync(bw) && g2[lovedOne]?.rating === 5 && !!g2[neverOne]?.never, JSON.stringify([g2[lovedOne], g2[neverOne]])); ok('and the draft is gone', (await drafts()).length === 0);
  await open('/p/tester/new?view=web', '#q'); await js("document.querySelector('#q').value='lonely, but funny'"); await js("document.querySelector('.say').requestSubmit()"); await sleep(50); await until(() => js('!!R&&!busy'));
  await go('seed'); ok('a start from words carries over too', await js("document.querySelector('#want').value==='lonely, but funny'")); await go('web'); ok('and back', await until(() => js("S.text==='lonely, but funny'&&!!R")));

  console.log('\nThe web for a pool you kept');
  const settle = () => until(() => js("!!R&&!busy")), prof = f => JSON.parse(fs.readFileSync(path.join(app, 'profiles/tester', f)));
  const toWeb = async () => { await click('#views [data-v=web]'); if(!await until(() => js("location.pathname==='/p/tester/both-ways/web'&&document.readyState==='complete'&&!!document.querySelector('#views [data-go=web].on')"))) throw Error('no web'); await settle(); };
  const toGrade = async () => { await click('#views [data-go=seed]'); if(!await until(() => js("location.pathname==='/p/tester/both-ways/'&&!!document.querySelector('.focus')"))) throw Error('no grade page'); await sleep(300); };
  await open('/p/tester/both-ways/', '.focus'); await until(() => js("document.querySelector('#ident').hidden")); await toWeb();
  ok('the page says which view you are in', await js("document.querySelector('#views [data-go=web]').getAttribute('aria-pressed')==='true'"));
  const k0 = await grades(), fk = () => js("JSON.stringify(S.reacts.map(r=>[r.slug,r.w>0,!!r.mine]))").then(JSON.parse);
  ok('it opens on the pool’s own films', (await fk()).some(r => r[0] === lovedOne && r[1]) && (await fk()).some(r => r[0] === neverOne && !r[1]) && (await fk()).every(r => !r[2]), JSON.stringify(await fk()));
  ok('with what was said when it was made', await js(`S.reacts.find(r=>r.slug==='${lovedOne}').note==='loved how lonely it was'`));
  await sleep(700); ok('just looking changes nothing', JSON.stringify(await grades()) === JSON.stringify(k0));
  await click('#views [data-go=wall]'); await until(() => has('[data-addw]')); const put = await js("document.querySelector('[data-addw]').dataset.addw"); await click('[data-addw]');
  ok('one click saves it to the pool', await until(async () => { const g = (await grades())[put]; return g?.interest === 4 && g.pool === 'both-ways'; }), JSON.stringify((await grades())[put]));
  await until(() => js('!busy')); await click('.top [data-undo]'); ok('undo takes it back out', await until(async () => !(await grades())[put]?.status)); await until(() => js('!busy'));
  await js(`mine('${lovedOne}')`); await press('ArrowRight'); await press('ArrowLeft'); ok('re-grading an old film here saves', await until(async () => (await grades())[lovedOne].rating < 4)); await until(() => js('!busy'));
  await press('z'); ok('and undo restores the verdict it had', await until(async () => (await grades())[lovedOne].rating === 5), JSON.stringify((await grades())[lovedOne])); await until(() => js('!busy'));
  await click('#views [data-go=web]'); await until(() => has('.nd [data-pull]')); const th = await js("document.querySelector('.nd [data-pull]').dataset.pull"); await click('.nd [data-pull]'); await until(() => js('!busy'));
  await click('#views [data-go=wall]'); await until(() => js("!busy&&!!document.querySelector('[data-addw]')")); const put2 = await js("document.querySelector('[data-addw]').dataset.addw"); await click('[data-addw]'); await toGrade();
  ok('switching straight away loses nothing', (await grades())[put2]?.interest === 4 && prof('pools/both-ways/web.json').state.pulls[th] === 1);
  ok('a pulled thread steers the next recut', prof('profile.json').pools['both-ways'].settings.criteria.feelings[th] > 0);
  await toWeb(); ok('and it is all there on return', await js(`S.pulls['${th}']===1&&S.reacts.some(r=>r.slug==='${put2}'&&r.mine)`));
  await toGrade(); await fetch(base + '/api/p/tester/grades/' + put2, {method: 'POST', body: JSON.stringify({title: put2, status: 'seen', rating: 5, pool: 'both-ways'})});
  await toWeb(); await js(`mine('${put2}')`); ok('a film you re-graded since can’t be taken out here', !await has('[data-unadd]') && (await text('.pan .bc')).length > 0);
  const box = () => js("(()=>{const r=document.querySelector('#views').getBoundingClientRect();return [Math.round(r.right),Math.round(r.top),Math.round(r.width)].join()})()"), at = [];
  for(const [p, sel] of [['/p/tester/', '.focus'], ['/p/tester/both-ways/', '.focus'], ['/p/tester/both-ways/web', '#app'], ['/p/tester/new', '[data-add]'], ['/p/tester/new?view=web', '#q']]){ await open(p, sel); await sleep(350); at.push(await box()); }
  ok('Card / Web / Wall is in the same spot on every page', new Set(at).size === 1, at.join(' | '));
  await open('/p/tester/', '.focus'); await click('#views [data-v=wall]'); ok('from the mix it asks which pool', await until(() => has('#pop.open [data-a=view][data-v=wall][data-p=both-ways]'))); await click('#pop [data-p=both-ways]'); ok('and opens the view you chose', await until(() => js("location.pathname==='/p/tester/both-ways/web'&&!!document.querySelector('#views [data-go=wall].on')")));


  console.log('\nStarting from three films');
  await open('/p/tester/new', '[data-add]'); await click('[data-add]'); await until(() => js("!document.querySelector('#deal').disabled")); await click('#deal'); await until(() => js('!!current()'));
  ok('no progress bar, a blank name, and three actors', !await has('#prog') && await js("document.querySelector('#name').value===''") && (await text('.mini .cast')).startsWith('With '));
  await hold('ArrowRight'); ok('holding → only answers "seen it"', await js("S.order.length===0&&S.pending==='R'")); await press('ArrowRight'); ok('the second key grades it', await js('S.order.length===1'));
  for(let i = 1; i < 12; i++){ await until(() => js('!!current()')); await js("key('ArrowLeft');key('ArrowRight')"); }
  ok('after 12, "Deal 12 more" is the main button', await until(() => has('#again.cta')));

  console.log('\nYour profile');
  const pic = await js("(()=>{const c=document.createElement('canvas');c.width=600;c.height=300;const x=c.getContext('2d');x.fillStyle='#f00';x.fillRect(0,0,300,300);x.fillStyle='#00f';x.fillRect(300,0,300,300);return c.toDataURL('image/png').split(',')[1]})()");
  const png = path.join(tmp, 'me.png'), junk = path.join(tmp, 'junk.png'); fs.writeFileSync(png, Buffer.from(pic, 'base64')); fs.writeFileSync(junk, 'not a picture');
  const give = async f => { const {result: {root}} = await cmd('DOM.getDocument'), {result: {nodeId}} = await cmd('DOM.querySelector', {nodeId: root.nodeId, selector: '#file'}); await cmd('DOM.setFileInputFiles', {nodeId, files: [f]}); };
  const color = () => js("[...document.querySelector('#crop').getContext('2d').getImageData(200,200,1,1).data].slice(0,3).map(v=>v>128?1:0).join('')"), saved = () => until(async () => await text('#done') === 'Saved');
  const file = path.join(app, 'profiles/tester/avatar.jpg'), pj = () => prof('profile.json'), pools0 = JSON.stringify(pj().pools), api = '/api/p/tester/';
  await (await fetch(base + '/api/profiles', {method: 'POST', body: JSON.stringify({name: 'alex'})})).text();
  await open('/p/tester/both-ways/', '.focus'); ok('a letter until there is a picture', (await text('#b-prof')) === 'T'); await click('#b-prof'); await until(() => has('#pop.open .gear')); ok('every account has a gear', await js("document.querySelectorAll('#pop .prow').length===2&&[...document.querySelectorAll('#pop .prow')].every(r=>r.querySelector('.gear').getBoundingClientRect().left>=r.querySelector('.opt').getBoundingClientRect().right)"));
  await click('#pop .gear[href="/p/alex/profile"]'); await until(() => js("location.pathname==='/p/alex/profile'&&!!document.querySelector('#save')")); await js("document.querySelector('#pname').focus()"); await cmd('Input.insertText', {text: 'Alexa'}); await click('#save'); await saved();
  ok('it edits that account, not yours', JSON.parse(fs.readFileSync(path.join(app, 'profiles/alex/profile.json'))).title === 'Alexa' && !('title' in pj())); await click('#back'); ok('and Back returns you to your own page', await until(() => js("location.pathname==='/p/tester/both-ways/'&&!!document.querySelector('.focus')")));
  await click('#b-prof'); await until(() => has('#pop.open .gear')); await click('#pop .gear[href="/p/tester/profile"]');
  ok('your own gear leads to your profile', await until(() => js("location.pathname==='/p/tester/profile'&&!!document.querySelector('#save')"))); ok('nothing to save yet', await js("document.querySelector('#save').disabled"));
  await give(junk); ok('a file that isn’t a picture is refused', await until(async () => /JPEG or PNG/.test(await text('#err'))));
  await give(png); ok('a picture shows in the circle', await until(() => js("!document.querySelector('#crop').hidden")));
  const zoom = v => js(`(()=>{const z=document.querySelector('#zoom');z.value=${v};z.dispatchEvent(new Event('input'));return x})()`);
  const x1 = await zoom(1); await zoom(3); const old = await js('window.was=img,1'); await give(png); await until(() => js('img!==window.was')); ok('a second picture starts unzoomed', old && Math.abs(await zoom(1) - x1) < 1);
  await js("document.querySelector('#crop').focus()"); for(let i = 0; i < 4; i++) await press('ArrowRight'); ok('and can be moved', await color() === '100', await color());
  await js("document.querySelector('#pname').focus()"); await cmd('Input.insertText', {text: 'Terry <b>'}); await click('#save'); ok('saving works', await saved(), await text('#err'));
  ok('the picture is a small jpeg in the profile', fs.existsSync(file) && fs.readFileSync(file).subarray(0, 3).toString('hex') === 'ffd8ff' && fs.statSync(file).size < 200000); ok('the name is saved and pools are untouched', pj().title === 'Terry <b>' && pj().name === 'tester' && JSON.stringify(pj().pools) === pools0);
  const shows = sel => until(() => js(`(()=>{const i=document.querySelector('${sel} img');return !!i&&i.complete&&i.naturalWidth===400})()`), 4000);
  for(const [p, sel] of [['/p/tester/both-ways/', '#b-prof'], ['/p/tester/', '#b-prof'], ['/p/tester/both-ways/web', '#me'], ['/p/tester/new', '#me'], ['/p/tester/new?view=web', '#me'], ['/p/tester/pools', '#me']]){ await open(p, sel); ok('the picture shows on ' + p, await shows(sel) && await js(`document.querySelector('${sel}').title==='Terry <b>'`)); }
  const bad = await fetch(base + api + 'avatar', {method: 'POST', body: '<svg onload=alert(1)>'}); await bad.text(); const cross = await fetch(base + api + 'avatar', {method: 'POST', headers: {Origin: 'http://evil.test'}, body: 'x'}); await cross.text();
  ok('the server takes only jpegs, only from its own pages', bad.status === 400 && cross.status === 403);
  await open('/p/tester/profile', '#pic'); await click('#drop'); await js("document.querySelector('#pname').value='';document.querySelector('#pname').dispatchEvent(new Event('input'))"); ok('nothing goes until you save', fs.existsSync(file)); await click('#save'); await saved();
  ok('removing both goes back to the letter', !fs.existsSync(file) && !('title' in pj())); await open('/p/tester/both-ways/', '.focus'); ok('in the header too', await until(async () => (await text('#b-prof')) === 'T'));

  console.log('\nPages built by an older version');   // not both-ways: its first crawl is still going, and that rebuilds it
  const st = await (await fetch(base + '/api/p/tester/reweigh')).json(); console.log('     crawling:', st.running && st.pool, 'waiting:', st.queued.join());
  for(const [f, p] of [['pools/quiet/dailies.html', 'quiet/'], ['dailies.html', '']]){
    const at = path.join(app, 'profiles/tester', f), was = fs.readFileSync(at, 'utf8'), tag = /<meta name="cinescope-ui" content="\w+">\n/, when = t => t.match(/"built_at": (\d+)/)[1];
    fs.writeFileSync(at, was.replace(tag, '').replace(/id="flt"/, 'id="oldflt"')); const now = await (await fetch(base + '/p/tester/' + p)).text();
    ok('are rebuilt when opened: /p/tester/' + p, tag.test(now) && now.includes('id="flt"') && !now.includes('oldflt')); ok('as the same cut', +when(now) <= +when(was) && now.match(/"iteration": "[^"]*"/)[0] === was.match(/"iteration": "[^"]*"/)[0]);
    const t = fs.statSync(at).mtimeMs; await (await fetch(base + '/p/tester/' + p)).text(); ok('just once', fs.statSync(at).mtimeMs === t);
  }

  console.log('\nOther pages');
  ok('old /try links lead to the web', (await fetch(base + '/p/tester/try/call').then(async r => (await r.text(), r))).url.endsWith('/new?view=web'));
  for(const [p, sel] of [['/p/tester/pools', '.pc'], ['/new', 'input']]){ await open(p, 'body'); ok(p, await until(() => has(sel))); }
  ok('no script errors anywhere', !errors.length, errors.join('\n'));
}catch(e){ fails++; console.error('CRASH', e.message); }
finally{
  chrome?.kill(); try{ process.kill(-srv.pid); }catch(e){}
  await sleep(400); fs.rmSync(tmp, {recursive: true, force: true, maxRetries: 5});
}
console.log(`\n${ran - fails} of ${ran} passed`); process.exit(fails ? 1 : 0);
