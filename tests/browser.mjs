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
  await open('/p/tester/new?view=web', '[data-st]'); await click('[data-st="0"]'); ok('picking a film asks what it was', await until(() => has('#fnote')));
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

  console.log('\nSwitching between seed & grade and the web');
  const go = async v => { await click(`[data-go=${v}]`); if(!await until(() => js(`document.readyState==='complete'&&!!document.querySelector('[data-go=${v}].on')`))) throw Error('did not switch to ' + v); await sleep(150); };
  const drafts = async () => (await (await fetch(base + '/api/p/tester/pools')).json()).drafts;
  await open('/p/tester/new', '[data-add]'); ok('one button leads to the web, no "three ways"', (await text('#viaweb')).toLowerCase() === 'seed via related web' && !(await text('body')).toLowerCase().includes('three new ways'));
  await click('[data-add]'); await sleep(100); await until(() => js("!document.querySelector('#deal').disabled&&!!S.sugg")); await click('#deal'); await until(() => js('!!current()'));
  await js("key('ArrowRight');key('ArrowUp')"); await until(() => js('!!current()')); await js("key('ArrowLeft');key('ArrowDown')"); await until(() => js('!!current()')); await js("key('ArrowLeft');key('ArrowRight')");
  const seed0 = await js('S.seeds[0].slug'), v0 = await js('JSON.stringify(S.order.map(s=>[s,S.verdicts[s].side,S.verdicts[s].lv]))'), [lovedOne, neverOne] = JSON.parse(v0).map(x => x[0]);
  await go('web'); await until(() => js('!!R&&!busy'));
  ok('the web opens with the same films', await js(`S.reacts.some(r=>r.slug==='${seed0}'&&r.w>0)&&S.reacts.some(r=>r.slug==='${lovedOne}'&&r.w===1)&&S.reacts.some(r=>r.slug==='${neverOne}'&&r.w===-1)`));
  await click(`[data-mine="${lovedOne}"]`); await until(() => has('#fnote')); await js("document.querySelector('#fnote').focus()"); await cmd('Input.insertText', {text: 'loved how lonely it was'}); await click('[data-next]'); await until(() => js('!busy&&!open'));
  await click('[data-view=wall]'); await until(() => has('[data-addw]')); const added = await js("document.querySelector('[data-addw]').dataset.addw"); await click('[data-addw]'); await sleep(50); await until(() => js('!busy'));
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
  const settle = () => until(() => js("!!R&&!busy&&!!document.querySelector('.tray .ti')")), prof = f => JSON.parse(fs.readFileSync(path.join(app, 'profiles/tester', f)));
  const toWeb = async () => { await click('#b-web'); if(!await until(() => js("location.pathname==='/p/tester/both-ways/web'&&document.readyState==='complete'&&!!document.querySelector('[data-go=web].on')"))) throw Error('no web'); await settle(); };
  const toGrade = async () => { await click('.top [data-go=seed]'); if(!await until(() => js("location.pathname==='/p/tester/both-ways/'&&!!document.querySelector('.focus')"))) throw Error('no grade page'); await sleep(300); };
  await open('/p/tester/both-ways/', '.focus'); await until(() => js("document.querySelector('#ident').hidden")); await toWeb();
  ok('the page says which view you are in', await js("document.querySelector('[data-go=web]').getAttribute('aria-pressed')==='true'"));
  const k0 = await grades(), fk = () => js("JSON.stringify(S.reacts.map(r=>[r.slug,r.w>0,!!r.mine]))").then(JSON.parse);
  ok('it opens on the pool’s own films', (await fk()).some(r => r[0] === lovedOne && r[1]) && (await fk()).some(r => r[0] === neverOne && !r[1]) && (await fk()).every(r => !r[2]), JSON.stringify(await fk()));
  ok('with what was said when it was made', await js(`S.reacts.find(r=>r.slug==='${lovedOne}').note==='loved how lonely it was'`));
  await sleep(700); ok('just looking changes nothing', JSON.stringify(await grades()) === JSON.stringify(k0));
  if(!await has('#wall')) await click('[data-view=wall]'); await until(() => has('[data-addw]')); const put = await js("document.querySelector('[data-addw]').dataset.addw"); await click('[data-addw]');
  ok('one click saves it to the pool', await until(async () => { const g = (await grades())[put]; return g?.interest === 4 && g.pool === 'both-ways'; }), JSON.stringify((await grades())[put]));
  await until(() => js('!busy')); await click('.top [data-undo]'); ok('undo takes it back out', await until(async () => !(await grades())[put]?.status)); await until(() => js('!busy'));
  await click(`[data-unadd="${lovedOne}"]`); await sleep(900); ok('taking an old film out of the web keeps its verdict', (await grades())[lovedOne].rating === 5 && !(await fk()).some(r => r[0] === lovedOne));
  await until(() => js('!busy')); await click('[data-view=web]'); await until(() => has('.nd [data-pull]')); const th = await js("document.querySelector('.nd [data-pull]').dataset.pull"); await click('.nd [data-pull]'); await until(() => js('!busy'));
  await click('[data-view=wall]'); await until(() => js("!busy&&!!document.querySelector('[data-addw]')")); const put2 = await js("document.querySelector('[data-addw]').dataset.addw"); await click('[data-addw]'); await toGrade();
  ok('switching straight away loses nothing', (await grades())[put2]?.interest === 4 && prof('pools/both-ways/web.json').state.pulls[th] === 1);
  ok('a pulled thread steers the next recut', prof('profile.json').pools['both-ways'].settings.criteria.feelings[th] > 0);
  await toWeb(); ok('and it is all there on return', await js(`S.pulls['${th}']===1&&S.out.includes('${lovedOne}')&&S.reacts.some(r=>r.slug==='${put2}'&&r.mine)`));
  await toGrade(); await fetch(base + '/api/p/tester/grades/' + put2, {method: 'POST', body: JSON.stringify({title: put2, status: 'seen', rating: 5, pool: 'both-ways'})});
  await toWeb(); await click(`[data-unadd="${put2}"]`); await sleep(900); ok('a film you re-graded since is never ungraded here', (await grades())[put2]?.rating === 5);
  await open('/p/tester/', '#b-web'); ok('the web switch sits above the filters, not in the tabs', await js("!document.querySelector('#tabs #b-web')&&document.querySelector('.tools').firstElementChild.contains(document.querySelector('#b-web'))&&document.querySelector('#b-web').getBoundingClientRect().bottom<=document.querySelector('[data-c=gems]').getBoundingClientRect().top")); await until(() => js("document.querySelector('#ident').hidden")); await click('#b-web'); ok('from the mix it asks which pool', await until(() => has('#pop.open [data-a=web][data-p=both-ways]')));

  console.log('\nStarting from three films');
  await open('/p/tester/new', '[data-add]'); await click('[data-add]'); await until(() => js("!document.querySelector('#deal').disabled")); await click('#deal'); await until(() => js('!!current()'));
  await hold('ArrowRight'); ok('holding → only answers "seen it"', await js("S.order.length===0&&S.pending==='R'")); await press('ArrowRight'); ok('the second key grades it', await js('S.order.length===1'));
  for(let i = 1; i < 12; i++){ await until(() => js('!!current()')); await js("key('ArrowLeft');key('ArrowRight')"); }
  ok('after 12, "Deal 12 more" is the main button', await until(() => has('#again.cta')));

  console.log('\nOther pages');
  ok('old /try links lead to the web', (await fetch(base + '/p/tester/try/call')).url.endsWith('/new?view=web'));
  for(const [p, sel] of [['/p/tester/pools', '.pc'], ['/new', 'input']]){ await open(p, 'body'); ok(p, await until(() => has(sel))); }
  ok('no script errors anywhere', !errors.length, errors.join('\n'));
}catch(e){ fails++; console.error('CRASH', e.message); }
finally{
  chrome?.kill(); try{ process.kill(-srv.pid); }catch(e){}
  await sleep(400); fs.rmSync(tmp, {recursive: true, force: true, maxRetries: 5});
}
console.log(`\n${ran - fails} of ${ran} passed`); process.exit(fails ? 1 : 0);
