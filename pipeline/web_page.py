"""The related web: starting a pool by following what a film stirs up.

One film (or one sentence) opens out into the feelings it might be about, each
a thread to pull closer or cut. The Wall is the same matches as a grid. It's
the other view of /p/<profile>/new: both work on one draft, so switching keeps
every film, verdict and note. A pool you've kept has one too, at
/p/<profile>/<pool>/web: there it works on the pool itself, and what you say
about a film is saved as a verdict right away. moodwork.think does the working out, through
/api/p/<profile>/feel.
"""
import json

import viewbar
from profile_page import badge
from intake_page import DRAFT_JS, HEAD, UNDO_ICON, VERDICT_JS

CSS = r"""<style>
main.lab{max-width:1180px;padding-top:30px}
.lab h1{font-size:clamp(28px,4.4vw,50px);max-width:20ch}
.say{display:flex;gap:10px;max-width:900px}.say input{flex:1;font-size:17px}
.film{display:grid;grid-template-columns:minmax(0,270px) minmax(0,1fr);gap:30px;animation:rise .3s var(--ease) both}
.pic{position:relative;aspect-ratio:2/3;background:var(--fill2);border:1px solid var(--line);border-radius:4px;overflow:hidden}
.pic img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.pic span{position:absolute;inset:auto 0 0;padding:12px;font:600 14px/1.2 var(--bill);text-transform:uppercase;color:var(--mute)}
.film h1{font-size:clamp(24px,3vw,38px);margin:0 0 6px;max-width:none}
.mt{color:var(--mute);margin:0 0 12px}.bc{border-left:2px solid var(--acc);padding-left:12px;margin:0 0 14px;font-weight:600}
.sy{color:#c9c5ba;margin:0 0 20px;max-width:58ch}
.fe{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 14px}
.fc{min-height:42px;border:1px solid var(--line);background:var(--fill);border-radius:999px;padding:6px 16px;cursor:pointer;font-size:15px;transition:all .15s}
.fc:hover{border-color:var(--ink)}.fc.on{border-color:var(--acc);background:var(--acc-soft)}.fc.on.n{border-color:#ffb27a;background:rgb(255 150 90/.1)}
.mini-b{width:30px;height:30px;flex:none;border-radius:50%;border:1px solid var(--line);background:none;cursor:pointer;color:var(--mute);font-size:15px;line-height:1;padding:0}
.mini-b:hover{color:var(--ink);border-color:var(--ink)}
.nh{margin:12px 0 0}.nh .fe{margin:6px 0 0}.nh .fc{min-height:34px;font-size:13px;padding:4px 12px}
.wall .tile .why1{display:block;font-size:12px;color:var(--mute);line-height:1.35;margin-top:3px}.wall .tile.in .pic{border-color:var(--acc);box-shadow:var(--glow)}.wall .tile.in,.wall .tile.out{pointer-events:none}.wall .tile.out{opacity:.25}.wall .tile .pic .x{top:auto;bottom:8px;opacity:1;background:var(--acc);color:var(--on-acc);font-weight:700}
.wall .tile:hover .pic{border-color:var(--acc)}
.vbar{display:flex;justify-content:space-between;align-items:center;gap:12px 20px;margin-bottom:6px}.vbar .sub{margin:0}.vbar .search{flex:0 1 520px}.vbar .btn2{flex:none;min-height:36px}
/* web */
.seeding .web svg{opacity:calc(.3 + .7*var(--s));transition:opacity .6s}
.seeding .nd.c .fan .pic{border-color:color-mix(in srgb,var(--acc) calc(var(--s)*100%),var(--line));box-shadow:0 6px 20px #000,0 0 calc(var(--s)*30px) rgb(46 232 138/calc(var(--s)*.5));transition:border-color .6s,box-shadow .6s}
.warm,.seeding #views [data-go=seed]{color:color-mix(in srgb,var(--acc) calc(var(--s)*100%),var(--mute));transition:color .6s,opacity .6s,background .6s}
.seeding #views [data-go=seed]{opacity:calc(.4 + .6*var(--s));background:rgb(46 232 138/calc(var(--s)*.14))}
.goal{min-height:36px;display:flex;align-items:center;gap:8px 14px;flex-wrap:wrap}.goal .cta{height:34px;padding:0 16px;font-size:12px;letter-spacing:.12em}
.nd.c .nm{display:block;margin:12px auto 0;padding:0;border:0;background:none;color:var(--ink);font:700 17px/1.2 var(--font);cursor:pointer}.nd.c .nm:hover{color:var(--acc)}
.addn{margin:18px 0 0;border-top:1px solid var(--line);padding-top:14px}.addn summary{cursor:pointer;font:600 12px/1.4 var(--bill);letter-spacing:.14em;text-transform:uppercase;color:var(--mute)}.addn[open] summary{margin-bottom:10px;color:var(--ink)}
.nd.c .fan button{padding:0;border:0;background:none;cursor:pointer}.fm:focus-visible,.wall .tmain:focus-visible{outline:2px solid var(--acc);outline-offset:4px}
.web{position:relative;height:700px;margin:6px 0 0}
.web svg{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}.web line{stroke:var(--acc);transition:all .6s var(--ease)}
.nd{position:absolute;transform:translate(-50%,-50%);transition:left .6s var(--ease),top .6s var(--ease),opacity .4s}
.nd.new{opacity:0}
.nd.f{width:66px}.fm{display:block;width:100%;padding:0;border:0;background:none;cursor:pointer;position:relative}
.qa{position:absolute;top:-10px;right:-10px;z-index:3;width:28px;height:28px;display:grid;place-items:center;padding:0;border:2px solid var(--bg);border-radius:50%;background:var(--acc);color:var(--on-acc);font:700 17px/1 var(--font);cursor:pointer;transition:transform .15s}.qa:hover{transform:scale(1.2)}
.nd.f .pic{transition:border-color .15s,transform .15s}.nd.f:hover .pic{border-color:var(--acc);transform:scale(1.12)}.nd.f.liked .pic{border-color:var(--acc);box-shadow:var(--glow)}.nd.f .pic span{font-size:10px;padding:5px}
.nd.t{display:flex;align-items:center;gap:4px;background:#0b0b0a;border:1px solid var(--line);border-radius:999px;padding:4px 5px 4px 14px;white-space:nowrap;font-weight:600;font-size:14px;z-index:2}
.nd.t.sure{border-color:var(--acc);background:#07150e}
.nd.c{width:210px;text-align:center;z-index:2;background:radial-gradient(closest-side,var(--bg) 70%,transparent)}
.nd.c .fan{display:flex;justify-content:center}.nd.c small{display:block;margin-bottom:8px;font:600 11px/1 var(--bill);letter-spacing:.18em;text-transform:uppercase;color:var(--acc)}.nd.c .fan button{position:relative;margin:0 -9px}.nd.c .fan button:hover,.nd.c .fan button:focus-visible,.nd.f:hover,.nd.f:focus-within{z-index:5}
.tip{position:absolute;left:50%;top:calc(100% + 9px);transform:translateX(-50%);z-index:6;padding:5px 9px;background:var(--ink);color:var(--bg);border-radius:4px;font:600 13px/1.25 var(--font);width:max-content;max-width:210px;text-align:center;pointer-events:none;opacity:0;transition:opacity .12s}.tip i{font-style:normal;font-weight:400;white-space:nowrap}button:hover>.tip,button:focus-visible>.tip{opacity:1}
.nd.c .fan .pic{width:70px;box-shadow:0 6px 20px #000}.nd.c b{display:block;margin-top:10px;line-height:1.25}
.pan{position:fixed;right:0;top:100px;bottom:0;width:min(440px,100%);background:#0b0b0a;border-left:1px solid var(--line);z-index:20;padding:22px 24px;overflow:auto;animation:pan .25s var(--ease)}@keyframes pan{from{transform:translateX(30px);opacity:0}}
.pan .film{grid-template-columns:110px minmax(0,1fr);gap:16px}.pan .film h1{font-size:23px}.pan .x{float:right;display:flex;align-items:center;gap:8px}
.wl{display:none}
@media (max-width:900px){ .web{height:auto}.web svg,.web .nd{display:none}.wl .nd.c{position:static;transform:none;width:auto;padding:6px 0 18px}.wl{display:block}.wl .tr{border-bottom:1px solid var(--line);padding:14px 0}.wl .tr>div:first-child{display:flex;justify-content:space-between;align-items:center;font-weight:600}.wl .tr>div:last-child{display:flex;gap:10px;margin-top:10px}.wl .f{width:84px;position:relative}}
@media (max-width:640px){.pan{top:0}.film{grid-template-columns:104px minmax(0,1fr);gap:16px}.film .sy{grid-column:1/-1}.film .tx{display:contents}.film .hd{grid-column:2}.say{flex-wrap:wrap}.say input{flex-basis:100%}}
</style>"""

JS = r"""
const D = __DATA__, API = '/api/p/' + encodeURIComponent(D.profile);
const $ = s => document.querySelector(s);
const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
async function post(url, body){
  try{ return await (await fetch(url, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)})).json(); }
  catch(e){ return {down: true, error: 'The server didn’t answer. Is it still running?'}; }
}
// Everything the person has done. The server keeps none of it, so undo is a snapshot.
const blank = () => ({text: '', pulls: {}, reacts: [], exclude: [], skip: [], ui: {}});
const again = () => ({...blank(), ui: {name: S.ui.name}});   // starting over keeps the name
let view = 'web'; try{ view = sessionStorage.getItem('cinescope-view') || 'web'; }catch(e){}
let S = blank(), R = null, past = [], seq = 0, busy = false;
__VERDICT_JS__
__FILTER_JS__const decadeLeft = d => R && R.decades ? R.decades[d] || 0 : null, genreLeft = g => R && R.genres ? R.genres[g] || 0 : null;
// A filter changes what's on offer, not what you've said. Old pictures of the
// web would show films it hides, so undo redraws instead.
function onCut(){ web = []; slots = []; shots = shots.map(() => []); open = armed = null; if(!started()) return; if(R) R.wall = null; render(); think(FRESH); }
const KIND = {seed: .9, want: .6, loved: 1, no: -.6, hated: -1};
__DRAFT_JS__
// A film's verdict, if what was said amounts to one. "Not this" only means not
// this mood, and a film named by hand is a starting point, so neither is.
const verdictOf = r => r.v || ({loved: {side: 'R', lv: UP}, want: {side: 'L', lv: HIT}, hated: {side: 'R', lv: 1}})[r.kind] || null;
const asGrade = ({side, lv}) => side === 'R' ? {status: 'seen', rating: lv, interest: null, never: false}
  : lv === 'nv' ? {status: 'unseen', never: true, interest: null, rating: null} : {status: 'unseen', interest: lv, never: false, rating: null};
const PAST = () => 'cinescope-web-undo:' + (D.pool ? D.profile + '/' + D.pool.name : draftId);
// The draft keeps films and verdicts the way the grading view reads them, plus
// this view's own notes and threads. Coming back, whatever changed there wins.
const weigh = v => v.lv === 'nv' ? -1 : v.side === 'R' ? (v.lv > HIT ? 1 : v.lv === HIT ? .7 : v.lv <= 1 ? -1 : -.6) : v.lv > HIT ? .6 : v.lv === HIT ? .5 : v.lv < HIT - 1 ? -.4 : 0;
const agrees = (r, v) => { const o = r && verdictOf(r); return !!(o && o.side === v.side && o.lv === v.lv); };
// A verdict from the other view as a reaction here, keeping what was said about
// the film unless the verdict has turned from liking it to not, or back.
function fromVerdict(v, r){
  const w = weigh(v), said = r && (r.w > 0) === (w > 0);
  if(agrees(r, v)) return {...r, v};
  return {slug: v.slug, title: v.title, w, kind: w > 0 ? (v.side === 'R' ? 'loved' : 'want') : v.side === 'R' && w <= -1 ? 'hated' : 'no', why: said ? r.why || [] : [], note: said ? r.note : '', drop: said ? r.drop : [], v};
}
(function load(){
  const d = D.draft;
  if(D.pool) return;   // loadPool, below
  if(!d){   // a start left open from before this view saved drafts
    try{ const k = 'cinescope-try:' + D.profile + ':web', o = JSON.parse(sessionStorage.getItem(k)); if(o && o.S){ S = {...blank(), ...o.S}; sessionStorage.removeItem(k); } }catch(e){}
    return;
  }
  draftId = d.id; const w = d.web || {}, was = Object.fromEntries((w.reacts || []).map(r => [r.slug, r]));
  S = {...blank(), text: d.text || '', pulls: w.pulls || {}, skip: w.skip || [], ui: w.ui || {}};
  if(d.title && d.named) S.ui.name = d.title;
  if(d.view === 'web'){ S.reacts = w.reacts || []; S.exclude = w.exclude || []; try{ past = JSON.parse(sessionStorage.getItem(PAST())) || []; }catch(e){} return; }
  const V = d.verdicts || {}, seeds = d.seeds || [], out = {};
  (w.reacts || []).forEach(r => { if(!verdictOf(r) && r.kind !== 'seed' && (d.passed || []).includes(r.slug)) out[r.slug] = r; });
  seeds.forEach(f => { const r = was[f.slug]; out[f.slug] = r && (r.seed || r.kind === 'seed' || V[f.slug]) ? {...r, seed: true} : {slug: f.slug, title: f.title, w: KIND.seed, kind: 'seed', why: r ? r.why : [], note: r && r.note, drop: r && r.drop, seed: true}; });
  Object.values(V).forEach(v => {
    const r = was[v.slug]; out[v.slug] = agrees(r, v) ? fromVerdict(v, r) : {...fromVerdict(v, r), seed: seeds.some(f => f.slug === v.slug)};
  });
  S.reacts = Object.values(out); S.exclude = (d.passed || []).filter(x => !out[x]);
})();
// ---- a pool you've kept -------------------------------------------------------
// Its films set the scene. `mine` marks what was added from this view: only
// those are ever taken back out of the pool, by undo or by the x on them.
let held = {}, dirty = false, before = {};
const sig = () => S.reacts.filter(r => verdictOf(r)).map(r => r.slug + JSON.stringify(verdictOf(r))).sort().join();
const wanted = r => !r.mine ? null : r.kind === 'seed' ? 'in' : verdictOf(r) ? JSON.stringify(asGrade(verdictOf(r))) : null;
function loadPool(){
  const s = D.pool.state || {}, was = Object.fromEntries((s.reacts || []).map(r => [r.slug, r])), have = new Set(D.pool.films.map(f => f.slug));
  S = {...blank(), text: s.text || '', pulls: s.pulls || {}, exclude: s.exclude || [], skip: s.skip || []};
  const all = D.pool.films.map(f => {
    const r = was[f.slug], byHand = r && r.kind === 'seed' && r.mine;
    if(!f.v || byHand) return {why: [], ...r, slug: f.slug, title: f.title, w: KIND.seed, kind: 'seed', mine: !!byHand};
    return {...fromVerdict({slug: f.slug, title: f.title, ...f.v}, r), mine: !!(r && r.mine && agrees(r, f.v))};
  });
  const said = r => r.mine || (r.why || []).length || r.note;
  // The films it was started from always count; then the newest verdicts each way.
  const bare = all.filter(r => !said(r) && Math.abs(r.w) >= .4), hand = new Set(D.pool.films.filter(f => f.hand).map(f => f.slug)), up = bare.filter(r => r.w > 0);
  S.reacts = [...bare.filter(r => r.w < 0).slice(-20), ...up.filter(r => hand.has(r.slug)).slice(-30), ...up.filter(r => !hand.has(r.slug)).slice(-15), ...(s.reacts || []).filter(r => !have.has(r.slug) && r.kind === 'no' && !r.v), ...all.filter(said)];
  S.reacts.forEach(r => { const x = wanted(r); if(x) held[r.slug] = x; });
  // Verdicts given elsewhere: undoing a change made here puts these back.
  D.pool.films.forEach(f => { if(f.v && !held[f.slug]) before[f.slug] = {title: f.title, ...asGrade(f.v)}; });
  try{ const k = JSON.parse(sessionStorage.getItem(PAST())); if(k && k.sig === sig()) past = k.past; }catch(e){}
}
if(D.pool) loadPool();
// Everything already in the pool counts together as about three films, so what
// you do here can still move things.
function loads(){
  if(!D.pool) return r => r.w;
  const sum = up => S.reacts.filter(r => !r.mine && (r.w > 0) === up).reduce((n, r) => n + Math.abs(r.w), 0), up = Math.min(1, 3 / (sum(true) || 1)), dn = Math.min(1, 3 / (sum(false) || 1));
  return r => r.mine ? r.w : r.w * (r.w > 0 ? up : dn);
}
async function sync(){
  const now = {}; S.reacts.forEach(r => { const x = wanted(r); if(x) now[r.slug] = [x, r.title]; });
  const film = (s, on, title) => post(API + '/films/' + s, {pool: D.pool.name, title, in: on});
  const grade = (s, b) => post(API + '/grades/' + s, {pool: D.pool.name, src: 'fast', ...b});
  for(const s of new Set([...Object.keys(held), ...Object.keys(now)])){
    const a = held[s], [b, title] = now[s] || []; if(a === b) continue;
    let r = {};
    if(a && (a === 'in' || !b || b === 'in')) r = a === 'in' ? await film(s, false) : await grade(s, before[s] || {title: s, undo: true, status: null});
    if(!r.error && b) r = b === 'in' ? await film(s, true, title) : await grade(s, {title, ...JSON.parse(b)});
    if(r.error){ $('#msg').textContent = 'Not saved yet: ' + r.error; return false; }
    if(b) held[s] = b; else delete held[s];
  }
  if(D.pool){ clearTimeout(huntT); huntT = setTimeout(hunt, 1500); }
  return true;
}
const poolBody = () => {
  const told = Object.keys(S.pulls).length || S.reacts.some(r => r.note || (r.why || []).length);
  return {state: {text: S.text, pulls: S.pulls, skip: S.skip, exclude: S.exclude, reacts: S.reacts.filter(r => r.mine || r.note || (r.why || []).length || (r.kind === 'no' && !r.v))},
    feelings: told ? (R && R.beliefs) || undefined : null};
};
function savePool(){ if(!dirty) return; saving = saving.then(sync); clearTimeout(draftT); draftT = setTimeout(flushPool, 500); }
function flushPool(){
  clearTimeout(draftT); if(!dirty) return saving;
  return saving = saving.then(sync).then(async ok => { if(!ok){ clearTimeout(draftT); draftT = setTimeout(flushPool, 4000); return false; } const r = await post(API + '/pools/' + D.pool.name + '/web', poolBody()); if(r.error) $('#msg').textContent = 'Not saved yet: ' + r.error; if(r.down){ clearTimeout(draftT); draftT = setTimeout(flushPool, 4000); } return !r.error; });
}
function draftBody(){
  const card = r => { const c = (R && R.reacted && R.reacted[r.slug]) || {}; return {slug: r.slug, title: r.title, year: c.year, dirs: c.dirs, poster: c.poster || '/posters/' + r.slug + '.jpg'}; };
  let seeds = S.reacts.filter(r => r.kind === 'seed' || r.seed);
  if(!seeds.length) seeds = S.reacts.filter(r => r.w > 0).slice(0, 3);
  const d = D.draft || {}, verdicts = {};
  S.reacts.forEach(r => { const v = r.seed ? r.v : verdictOf(r); if(v) verdicts[r.slug] = {slug: r.slug, title: r.title, src: 'fast', ...v}; });
  return {title: S.ui.name || (R && R.readback.name) || (seeds[0] ? 'Like ' + seeds[0].title : S.text.slice(0, 40)), named: !!S.ui.name, text: S.text, view: 'web',
    seeds: seeds.map(card), picks: d.picks || {}, removed: d.removed || [], stage: started() ? 'reel' : 'pick', verdicts,
    passed: [...S.exclude, ...S.reacts.filter(r => !verdictOf(r) && r.kind === 'no').map(r => r.slug)],
    web: {pulls: S.pulls, skip: S.skip, reacts: S.reacts, exclude: S.exclude, ui: S.ui, beliefs: (R && R.beliefs) || (d.web || {}).beliefs || {}}};
}
// What's drawn: a slot per branch. Answers fill gaps; they never reshuffle the
// branches you left alone. `shots` keeps the picture that goes with each undo.
let web = [], shots = [], how = 0;
const KEEP = 0, SLOT = 1, FILL = 2, FRESH = 3, RENEW = 4;   // RENEW: fresh, and nothing that's up now
const gone = s => S.exclude.includes(s) || S.reacts.some(r => r.slug === s);
function settle(){
  const on = R.threads.on, h = how; how = KEEP;
  if(h >= FRESH || !web.some(Boolean)){ web = on.filter(t => t.films.length || S.pulls[t.id] > 0); return; }
  if(h === KEEP) return;
  const used = new Set(), take = (fs, n) => fs.filter(f => !gone(f.slug) && !used.has(f.slug)).slice(0, n).map(f => (used.add(f.slug), f));
  // A film you've dealt with leaves a gap; its replacement goes in the same spot.
  web = web.map(t => t && {...t, films: t.films.slice(0, 3).map(f => take([f], 1)[0] || null)});
  if(h === FILL) web = web.map(t => {
    const now = t && on.find(x => x.id === t.id); if(!now) return t;
    const next = take(now.films, 3 - t.films.filter(Boolean).length), films = t.films.map(f => f || next.shift()); return {...now, films: [...films, ...next]};
  });
  web = web.map(t => { const films = t && t.films.filter(Boolean); return films && films.length ? {...t, films} : null; });
  const spare = on.filter(x => x.films.length && !web.some(t => t && t.id === x.id));
  web = web.map(t => { const x = t || spare.shift(); return t || !x ? t : {...x, films: take(x.films, 3)}; });
}
const undoable = () => document.querySelectorAll('[data-undo]').forEach(b => b.disabled = !past.length);
const mark = () => { dirty = true; past.push(JSON.stringify(S)); shots.push(web); past = past.slice(-40); shots = shots.slice(-40); undoable(); };
const started = () => !!(S.text || Object.keys(S.pulls).length || S.reacts.length);
const store = () => { undoable(); saveDraft(); try{ if(D.pool) sessionStorage.setItem(PAST(), JSON.stringify({past, sig: sig()})); else if(draftId) sessionStorage.setItem(PAST(), JSON.stringify(past)); }catch(e){} };
undoable();
async function think(h = FRESH){
  how = Math.max(how, h);
  const shown = how === FRESH ? [] : web.flatMap(t => t ? t.films.map(f => f.slug) : []);
  const my = ++seq, load = loads(); busy = true; store();
  const r = await post(API + '/feel', {wall: view === 'wall', shown, hold: how === FILL || how === SLOT ? web.filter(Boolean).map(t => t.id) : [], skip: S.skip, cut: cutBody(), text: S.text, pulls: S.pulls, exclude: S.exclude, picks: (D.pool || D.draft || {}).picks || {},
    reacts: S.reacts.map(r => ({slug: r.slug, w: load(r), why: r.why, note: r.note, drop: r.drop}))});
  if(my !== seq) return false;
  busy = false;
  if(r.error){ $('#msg').textContent = r.error; if(R) render(); if(r.down) setTimeout(() => my === seq && think(KEEP), 4000); return false; }
  $('#msg').textContent = ''; R = r; settle(); store();
  // An answer can land mid-sentence; redrawing must not take the cursor.
  const a = document.activeElement, at = a && a.id === 'fnote' ? a.selectionStart : null;
  render();
  if(at !== null && $('#fnote')){ $('#fnote').focus(); $('#fnote').setSelectionRange(at, at); }
  return true;
}
function undo(){ if(!past.length) return; dirty = true; typing = null; S = JSON.parse(past.pop()); web = shots.pop() || []; how = KEEP; slots = []; open = null; if(!started()){ R = null; store(); return render(); } render(); think(KEEP); }
function restart(){ if(!confirm('Clear everything you’ve picked here and choose three new films?')) return; S = again(); R = null; past = []; web = []; slots = []; open = null; store(); render(); }
// Cutting a branch grows a new one in its place. The rest of the web stays as it is.
function pull(id, w){ mark(); S.pulls[id] = w; if(w < 0){ web = web.map(t => t && t.id === id ? null : t); if(R) render(); } think(w < 0 ? SLOT : FRESH); }
// New themes and new films all round. What's up now goes to the back of the line.
function renew(){
  if(busy) return;
  mark(); const now = web.filter(Boolean).map(t => t.id); S.skip = [...S.skip.filter(k => !now.includes(k)), ...now]; S.ui.noted = null;
  const b = $('[data-renew]'); if(b){ b.disabled = true; b.innerHTML = '<span class="spin"></span>Refreshing'; }
  think(RENEW);
}
const pic = f => `<div class="pic"><span>${esc(f.title)}</span>${f.poster ? `<img src="${esc(f.poster)}" alt="" onerror="this.remove()">` : ''}</div>`;
const meta = f => { const rt = f.runtime ? (f.runtime >= 60 ? Math.floor(f.runtime / 60) + 'h ' + f.runtime % 60 + 'm' : f.runtime + 'm') : ''; return [f.year, (f.dirs || []).join(', '), rt].filter(Boolean).map(esc).join(' · '); };
let typing = null;   // a note being written: {slug, text}
const reacted = () => open && S.reacts.find(x => x.slug === open.slug);
function saveNote(){
  const r = reacted(), t = typing; if(!r) return null;   // not graded yet: it waits for the verdict
  typing = null;
  if(!t || t.slug !== r.slug || t.text.trim() === (r.note || '')) return null;
  mark(); r.note = t.text.trim(); r.drop = []; return think(FILL);
}
// Moving on with a note half-entered still counts it.
async function leave(d){ await saveNote(); onClick(null, d); }
function heard(r){
  if(!r.note) return '';
  const h = R && R.heard && R.heard[r.slug];
  if(!h || busy) return '<p class="sub nh"><span class="spin"></span>Reading that…</p>';
  if(!h.length) return `<p class="sub nh">${(r.drop || []).length ? 'Dropped.' : 'Kept your note, but I couldn’t tie it to a feeling, so it isn’t steering anything.'}</p>`;
  return `<div class="nh"><span class="sub">${open ? 'I heard' : `In your note on ${esc(r.title)}, I heard`}</span><div class="fe">${h.map(x => `<button class="fc on ${x.sign < 0 ? 'n' : ''}" data-unhear="${x.id}" data-s="${esc(r.slug)}" title="That’s not what I meant" aria-label="${x.sign < 0 ? 'Less' : 'More'}: ${esc(x.label)}. Remove">${x.sign < 0 ? 'Less' : 'More'}: ${esc(x.label)} ×</button>`).join('')}</div></div>`;
}
// Naming and keeping sit at the top, beside the view switch.
function paintBar(){
  const b = $('#vl');
  if(D.pool){ if(!b.innerHTML) b.innerHTML = `<b>${esc(D.pool.title)}</b>`; return; }
  b.hidden = !started() || !R; if(b.hidden) return;
  if(!$('#name')) b.innerHTML = '<input type="text" id="name" maxlength="48" aria-label="Pool name" placeholder="Name this pool" autocomplete="off"><button class="cta" id="keep">Keep this pool</button><button class="linkish" data-restart>Start over</button>';
  if(document.activeElement !== $('#name')) $('#name').value = S.ui.name || '';
}
// While a new pool is finding its feet, --s runs from 0 to 1 and the page warms with it.
function paintViews(){ document.body.classList.toggle('seeding', !D.pool); document.body.style.setProperty('--s', Math.min(1, said() / ENOUGH)); document.querySelectorAll('#views button').forEach(b => { const on = b.dataset.go === view; b.classList.toggle('on', on); b.setAttribute('aria-pressed', on);
  if(b.dataset.go === 'seed'){ const n = ENOUGH - said(); b.disabled = !D.pool && n > 0; b.title = b.disabled ? `Say yes or no to ${n} more here first` : 'One film at a time'; } }); }
// Enough to go on: how many films you've said yes or no to, past the three you began with.
const ENOUGH = 6, said = () => S.reacts.filter(r => !r.seed && r.kind !== 'seed').length;
function goal(){
  if(D.pool) return ''; const n = said();
  return n >= ENOUGH ? '<div class="goal"><b>I’ve got a feel for it.</b><button class="cta" data-deeper>Go into detail →</button></div>'
    : `<div class="goal"><span class="warm">${n ? `${ENOUGH - n} more` : `Say yes or no to ${ENOUGH} films`}, and you can go into detail.</span></div>`;
}
async function keep(){
  if(!R) return;
  const title = $('#name').value.trim(), b = $('#keep');
  if(!title){ $('#kerr').textContent = 'Give it a name.'; return $('#name').focus(); }
  b.disabled = true; b.innerHTML = '<span class="spin"></span>Cutting your reel'; keeping = true; await flushDraft();
  const d = D.draft || {}, picks = d.picks || {};
  // "Pulls me in" and "loved it" are real verdicts. "Hated it" is too. "Not this" only means not this mood, so it isn't saved as one.
  const verdicts = S.reacts.filter(verdictOf).map(r => ({slug: r.slug, title: r.title, src: 'fast',
    ...asGrade(verdictOf(r))}));
  const notes = S.reacts.filter(r => r.note).map(({slug, title, kind, note, why, drop}) => ({slug, title, kind, note, why, drop: drop || []}));
  const r = await post(API + '/pools', {title, notes, description: R.readback.lines.join(' '), seeds: R.seeds, criteria: {...picks, themes_ignore: d.removed || [], feelings: R.beliefs}, lean: picks.popularity_lean || 0, verdicts, draft: draftId, web: {text: S.text, pulls: S.pulls, exclude: S.exclude, reacts: S.reacts}});
  if(r.error){ keeping = false; b.disabled = false; b.textContent = 'Keep this pool'; $('#kerr').textContent = r.error; return; }
  try{ sessionStorage.removeItem(PAST()); }catch(e){}
  location.href = r.url;
}
document.addEventListener('click', e => {
  const b = e.target.closest('button'); if(!b) return; const d = b.dataset;
  if(d.pull) pull(d.pull, 1); else if(d.cut) pull(d.cut, -1);
  else if('undo' in d) undo(); else if('restart' in d) restart();
  else if('deeper' in d) document.querySelector('#views [data-go=seed]').click();
  else if(d.unhear){ const r = S.reacts.find(x => x.slug === d.s); if(r){ mark(); r.drop = [...(r.drop || []), d.unhear]; think(FILL); } }
  else if('shut' in d) leave(d); else if(b.id === 'keep') keep();
  else onClick(b, d);
});
document.addEventListener('input', e => { if(e.target.id === 'fnote' && open) typing = {slug: open.slug, text: e.target.value}; if(e.target.id === 'name'){ S.ui.name = e.target.value; store(); if(R) draw(); } });
document.addEventListener('submit', e => {
  e.preventDefault(); const i = e.target.querySelector('input'), t = i.value.trim();
  if('own' in e.target.dataset){ if(!reacted()){ i.blur(); $('#msg').textContent = ''; } else if(saveNote()) render(); }
  else if(t) onSubmit(t);
});
const unreadNote = () => R && R.unread.length ? `<p class="sub">I don’t have a feeling for ${R.unread.map(w => '“' + esc(w) + '”').join(', ')}, so I left ${R.unread.length > 1 ? 'those' : 'that'} out.</p>` : '';
"""

WEB = r"""
const nodes = {}; let open = null, dd = [], st;
const cards = () => { const o = {}; web.forEach(t => t && t.films.forEach(f => o[f.slug] = f)); return o; };
function render(){
  const m = $('#app'); paintBar(); paintViews(); paintFilters(started());
  if(!started()){
    Object.keys(nodes).forEach(k => delete nodes[k]);
    // A new pool starts on the other page: its name, then three films.
    if(!D.pool){ flushDraft().then(() => location.replace(viewUrl('seed'))); return; }
    m.innerHTML = `<div class="kick">${esc(D.pool.title)}</div><h1>Where would you like to begin?</h1><p class="lede">A film you love, one you half remember, or just a feeling. There’s no wrong place to start, and we’ll follow it from there.</p>
      <div class="search" style="max-width:620px"><form class="say"><input type="text" id="q" maxlength="200" placeholder="A film, or just a feeling" aria-label="A film, or a feeling" autocomplete="off"><button class="btn2">Open it</button></form><div class="dd" id="dd" hidden></div></div>
      <div class="tiles" style="max-width:900px;margin-top:30px">${D.starters.map((f, i) => `<button class="tile" data-st="${i}">${pic(f)}<b>${esc(f.title)}</b></button>`).join('')}</div>`;
    $('#q').addEventListener('input', () => { clearTimeout(st); st = setTimeout(find, 140); }); return;
  }
  if(!R){ m.innerHTML = '<p class="sub"><span class="spin"></span>Opening it up…</p>'; return; }
  if(view === 'wall') return renderWall(m);
  if(!$('#web')){ Object.keys(nodes).forEach(k => delete nodes[k]);
    m.innerHTML = `<div id="note"></div><div class="web" id="web"><svg></svg></div><div class="wl" id="wl"></div><div id="pn"></div>`; }
  $('#note').innerHTML = vbar('<b>+</b> adds what pulls you in. Open a film to say more, or to turn it down: the noes help just as much. <b>×</b> swaps a branch for another.', '<button class="btn2" data-renew title="New branches and new films">↻ Refresh web</button>');
  draw(); panel();
}
// ---- the wall: the same matches as a grid, one click to add ----
let slots = [];
const vbar = (t, b = '') => `${unreadNote()}${view === 'web' && !busy && cutOn() && !web.some(Boolean) ? `<p class="sub">${NOFIT}</p>` : ''}<div class="vbar"><p class="sub">${t}</p>${b}</div>${goal()}${notedLine()}`;
function setView(v){ view = v; slots = []; open = null; paintViews(); try{ sessionStorage.setItem('cinescope-view', v); }catch(e){} render(); if(v === 'wall' && started()) think(KEEP); }
function fill(){
  // Only the films you acted on are swapped, so nothing moves under the cursor.
  const gone = s => S.reacts.some(r => r.slug === s) || S.exclude.includes(s), on = new Set();
  slots = slots.filter(Boolean).map(f => gone(f.slug) ? null : f); slots.forEach(f => f && on.add(f.slug));
  const next = (R.wall || []).filter(f => !gone(f.slug) && !on.has(f.slug));
  if(!R.wall) return;
  for(let i = 0; i < 24; i++) if(!slots[i]) slots[i] = next.shift() || null;
}
function renderWall(m){
  if(!$('#wall')) m.innerHTML = `<div id="note"></div>
    <div class="vbar"><div class="search"><form class="say"><input type="text" id="q" maxlength="200" placeholder="Search" aria-label="Search for a film to add" autocomplete="off"></form><div class="dd" id="dd" hidden></div></div><button class="btn2" data-fresh>↻ Show different films</button></div>
    <div class="tiles wall" id="wall"></div><div id="pn"></div>`;
  $('#q').oninput = () => { clearTimeout(st); st = setTimeout(find, 140); };
  $('#note').innerHTML = vbar('Click what pulls you in, <b>×</b> what doesn’t. The noes help just as much.');
  fill();
  const at = [...document.querySelectorAll('.wall .tmain')].indexOf(document.activeElement);   // keep your place
  $('#wall').innerHTML = slots.filter(Boolean).map(f => `<div class="tile" data-slug="${esc(f.slug)}"><button class="tmain" data-addw="${esc(f.slug)}" aria-label="Add ${esc(f.title)}">${pic(f).replace('</div>', '<i class="x" style="font-style:normal">+</i></div>')}<b>${esc(f.title)}</b><em>${esc(f.year || '')} ${esc((f.dirs || [])[0] || '')}</em><span class="why1">${esc((f.feels || []).slice(0, 2).map(x => x.label).join(' · '))}</span></button><button class="pass" data-passw="${esc(f.slug)}" title="Not this" aria-label="Not this: ${esc(f.title)}">×</button></div>`).join('') || (R.wall ? cutOn() ? `<p class="sub">${NOFIT}</p>` : '<p class="sub">That’s everything close to this. Keep the pool to search further.</p>' : '<p class="sub"><span class="spin"></span>Laying them out…</p>');
  if(at >= 0) (document.querySelectorAll('.wall .tmain')[at] || {focus(){}}).focus();
  panel();
}
function put1(f, kind){ mark(); S.ui.noted = null; S.reacts = S.reacts.filter(r => r.slug !== f.slug); S.reacts.push({slug: f.slug, title: f.title, w: KIND[kind], kind, why: [], mine: !!D.pool}); }
function fromWall(slug, kind){
  const f = slots.find(x => x && x.slug === slug); if(!f || S.reacts.some(r => r.slug === slug)) return;
  put1(f, kind); const t = document.querySelector(`.tile[data-slug="${slug}"]`); if(t) t.classList.add(kind === 'want' ? 'in' : 'out');
  think(FILL);
}
// + on a film in the web: in it goes, and the same branch offers another.
function quick(slug){ const f = cards()[slug]; if(!f || gone(slug)) return; const next = after(slug), at = document.activeElement && document.activeElement.dataset.film === slug; put1(f, 'want'); render(); if(at) focusFilm(next); think(FILL); }
function mine(slug){
  const o = origins().find(f => f.slug === slug), f = (R.reacted || {})[slug] || o && {slug, title: o.title, year: o.year, poster: '/posters/' + slug + '.jpg', synopsis: '', because: 'You started with this one'};
  if(f) show(f);
}
const tag = t => `${esc(t.label)}<button class="mini-b" data-pull="${t.id}" title="More of this" aria-label="More: ${esc(t.label)}">+</button><button class="mini-b" data-cut="${t.id}" title="Swap this branch for another" aria-label="Not: ${esc(t.label)}. Swap it for another">×</button>`;
const node = (f, more) => `<button class="fm" data-film="${esc(f.slug)}" aria-label="${esc(f.title)}">${pic(f)}${more}</button><button class="qa" data-quick="${esc(f.slug)}" tabindex="-1" aria-label="Add ${esc(f.title)}">+</button>`;
const tip = (t, y) => `<span class="tip" aria-hidden="true">${esc(t)}${y ? ` <i>${esc(y)}</i>` : ''}</span>`;
// The films (or words) this pool was started from, in the order they were picked.
function origins(){
  if(D.pool) return D.pool.films.filter(f => f.hand).sort((a, b) => a.hand - b.hand);
  return S.reacts.filter(r => r.seed || r.kind === 'seed');
}
const SHOW = 4, back = f => `<button data-mine="${esc(f.slug)}" aria-label="${esc(f.title)}: change your verdict or note">${pic({title: f.title, poster: '/posters/' + f.slug + '.jpg'})}${tip(f.title, f.year || ((R.reacted || {})[f.slug] || {}).year)}</button>`;
function centre(){
  // Just the pictures and the name; the name opens the full list.
  const o = origins(), name = D.pool ? D.pool.title : S.ui.name || 'Your pool';
  return `${o.length ? `<div class="fan">${o.slice(0, SHOW).map(back).join('')}</div>` : ''}${o.length ? `<button class="nm" data-origins title="The films this started from">${esc(name)}</button>` : `<b>${esc(name)}</b>`}`;
}
function allOrigins(){ open = null; $('#pn').innerHTML = `<div class="pan" role="dialog" aria-label="The films you started with"><span class="x"><button class="mini-b" data-shut aria-label="Close">×</button></span><h1 style="font-size:23px">You started with</h1><div class="tiles">${origins().map(f => `<button class="tile" data-mine="${esc(f.slug)}">${pic({title: f.title, poster: '/posters/' + f.slug + '.jpg'})}<b>${esc(f.title)}</b><em>${esc(f.year || '')}</em></button>`).join('')}</div></div>`; $('#pn .x button').focus(); }
function draw(){
  if(!$('#web')) return;
  const box = $('#web'), W = box.clientWidth, H = 700, cx = W / 2, cy = H / 2, T = web.map(t => t && {...t, films: t.films.filter(f => !gone(f.slug))}), live = new Set(), lines = [];
  const put = (id, cls, x, y, html, from) => {
    live.add(id); let n = nodes[id];
    if(!n){ n = nodes[id] = document.createElement('div'); n.style.left = (from || [cx])[0] + 'px'; n.style.top = (from || [0, cy])[1] + 'px'; n.className = 'nd new ' + cls; box.append(n); n.offsetWidth; }
    n.className = 'nd ' + cls; n.style.left = x + 'px'; n.style.top = y + 'px'; if(n._h !== html){ n.innerHTML = html; n._h = html; } return n;
  };
  put('_c', 'c', cx, cy, centre());
  T.forEach((t, i) => {
    if(!t) return;
    const a = -Math.PI / 2 + i * 2 * Math.PI / T.length + (T.length % 2 ? 0 : Math.PI / T.length), rx = W * .235, ry = H * .235;
    const x = cx + Math.cos(a) * rx, y = cy + Math.sin(a) * ry; put('t:' + t.id, 't' + (t.sure ? ' sure' : ''), x, y, tag(t));
    lines.push([cx, cy, x, y, .8 + Math.min(4, t.w * 2), t.sure ? .9 : .35]);
    t.films.forEach((f, j) => { const k = a + (j - (t.films.length - 1) / 2) * (Math.abs(Math.cos(a)) > .8 ? .37 : Math.min(.34, 1.9 / T.length / 1.2)), fx = cx + Math.cos(k) * (W * .455 - 6), fy = cy + Math.sin(k) * (H * .43);
      put('f:' + f.slug, 'f', fx, fy, node(f, tip(f.title, f.year)), [x, y]); lines.push([x, y, fx, fy, 1, .22]); });
  });
  Object.keys(nodes).forEach(k => { if(!live.has(k)){ const n = nodes[k]; delete nodes[k]; n.style.opacity = 0; setTimeout(() => n.remove(), 400); } });
  box.querySelector('svg').innerHTML = lines.map(l => `<line x1="${l[0]}" y1="${l[1]}" x2="${l[2]}" y2="${l[3]}" stroke-width="${l[4]}" opacity="${l[5]}"/>`).join('');
  $('#wl').innerHTML = `<div class="nd c">${centre()}</div>` + T.filter(Boolean).map(t => `<div class="tr"><div><span>${tag(t).replace('<button', '</span><span><button')}</span></div><div>${t.films.map(f => `<div class="f">${node(f, '')}</div>`).join('')}</div></div>`).join('');
}
// ---- one film, graded with the same two keys as everywhere else ----
let armed = null, shownAt = 0;
const PASS = Math.max(MISS + 1, HIT - 1);
function show(f){ open = f; armed = null; shownAt = Date.now(); if(document.activeElement) document.activeElement.blur(); panel(); }
function press(k){
  if(!open) return;
  if(!armed){ if(k === 'ArrowLeft' || k === 'ArrowRight'){ armed = k === 'ArrowLeft' ? 'L' : 'R'; panel(); } return; }
  judge(armed, LAND[armed][k], k === 'ArrowUp' || k === 'ArrowDown' ? 'strong' : 'fast');
}
// side null: not for this pool. That steers, but isn't a verdict on the film.
function judge(side, lv, src){
  const f = open, old = S.reacts.find(r => r.slug === f.slug), t = typing && typing.slug === f.slug ? typing.text.trim() : null, next = after(f.slug);
  mark();
  const r = side ? fromVerdict({slug: f.slug, title: f.title, side, lv, src, ms: Date.now() - shownAt}, old) : {slug: f.slug, title: f.title, w: KIND.no, kind: 'no', why: []};
  if(old && old.seed) r.seed = true;
  if(t !== null && t !== (r.note || '')){ r.note = t; r.drop = []; }
  r.mine = !!D.pool; typing = null;
  S.reacts = [...S.reacts.filter(x => x !== old), r]; S.ui.noted = r.note ? r.slug : null;
  open = armed = null; panel.last = null; render(); focusFilm(next); think(FILL);
}
const notedLine = () => { const r = !open && S.ui.noted && S.reacts.find(x => x.slug === S.ui.noted); return r && r.note ? heard(r) : ''; };
const VER = r => { const v = verdictOf(r); return v ? label(v.side, v.lv) : r.kind === 'seed' ? 'One of this pool’s films' : 'Not for this pool'; };
function panel(){
  if(!open){ $('#pn').innerHTML = ''; return; }
  const f = open, r = S.reacts.find(x => x.slug === f.slug), text = typing && typing.slug === f.slug ? typing.text : r && r.note || '', wasOpen = panel.last === f.slug && $('.addn') && $('.addn').open;
  $('#pn').innerHTML = `<div class="pan" role="dialog" aria-label="${esc(f.title)}" ${panel.last === f.slug ? 'style="animation:none"' : ''}><span class="x"><button class="mini-b" data-shut aria-label="Close">×</button></span><div class="film" style="animation:none">${pic(f)}<div class="hd"><h1>${esc(f.title)}</h1><p class="mt">${meta(f)}</p>${(f.countries || []).length ? `<p class="mt from">${esc(f.countries[0])}</p>` : ''}</div></div>
    <div style="margin-top:18px"><p class="bc">${esc(r ? VER(r) : f.because)}</p><p class="sy">${esc(f.synopsis)}</p>${pads(armed)}
    <details class="addn" ${wasOpen || text ? 'open' : ''}><summary>Add a note</summary><form class="say" data-own><input type="text" id="fnote" maxlength="240" value="${esc(text)}" placeholder="“too quirky, but I liked the city at night”" aria-label="A note on ${esc(f.title)}" autocomplete="off">${r ? '<button class="btn2">Save</button>' : ''}</form>${r ? heard(r) : '<p class="sub nh">Saved with your verdict.</p>'}</details>
    <div class="under">${r ? '' : '<button class="linkish" data-later>Not sure (space)</button><button class="linkish" data-no>Not for this pool</button>'}${r && (!D.pool || r.mine) ? `<button class="linkish" data-unadd="${esc(f.slug)}">Take it out</button>` : ''}</div></div></div>`;
  panel.last = f.slug;
}
// Arrow keys walk the films on screen when none is open.
const filmEls = () => [...document.querySelectorAll(view === 'wall' ? '.wall .tmain' : innerWidth > 900 ? '.nd.f .fm' : '.wl .fm')];
const order = () => web.flatMap(t => t ? t.films.filter(f => !gone(f.slug)).map(f => f.slug) : []);
const after = s => { const o = order(), i = o.indexOf(s); return o[i + 1] || o[i - 1]; };
function focusFilm(s){ const el = s && filmEls().find(x => x.dataset.film === s); if(el) el.focus({preventScroll: true}); }
function walk(d){
  if(view === 'wall'){ const e = filmEls(), i = e.indexOf(document.activeElement); if(e.length) e[i < 0 ? 0 : Math.max(0, Math.min(e.length - 1, i + d))].focus(); return; }
  const o = order(), i = o.indexOf(document.activeElement && document.activeElement.dataset.film); if(o.length) focusFilm(o[i < 0 ? 0 : (i + d + o.length) % o.length]);
}
async function find(){
  const q = $('#q'); if(!q) return; const t = q.value.trim(); if(t.length < 2){ $('#dd').hidden = true; dd = []; return; }
  const r = await (await fetch('/api/films?q=' + encodeURIComponent(t))).json().catch(() => []);
  if(!$('#q') || $('#q').value.trim() !== t) return; dd = Array.isArray(r) ? r.slice(0, 6) : [];
  $('#dd').hidden = !dd.length; $('#dd').innerHTML = dd.map((f, i) => `<button type="button" data-dd="${i}">${f.poster ? `<img src="${esc(f.poster)}" alt="">` : '<span class="ph"></span>'}<span><b>${esc(f.title)}</b> <em>${esc(f.year || '')} ${esc((f.dirs || [])[0] || '')}</em></span></button>`).join('');
}
async function begin(f){
  if(D.pool) return addKnown(f);
  mark(); S.reacts = [{slug: f.slug, title: f.title, w: 1, kind: 'loved', why: [], seed: true}]; render();
  if(!await think()) return;
  const mine = R.reacted && R.reacted[f.slug];
  if(mine && !mine.feels.length) $('#note').innerHTML = `<p class="sub">I don’t know much about how ${esc(f.title)} feels yet. Add another film, or start with a feeling.</p>`;
}
function onClick(b, d){
  if(d.quick) return quick(d.quick); if(d.addw) return fromWall(d.addw, 'want'); if(d.passw) return fromWall(d.passw, 'no');
  if(d.mine) return mine(d.mine); if('origins' in d) return allOrigins();
  if(d.unadd){ mark(); open = null; S.reacts = S.reacts.filter(r => r.slug !== d.unadd); if(!started()){ S = again(); R = null; slots = []; web = []; store(); return render(); } return think(FILL); }
  if('renew' in d) return renew();
  if('fresh' in d){ mark(); S.exclude = [...S.exclude, ...slots.filter(Boolean).map(f => f.slug)].slice(-560); slots = []; return think(FILL); }
  if(d.dd && started()) return addKnown(dd[d.dd]);
  if(d.st) begin(D.starters[d.st]); else if(d.dd) begin(dd[d.dd]);
  else if(d.film){ const f = cards()[d.film]; if(f) show(f); }
  else if(d.key) press(d.key);
  else if('later' in d) judge('L', PASS, 'pass');
  else if('no' in d) judge(null);
  else if('shut' in d){ const s = open && open.slug; open = null; store(); panel(); focusFilm(s); }
}
// Named by hand: a film to steer and search from, not a verdict on it.
function addKnown(f){
  const old = D.pool && D.pool.films.find(x => x.slug === f.slug), on = S.reacts.find(r => r.slug === f.slug);
  if(D.pool && on && on.w > 0) $('#msg').textContent = f.title + ' is already in this pool.';
  else if(old && !(on && on.mine)){ mark(); S.reacts = [...S.reacts.filter(r => r !== on), old.v ? fromVerdict({slug: f.slug, title: f.title, ...old.v}) : {slug: f.slug, title: f.title, w: KIND.seed, kind: 'seed', why: []}]; }
  else put1(f, 'seed');
  $('#q').value = ''; $('#dd').hidden = true; dd = []; think(); }
function onSubmit(t){
  const hit = dd.find(f => f.title.toLowerCase() === t.toLowerCase()); if(started()) return (hit || dd[0]) && addKnown(hit || dd[0]);
  if(hit) return begin(hit);
  mark(); S.text = t; S.ui.said = t; render(); think();
}
document.addEventListener('keydown', e => {
  const typingNow = e.target.matches('input'), arrow = e.key.startsWith('Arrow');
  if(e.repeat && !typingNow && (open || arrow)) return e.preventDefault();   // one press, one step
  if(e.key === 'Escape' && !open && $('#pn .pan')) return panel();
  if(e.key === 'Escape' && open){ if(armed){ armed = null; return panel(); } return leave({shut: ''}); }
  if(typingNow || e.metaKey || e.ctrlKey || e.altKey) return;
  if(e.key === 'z' || e.key === 'Z') return undo();
  if((e.key === 'v' || e.key === 'V') && started() && R && !open){ setView(view === 'web' ? 'wall' : 'web'); return; }
  if(!started() || !R) return;
  if(open){
    if(arrow){ e.preventDefault(); press(e.key); }
    else if(e.key === ' ' && !e.target.closest('button,summary') && !reacted()){ e.preventDefault(); judge('L', PASS, 'pass'); }
    return;
  }
  if((e.key === '+' || e.key === '=') && document.activeElement.dataset.film){ quick(document.activeElement.dataset.film); return; }
  if(arrow){ e.preventDefault(); const row = view === 'wall' && (e.key === 'ArrowUp' || e.key === 'ArrowDown') ? filmEls().filter((x, _, a) => x.getBoundingClientRect().top === a[0].getBoundingClientRect().top).length : 1; walk(e.key === 'ArrowLeft' || e.key === 'ArrowUp' ? -row : row); }
});
let rs; addEventListener('resize', () => { clearTimeout(rs); rs = setTimeout(() => { if(R && $('#web')) draw(); }, 150); });
paintViews(); render(); if(started()) think();
// A search this pool starts by itself: the same notice as on the cards.
let hunting = false, huntT = null;
const seeNew = async () => { await flushPool(); location.reload(); };
async function hunt(){
  clearTimeout(huntT); if(!D.pool) return;
  let d; try{ d = await (await fetch(API + '/reweigh', {cache: 'no-store'})).json(); }catch(e){ return; }
  const on = d.running && (d.pool === D.pool.name || d.pool === 'mix'), wait = (d.queued || []).includes(D.pool.name);
  if(on || wait){ hunting = true; notice({title: D.pool.title, text: on ? doing(d.step) : 'Waiting for another search to finish'}); huntT = setTimeout(hunt, 2000); }
  else if(hunting){ hunting = false; notice(d.error ? null : {title: D.pool.title, done: true}); }
}
hunt();
"""

def page(profile, titles, scale, starters, gem_max=0, draft=None, back="/", pool=None):
    data = json.dumps({"profile": profile, "titles": titles, "scale": scale, "gem_max": gem_max, "starters": starters, "undo": UNDO_ICON,
                       "draft": draft, "pool": pool}, ensure_ascii=False).replace("<", "\\u003c")
    return (HEAD.replace("__TITLE__", (pool["title"] + " · related web").replace("<", "&lt;") if pool else "New pool").replace("</head>", CSS + "</head>")
            + '<body><div class="hd2"><div class="top"><a class="mark" href="/">Cinescope</a>'
            + '<span class="tr-r"><a class="back" href="%s">&larr; Back</a>' % back
            + '<button class="undoi" data-undo title="Undo (Z)" aria-label="Undo" disabled>%s</button>%s</span></div>' % (UNDO_ICON, badge(profile))
            + '<div class="vrow"><div class="vl" id="vl"></div>' + viewbar.switch("web") + '<div class="err" id="kerr"></div></div><div class="gather" id="gather" role="status" hidden></div></div><button class="gchip" id="gchip" hidden></button>'
            + '<main class="lab"><div class="err" id="msg" role="alert" style="margin:0"></div><div id="app"></div></main><script>'
            + JS.replace("__VERDICT_JS__", VERDICT_JS).replace("__FILTER_JS__", viewbar.PAGE_JS).replace("__DRAFT_JS__", DRAFT_JS).replace("__DATA__", data) + WEB + "</script></body></html>")
