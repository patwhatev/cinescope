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

from intake_page import DRAFT_JS, HEAD, UNDO_ICON, view_switch

CSS = r"""<style>
main.lab{max-width:1180px;padding-top:30px}
.lab h1{font-size:clamp(28px,4.4vw,50px);max-width:20ch}
.say{display:flex;gap:10px;max-width:900px}.say input{flex:1;font-size:17px}
.row2{display:flex;flex-wrap:wrap;gap:20px;margin:16px 0 0;font-size:14px}
.film{display:grid;grid-template-columns:minmax(0,270px) minmax(0,1fr);gap:30px;animation:rise .3s var(--ease) both}
.pic{position:relative;aspect-ratio:2/3;background:var(--fill2);border:1px solid var(--line);border-radius:4px;overflow:hidden}
.pic img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.pic span{position:absolute;inset:auto 0 0;padding:12px;font:600 14px/1.2 var(--bill);text-transform:uppercase;color:var(--mute)}
.film h1{font-size:clamp(24px,3vw,38px);margin:0 0 6px;max-width:none}
.mt{color:var(--mute);margin:0 0 12px}.bc{border-left:2px solid var(--acc);padding-left:12px;margin:0 0 14px;font-weight:600}
.sy{color:#c9c5ba;margin:0 0 20px;max-width:58ch}
.acts{display:flex;flex-wrap:wrap;gap:8px}
.act{min-height:48px;padding:0 18px;background:var(--fill);border:1px solid var(--line);border-radius:4px;font:600 13px/1.2 var(--bill);letter-spacing:.09em;text-transform:uppercase;cursor:pointer;transition:border-color .15s,background .15s}
.act:hover{border-color:var(--ink)}.act.y{border-color:rgb(46 232 138/.5);color:var(--acc)}.act.y:hover{background:var(--acc-soft);border-color:var(--acc)}
.act kbd{font:400 11px var(--font);color:var(--mute);margin-left:7px;letter-spacing:0}
.q{font:600 20px/1.3 var(--font);margin:0 0 14px}
.fe{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 14px}
.fc{min-height:42px;border:1px solid var(--line);background:var(--fill);border-radius:999px;padding:6px 16px;cursor:pointer;font-size:15px;transition:all .15s}
.fc:hover{border-color:var(--ink)}.fc.on{border-color:var(--acc);background:var(--acc-soft)}.fc.on.n{border-color:#ffb27a;background:rgb(255 150 90/.1)}
.mini-b{width:30px;height:30px;flex:none;border-radius:50%;border:1px solid var(--line);background:none;cursor:pointer;color:var(--mute);font-size:15px;line-height:1;padding:0}
.mini-b:hover{color:var(--ink);border-color:var(--ink)}
.nh{margin:12px 0 0}.nh .fe{margin:6px 0 0}.nh .fc{min-height:34px;font-size:13px;padding:4px 12px}
.vbar{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:12px 20px;margin-bottom:10px}.vbar .sub{margin:0}
.tray{display:flex;gap:10px;overflow-x:auto;padding:6px 0 10px;align-items:flex-start}.tray:empty{display:none}
.tray .ti{position:relative;flex:none;width:62px}.tray .ti>button:first-child{display:block;width:100%;padding:0;border:0;background:none;cursor:pointer}.tray .pic{border-color:rgb(46 232 138/.55)}.tray .pic span{font-size:9px;padding:4px}
.tray .ti.why .pic{box-shadow:0 0 0 2px var(--acc)}.tray .rm{position:absolute;top:-5px;right:-5px;width:24px;height:24px;border-radius:50%;border:1px solid var(--line);background:#0b0b0a;color:var(--mute);cursor:pointer;line-height:1;padding:0}.tray .rm:hover{color:var(--ink);border-color:var(--ink)}
.wall .tile .why1{display:block;font-size:12px;color:var(--mute);line-height:1.35;margin-top:3px}.wall .tile.in .pic{border-color:var(--acc);box-shadow:var(--glow)}.wall .tile.in,.wall .tile.out{pointer-events:none}.wall .tile.out{opacity:.25}.wall .tile .pic .x{top:auto;bottom:8px;opacity:1;background:var(--acc);color:var(--on-acc);font-weight:700}
.wall .tile:hover .pic{border-color:var(--acc)}.nudge{border-left:2px solid var(--acc);padding-left:12px;margin:12px 0;font-weight:600}
.maybe{margin-top:16px;font-size:13px;color:var(--mute)}.maybe .fe{margin-top:8px}.maybe .fc{min-height:34px;font-size:13px;padding:4px 12px;border-style:dashed}
.reelbox{border-top:1px solid var(--line);margin-top:44px;padding-top:22px}
.rb{font:600 clamp(20px,2.6vw,28px)/1.35 var(--font);margin:0 0 4px;max-width:34ch}
.strip{display:grid;grid-template-columns:repeat(8,minmax(0,1fr));gap:12px;margin:18px 0 22px}
.strip a{text-decoration:none;font-size:12px;line-height:1.3;color:var(--mute);animation:rise .35s var(--ease) both}.strip a:hover{color:var(--ink)}.strip .pic{margin-bottom:6px}
.keepr{display:grid;grid-template-columns:minmax(0,380px) auto;gap:12px;justify-content:start}
.mid{display:flex;flex-wrap:wrap;gap:8px;justify-content:center;margin:22px 0 0}.center{text-align:center}.center h1{margin-inline:auto}
/* web */
.web{position:relative;height:700px;margin:6px 0 0}
.web svg{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}.web line{stroke:var(--acc);transition:all .6s var(--ease)}
.nd{position:absolute;transform:translate(-50%,-50%);transition:left .6s var(--ease),top .6s var(--ease),opacity .4s}
.nd.new{opacity:0}
.nd.f{width:66px;padding:0;border:0;background:none;cursor:pointer}.nd.f .pic{transition:border-color .15s,transform .15s}.nd.f:hover .pic{border-color:var(--acc);transform:scale(1.12)}.nd.f.liked .pic{border-color:var(--acc);box-shadow:var(--glow)}.nd.f .pic span{font-size:10px;padding:5px}
.nd.t{display:flex;align-items:center;gap:4px;background:#0b0b0a;border:1px solid var(--line);border-radius:999px;padding:4px 5px 4px 14px;white-space:nowrap;font-weight:600;font-size:14px;z-index:2}
.nd.t.sure{border-color:var(--acc);background:#07150e}
.nd.c{width:210px;text-align:center;z-index:2;background:radial-gradient(closest-side,var(--bg) 70%,transparent)}
.nd.c .fan{display:flex;justify-content:center}.nd.c .fan .pic{width:74px;margin:0 -12px;box-shadow:0 6px 20px #000}.nd.c b{display:block;margin-top:10px;line-height:1.25}
.pan{position:fixed;right:0;top:0;bottom:0;width:min(440px,100%);background:#0b0b0a;border-left:1px solid var(--line);z-index:20;padding:22px 24px;overflow:auto;animation:pan .25s var(--ease)}@keyframes pan{from{transform:translateX(30px);opacity:0}}
.pan .film{grid-template-columns:110px minmax(0,1fr);gap:16px}.pan .film h1{font-size:23px}.pan .x{float:right;display:flex;align-items:center;gap:8px}
.wl{display:none}
@media (max-width:900px){.strip{grid-template-columns:repeat(4,minmax(0,1fr))}
 .web{height:auto}.web svg,.web .nd{display:none}.wl{display:block}.wl .tr{border-bottom:1px solid var(--line);padding:14px 0}.wl .tr>div:first-child{display:flex;justify-content:space-between;align-items:center;font-weight:600}.wl .tr>div:last-child{display:flex;gap:10px;margin-top:10px}.wl .f{width:84px;padding:0;border:0;background:none}}
@media (max-width:640px){.film{grid-template-columns:104px minmax(0,1fr);gap:16px}.film .sy,.film .acts,.film .ask{grid-column:1/-1}.film .tx{display:contents}.film .hd{grid-column:2}.keepr{grid-template-columns:1fr}.top{flex-wrap:wrap;gap:10px;padding:14px 18px}.back{display:none}.top .vsw{order:3}.tr-r{margin-left:auto}.say{flex-wrap:wrap}.say input{flex-basis:100%}.act kbd{display:none}}
</style>"""

JS = r"""
const D = __DATA__, API = '/api/p/' + encodeURIComponent(D.profile);
const $ = s => document.querySelector(s);
const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
async function post(url, body){
  try{ return await (await fetch(url, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)})).json(); }
  catch(e){ return {error: 'The server didn’t answer. Is it still running?'}; }
}
// Everything the person has done. The server keeps none of it, so undo is a snapshot.
const blank = () => ({text: '', pulls: {}, reacts: [], exclude: [], out: [], ui: {}});
let view = 'web'; try{ view = sessionStorage.getItem('cinescope-view') || 'web'; }catch(e){}
let S = blank(), R = null, past = [], seq = 0, busy = false;
const HIT = D.hit, UP = D.up, KIND = {seed: .9, want: .6, loved: 1, no: -.6, hated: -1};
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
  S = {...blank(), text: d.text || '', pulls: w.pulls || {}, ui: w.ui || {}};
  S.ui.ask = null; if(d.title && d.named) S.ui.name = d.title;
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
let held = {}, dirty = false;
const sig = () => S.reacts.filter(r => verdictOf(r)).map(r => r.slug + JSON.stringify(verdictOf(r))).sort().join();
const wanted = r => !r.mine ? null : r.kind === 'seed' ? 'in' : verdictOf(r) ? JSON.stringify(asGrade(verdictOf(r))) : null;
function loadPool(){
  const s = D.pool.state || {}, was = Object.fromEntries((s.reacts || []).map(r => [r.slug, r])), have = new Set(D.pool.films.map(f => f.slug));
  S = {...blank(), text: s.text || '', pulls: s.pulls || {}, exclude: s.exclude || [], out: s.out || []};
  const all = D.pool.films.filter(f => !S.out.includes(f.slug)).map(f => {
    const r = was[f.slug], byHand = r && r.kind === 'seed' && r.mine;
    if(!f.v || byHand) return {why: [], ...r, slug: f.slug, title: f.title, w: KIND.seed, kind: 'seed', mine: !!byHand};
    return {...fromVerdict({slug: f.slug, title: f.title, ...f.v}, r), mine: !!(r && r.mine && agrees(r, f.v))};
  });
  const said = r => r.mine || (r.why || []).length || r.note;
  // The films it was started from always count; then the newest verdicts each way.
  const bare = all.filter(r => !said(r) && Math.abs(r.w) >= .4), hand = new Set(D.pool.films.filter(f => f.hand).map(f => f.slug)), up = bare.filter(r => r.w > 0);
  S.reacts = [...bare.filter(r => r.w < 0).slice(-20), ...up.filter(r => hand.has(r.slug)).slice(-20), ...up.filter(r => !hand.has(r.slug)).slice(-15), ...(s.reacts || []).filter(r => !have.has(r.slug) && r.kind === 'no' && !r.v), ...all.filter(said)];
  S.reacts.forEach(r => { const x = wanted(r); if(x) held[r.slug] = x; });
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
    if(a && (a === 'in' || !b || b === 'in')) r = a === 'in' ? await film(s, false) : await grade(s, {title: s, undo: true, status: null});
    if(!r.error && b) r = b === 'in' ? await film(s, true, title) : await grade(s, {title, ...JSON.parse(b)});
    if(r.error){ $('#msg').textContent = 'Not saved yet: ' + r.error; return false; }
    if(b) held[s] = b; else delete held[s];
  }
  return true;
}
const poolBody = () => {
  const told = Object.keys(S.pulls).length || S.reacts.some(r => r.note || (r.why || []).length);
  return {state: {text: S.text, pulls: S.pulls, exclude: S.exclude, out: S.out, reacts: S.reacts.filter(r => r.mine || r.note || (r.why || []).length || (r.kind === 'no' && !r.v))},
    feelings: told ? (R && R.beliefs) || undefined : null};
};
function savePool(){ if(!dirty) return; saving = saving.then(sync); clearTimeout(draftT); draftT = setTimeout(flushPool, 500); }
function flushPool(){
  clearTimeout(draftT); if(!dirty) return saving;
  return saving = saving.then(sync).then(async ok => { if(!ok) return false; const r = await post(API + '/pools/' + D.pool.name + '/web', poolBody()); if(r.error) $('#msg').textContent = 'Not saved yet: ' + r.error; return !r.error; });
}
async function recut(b){
  b.disabled = true; dirty = true;
  const r = await flushPool() === false ? {error: 'Your changes didn’t save, so nothing was recut.'} : await post(API + '/reweigh?pool=' + D.pool.name, {});
  if(r.error){ b.disabled = false; $('#kerr').textContent = r.error; return; }
  location.href = D.pool.url;
}
function draftBody(){
  const card = r => { const c = (R && R.reacted && R.reacted[r.slug]) || {}; return {slug: r.slug, title: r.title, year: c.year, dirs: c.dirs, poster: c.poster || '/posters/' + r.slug + '.jpg'}; };
  let seeds = S.reacts.filter(r => r.kind === 'seed' || r.seed);
  if(!seeds.length) seeds = S.reacts.filter(r => r.w > 0).slice(0, 3);
  const d = D.draft || {}, verdicts = {};
  S.reacts.forEach(r => { const v = r.seed ? r.v : verdictOf(r); if(v) verdicts[r.slug] = {slug: r.slug, title: r.title, src: 'fast', ...v}; });
  return {title: S.ui.name || (R && R.readback.name) || (seeds[0] ? 'Like ' + seeds[0].title : S.text.slice(0, 40)), named: !!S.ui.name, text: S.text, view: 'web',
    seeds: seeds.map(card), picks: d.picks || {}, removed: d.removed || [], stage: d.stage || (seeds.length ? 'reel' : 'pick'), verdicts,
    passed: [...S.exclude, ...S.reacts.filter(r => !verdictOf(r) && r.kind === 'no').map(r => r.slug)],
    web: {pulls: S.pulls, reacts: S.reacts, exclude: S.exclude, ui: {...S.ui, ask: null}, beliefs: (R && R.beliefs) || (d.web || {}).beliefs || {}}};
}
const undoable = () => document.querySelectorAll('[data-undo]').forEach(b => b.disabled = !past.length);
const mark = () => { dirty = true; past.push(JSON.stringify(S)); past = past.slice(-40); undoable(); };
const started = () => !!(S.text || Object.keys(S.pulls).length || S.reacts.length);
const store = () => { undoable(); saveDraft(); try{ if(D.pool) sessionStorage.setItem(PAST(), JSON.stringify({past, sig: sig()})); else if(draftId) sessionStorage.setItem(PAST(), JSON.stringify(past)); }catch(e){} };
undoable();
async function think(){
  const my = ++seq, load = loads(); busy = true; store();
  const r = await post(API + '/feel', {wall: view === 'wall', text: S.text, pulls: S.pulls, exclude: S.exclude, picks: (D.pool || D.draft || {}).picks || {},
    reacts: S.reacts.map(r => ({slug: r.slug, w: load(r), why: r.why, note: r.note, drop: r.drop}))});
  if(my !== seq) return false;
  busy = false;
  if(r.error){ $('#msg').textContent = r.error; return false; }
  $('#msg').textContent = ''; R = r; store();
  // An answer can land mid-sentence; redrawing must not take the cursor.
  const a = document.activeElement, at = a && a.id === 'fnote' ? a.selectionStart : null;
  render();
  if(at !== null && $('#fnote')){ $('#fnote').focus(); $('#fnote').setSelectionRange(at, at); }
  return true;
}
function undo(){ if(!past.length) return; dirty = true; typing = null; S = JSON.parse(past.pop()); slots = []; open = null; if(!started()){ R = null; store(); return render(); } think(); }
function restart(){ mark(); S = blank(); R = null; slots = []; open = null; store(); render(); }
function pull(id, w){ mark(); S.pulls[id] = w; think(); }
const pic = f => `<div class="pic"><span>${esc(f.title)}</span>${f.poster ? `<img src="${esc(f.poster)}" alt="" onerror="this.remove()">` : ''}</div>`;
const meta = f => { const rt = f.runtime ? (f.runtime >= 60 ? Math.floor(f.runtime / 60) + 'h ' + f.runtime % 60 + 'm' : f.runtime + 'm') : ''; return [f.year, (f.dirs || []).join(', '), rt].filter(Boolean).map(esc).join(' · '); };
// "What was it?" -- offered after every reaction, never required.
let typing = null;   // a note being written: {slug, text}
const reacted = () => S.ui.ask && S.reacts.find(x => x.slug === S.ui.ask.slug);
function saveNote(){
  const r = reacted(), t = typing; typing = null;
  if(!r || !t || t.slug !== r.slug || t.text.trim() === (r.note || '')) return null;
  mark(); r.note = t.text.trim(); r.drop = []; return think();
}
// Moving on with a note half-entered still counts it.
async function leave(d){ await saveNote(); onClick(null, d); }
function heard(r){
  if(!r.note) return '';
  const h = R && R.heard && R.heard[r.slug];
  if(!h || busy) return '<p class="sub nh"><span class="spin"></span>Reading that…</p>';
  if(!h.length) return `<p class="sub nh">${(r.drop || []).length ? 'Dropped.' : 'Kept your note, but I couldn’t tie it to a feeling, so it isn’t steering anything.'} If one of the buttons above fits, tap it.</p>`;
  return `<div class="nh"><span class="sub">I heard</span><div class="fe">${h.map(x => `<button class="fc on ${x.sign < 0 ? 'n' : ''}" data-unhear="${x.id}" title="That’s not what I meant" aria-label="${x.sign < 0 ? 'Less' : 'More'}: ${esc(x.label)}. Remove">${x.sign < 0 ? 'Less' : 'More'}: ${esc(x.label)} ×</button>`).join('')}</div></div>`;
}
function react(f, kind){
  mark(); S.reacts = S.reacts.filter(r => r.slug !== f.slug);
  S.reacts.push({slug: f.slug, title: f.title, w: KIND[kind], kind, why: [], mine: !!D.pool}); S.ui.ask = f; if(R) render(); think();
}
function acts(){ return `<div class="acts"><button class="act y" data-k="want">This pulls me in<kbd>1</kbd></button><button class="act y" data-k="loved">Seen it, loved it<kbd>2</kbd></button><button class="act" data-k="no">Not this<kbd>3</kbd></button><button class="act" data-k="hated">Seen it, hated it<kbd>4</kbd></button></div>`; }
function ask(f){
  const r = S.reacts.find(x => x.slug === f.slug); if(!r) return '';
  const no = r.w < 0;
  return `<div class="ask"><p class="q">${r.kind === 'hated' ? 'What went wrong?' : no ? 'What put you off?' : r.kind === 'loved' ? 'What stayed with you?' : 'What’s the pull?'}</p>
    <div class="fe">${(f.feels || []).map(c => `<button class="fc ${r.why.includes(c.id) ? 'on' : ''} ${no ? 'n' : ''}" data-why="${c.id}" aria-pressed="${r.why.includes(c.id)}">${esc(c.label)}</button>`).join('')}</div>
    <form class="say" data-own><input type="text" id="fnote" maxlength="240" value="${esc(typing && typing.slug === f.slug ? typing.text : r.note || '')}" placeholder="${no ? 'In your words: “too quirky, but I liked the city at night”' : 'In your words: “loved how lonely it was, not the jokes”'}" aria-label="A note on ${esc(f.title)}" autocomplete="off"><button class="btn2">${r.note ? 'Update' : 'Add note'}</button></form>${heard(r)}
    <div class="acts" style="margin-top:14px"><button class="act y" data-next>${r.why.length || r.note ? 'Next film' : 'Can’t say. Next film'}<kbd>Enter</kbd></button></div></div>`;
}
function why(id){ const r = S.reacts.find(x => x.slug === S.ui.ask.slug); mark(); r.why = r.why.includes(id) ? r.why.filter(x => x !== id) : [...r.why, id]; render(); think(); }
function maybes(){ return R.threads.maybe.length ? `<div class="maybe">Might it also be…<div class="fe">${R.threads.maybe.map(x => `<button class="fc" data-pull="${x.id}">${esc(x.label)}</button>`).join('')}</div></div>` : ''; }
function reelBox(){
  if(!R || !started() || !R.reel.length) return '';
  const L = R.readback.lines;
  return `<div class="reelbox"><div class="kick">Your reel so far</div>${L.length ? `<p class="rb">${esc(L.join(' '))}</p>` : ''}
    <div class="strip">${R.reel.slice(0, 8).map(f => `<a href="https://letterboxd.com/film/${esc(f.slug)}/" target="_blank" rel="noopener" title="${esc(f.because)}">${pic(f)}${esc(f.title)}</a>`).join('')}</div>
    ${D.pool ? `<div class="acts"><button class="act y" data-recut>Recut with this</button><button class="act" data-go="seed">Back to grading</button></div>
    <p class="sub" style="margin-top:12px">Films you add or rate here are in ${esc(D.pool.title)} already. A recut finds more like them for your reel.</p><div class="err" id="kerr"></div></div>` : `<div class="keepr"><input type="text" id="name" maxlength="48" aria-label="Pool name" placeholder="Name it, or keep mine" value="${esc(S.ui.name ?? free(R.readback.name))}"><button class="cta" id="keep">Keep this pool</button></div>
    <div class="err" id="kerr"></div><div class="row2"><button class="linkish" data-restart>Start over</button></div></div>`}`;
}
const free = t => { let n = t, i = 2; while(t && D.titles.some(x => x.toLowerCase() === n.toLowerCase())) n = t + ' ' + i++; return n; };
async function keep(){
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
  else if(d.back){ mark(); delete S.pulls[d.back]; think(); }
  else if('undo' in d) undo(); else if('restart' in d) restart();
  else if('recut' in d) recut(b);
  else if(d.why) why(d.why);
  else if(d.unhear){ const r = reacted(); if(r){ mark(); r.drop = [...(r.drop || []), d.unhear]; think(); } }
  else if('next' in d || 'shut' in d) leave(d); else if(b.id === 'keep') keep();
  else onClick(b, d);
});
document.addEventListener('input', e => { if(e.target.id === 'fnote' && S.ui.ask) typing = {slug: S.ui.ask.slug, text: e.target.value}; if(e.target.id === 'name'){ S.ui.name = e.target.value; store(); } });
document.addEventListener('submit', e => {
  e.preventDefault(); const i = e.target.querySelector('input'), t = i.value.trim();
  if('own' in e.target.dataset){ if(saveNote()) render(); }
  else if(t) onSubmit(t);
});
const unreadNote = () => R && R.unread.length ? `<p class="sub">I don’t have a feeling for ${R.unread.map(w => '“' + esc(w) + '”').join(', ')}, so I left ${R.unread.length > 1 ? 'those' : 'that'} out.</p>` : '';
"""

WEB = r"""
const nodes = {}; let open = null, dd = [], st;
const cards = () => { const o = {}; if(R) R.threads.on.forEach(t => t.films.forEach(f => o[f.slug] = f)); return o; };
function render(){
  const m = $('#app');
  if(!started()){
    Object.keys(nodes).forEach(k => delete nodes[k]);
    m.innerHTML = `<div class="kick">New pool</div><h1>What’s a film you’ve never quite shaken?</h1><p class="lede">Doesn’t have to be a favourite. I’ll open it up and we’ll find out what it was.</p>
      <div class="search" style="max-width:620px"><form class="say"><input type="text" id="q" maxlength="200" placeholder="A film, or just a feeling" aria-label="A film, or a feeling" autocomplete="off"><button class="btn2">Open it</button></form><div class="dd" id="dd" hidden></div></div>
      <div class="tiles" style="max-width:900px;margin-top:30px">${D.starters.map((f, i) => `<button class="tile" data-st="${i}">${pic(f)}<b>${esc(f.title)}</b></button>`).join('')}</div>`;
    $('#q').addEventListener('input', () => { clearTimeout(st); st = setTimeout(find, 140); }); return;
  }
  if(!R){ m.innerHTML = '<p class="sub"><span class="spin"></span>Opening it up…</p>'; return; }
  if(view === 'wall') return renderWall(m);
  if(!$('#web')){ Object.keys(nodes).forEach(k => delete nodes[k]);
    m.innerHTML = `<div id="note"></div><div class="tray" id="tray"></div><div class="web" id="web"><svg></svg></div><div class="wl" id="wl"></div><div id="may"></div><div id="rl"></div><div id="pn"></div>`; }
  $('#note').innerHTML = vbar('Tap a film to say what it is about it. <b>+</b> pulls a thread closer, <b>×</b> cuts it.'); $('#tray').innerHTML = tray();
  draw(); $('#may').innerHTML = maybes(); $('#rl').innerHTML = reelBox(); panel();
}
// ---- the wall: the same matches as a grid, one click to add ----
let slots = [];
const vbar = t => `${unreadNote()}<div class="vbar"><p class="sub">${D.pool ? `<b>${esc(D.pool.title)}</b> · ` : ''}${t}</p><div class="vsw" role="group" aria-label="View">${[['web', 'Web'], ['wall', 'Wall']].map(([k, l]) => `<button data-view="${k}" class="${view === k ? 'on' : ''}" aria-pressed="${view === k}" title="Switch view (V)">${l}</button>`).join('')}</div></div>`;
function setView(v){ view = v; slots = []; try{ sessionStorage.setItem('cinescope-view', v); }catch(e){} render(); if(v === 'wall') think(); }
const inPool = () => S.reacts.filter(r => r.w > 0);
const tray = () => (D.pool ? inPool().reverse() : inPool()).map(r => `<div class="ti ${r.why.length || r.note ? 'why' : ''}"><button data-mine="${esc(r.slug)}" title="${esc(r.title)}: say why" aria-label="${esc(r.title)}: say why">${pic({title: r.title, poster: '/posters/' + r.slug + '.jpg'})}</button><button class="rm" data-unadd="${esc(r.slug)}" title="Take it out" aria-label="Take out ${esc(r.title)}">×</button></div>`).join('');
function fill(){
  // Only the films you acted on are swapped, so nothing moves under the cursor.
  const gone = s => S.reacts.some(r => r.slug === s) || S.exclude.includes(s), on = new Set();
  slots = slots.filter(Boolean).map(f => gone(f.slug) ? null : f); slots.forEach(f => f && on.add(f.slug));
  const next = (R.wall || []).filter(f => !gone(f.slug) && !on.has(f.slug));
  if(!R.wall) return;
  for(let i = 0; i < 24; i++) if(!slots[i]) slots[i] = next.shift() || null;
}
function renderWall(m){
  if(!$('#wall')) m.innerHTML = `<div id="note"></div><div class="tray" id="tray"></div>
    <div class="search" style="max-width:520px"><form class="say"><input type="text" id="q" maxlength="200" placeholder="Add a film you know" aria-label="Add a film you know" autocomplete="off"></form><div class="dd" id="dd" hidden></div></div>
    <div id="nud"></div><div class="tiles wall" id="wall"></div><div class="mid"><button class="act" data-fresh>↻ Show different films</button></div><div id="rl"></div><div id="pn"></div>`;
  $('#q').oninput = () => { clearTimeout(st); st = setTimeout(find, 140); };
  $('#note').innerHTML = vbar('Click anything that pulls you in. <b>×</b> means not this.'); $('#tray').innerHTML = tray();
  const n = inPool().length, bare = inPool().filter(r => !r.why.length && !r.note);
  $('#nud').innerHTML = n >= 6 && bare.length === n ? `<p class="nudge">${n} in. One reason now does more than another click. <button class="linkish" data-mine="${esc(bare[bare.length - 1].slug)}">What was it about ${esc(bare[bare.length - 1].title)}?</button></p>` : '';
  fill();
  $('#wall').innerHTML = slots.filter(Boolean).map(f => `<div class="tile" data-slug="${esc(f.slug)}"><button class="tmain" data-addw="${esc(f.slug)}" aria-label="Add ${esc(f.title)}">${pic(f).replace('</div>', '<i class="x" style="font-style:normal">+</i></div>')}<b>${esc(f.title)}</b><em>${esc(f.year || '')} ${esc((f.dirs || [])[0] || '')}</em><span class="why1">${esc((f.feels || []).slice(0, 2).map(x => x.label).join(' · '))}</span></button><button class="pass" data-passw="${esc(f.slug)}" title="Not this" aria-label="Not this: ${esc(f.title)}">×</button></div>`).join('') || (R.wall ? '<p class="sub">That’s everything close to this. Keep the pool to search further.</p>' : '<p class="sub"><span class="spin"></span>Laying them out…</p>');
  $('#rl').innerHTML = reelBox(); panel();
}
function put1(f, kind){ mark(); S.reacts = S.reacts.filter(r => r.slug !== f.slug); S.reacts.push({slug: f.slug, title: f.title, w: KIND[kind], kind, why: [], mine: !!D.pool}); }
function fromWall(slug, kind){
  const f = slots.find(x => x && x.slug === slug); if(!f || S.reacts.some(r => r.slug === slug)) return;
  put1(f, kind); const t = document.querySelector(`.tile[data-slug="${slug}"]`); if(t) t.classList.add(kind === 'want' ? 'in' : 'out');
  $('#tray').innerHTML = tray(); think();
}
function mine(slug){ const f = R.reacted && R.reacted[slug]; if(f){ open = f; S.ui.ask = f; panel(); } }
const tag = t => `${esc(t.label)}<button class="mini-b" data-pull="${t.id}" title="More of this" aria-label="More: ${esc(t.label)}">+</button><button class="mini-b" data-cut="${t.id}" title="Not this" aria-label="Not: ${esc(t.label)}">×</button>`;
function draw(){
  if(!$('#web')) return;
  const box = $('#web'), W = box.clientWidth, H = 700, cx = W / 2, cy = H / 2, T = R.threads.on, live = new Set(), lines = [];
  const put = (id, cls, x, y, html, from) => {
    live.add(id); let n = nodes[id];
    if(!n){ n = nodes[id] = document.createElement(cls.startsWith('f') ? 'button' : 'div'); n.style.left = (from || [cx])[0] + 'px'; n.style.top = (from || [0, cy])[1] + 'px'; n.className = 'nd new ' + cls; box.append(n); n.offsetWidth; }
    n.className = 'nd ' + cls; n.style.left = x + 'px'; n.style.top = y + 'px'; if(n._h !== html){ n.innerHTML = html; n._h = html; } return n;
  };
  const liked = S.reacts.filter(r => r.w > 0).slice(-3);
  put('_c', 'c', cx, cy, `<div class="fan">${liked.map(r => pic({title: r.title, poster: '/posters/' + r.slug + '.jpg'})).join('')}</div><b>${esc(R.readback.name || (liked.length ? liked.map(r => r.title).join(', ') : S.ui.said || 'You'))}</b>`);
  T.forEach((t, i) => {
    const a = -Math.PI / 2 + i * 2 * Math.PI / T.length + (T.length % 2 ? 0 : Math.PI / T.length), rx = W * .235, ry = H * .235;
    const x = cx + Math.cos(a) * rx, y = cy + Math.sin(a) * ry; put('t:' + t.id, 't' + (t.sure ? ' sure' : ''), x, y, tag(t));
    lines.push([cx, cy, x, y, .8 + Math.min(4, t.w * 2), t.sure ? .9 : .35]);
    t.films.forEach((f, j) => { const k = a + (j - (t.films.length - 1) / 2) * Math.min(.34, 1.9 / T.length / 1.2), fx = cx + Math.cos(k) * (W * .455 - 6), fy = cy + Math.sin(k) * (H * .43);
      const n = put('f:' + f.slug, 'f', fx, fy, pic(f), [x, y]); n.dataset.film = f.slug; n.title = f.title; n.setAttribute('aria-label', f.title); lines.push([x, y, fx, fy, 1, .22]); });
  });
  Object.keys(nodes).forEach(k => { if(!live.has(k)){ const n = nodes[k]; delete nodes[k]; n.style.opacity = 0; setTimeout(() => n.remove(), 400); } });
  box.querySelector('svg').innerHTML = lines.map(l => `<line x1="${l[0]}" y1="${l[1]}" x2="${l[2]}" y2="${l[3]}" stroke-width="${l[4]}" opacity="${l[5]}"/>`).join('');
  $('#wl').innerHTML = T.map(t => `<div class="tr"><div><span>${tag(t).replace('<button', '</span><span><button')}</span></div><div>${t.films.map(f => `<button class="f" data-film="${esc(f.slug)}" aria-label="${esc(f.title)}">${pic(f)}</button>`).join('')}</div></div>`).join('');
}
function panel(){
  if(!open){ $('#pn').innerHTML = ''; return; }
  const f = open, r = S.reacts.find(x => x.slug === f.slug);
  $('#pn').innerHTML = `<div class="pan" role="dialog" aria-label="${esc(f.title)}" ${panel.last === f.slug ? 'style="animation:none"' : ''}><span class="x"><button class="undoi" data-undo title="Undo" aria-label="Undo" ${past.length ? '' : 'disabled'}>${D.undo}</button><button class="mini-b" data-shut aria-label="Close">×</button></span><div class="film" style="animation:none">${pic(f)}<div class="hd"><h1>${esc(f.title)}</h1><p class="mt">${meta(f)}</p></div></div>
    <div style="margin-top:18px">${r ? ask(f).replace(/Next film/g, 'Back to the web') : `<p class="bc">${esc(f.because)}</p><p class="sy">${esc(f.synopsis)}</p>${acts()}`}</div></div>`;
  panel.last = f.slug;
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
  // Ask straight away: this is the film they care about most.
  const mine = R.reacted && R.reacted[f.slug];
  if(mine && mine.feels.length){ open = mine; S.ui.ask = mine; panel(); }
  else if(mine) $('#note').innerHTML = `<p class="sub">I don’t know much about how ${esc(f.title)} feels yet. Add another film, or start with a feeling.</p>`;
}
function onClick(b, d){
  if(d.view) return d.view !== view && setView(d.view);
  if(d.addw) return fromWall(d.addw, 'want'); if(d.passw) return fromWall(d.passw, 'no');
  if(d.mine) return mine(d.mine);
  if(d.unadd){ mark(); if(D.pool && !(S.reacts.find(r => r.slug === d.unadd) || {}).mine) S.out = [...S.out, d.unadd]; S.reacts = S.reacts.filter(r => r.slug !== d.unadd); if(!started()){ S = blank(); R = null; slots = []; store(); return render(); } return think(); }
  if('fresh' in d){ mark(); S.exclude = [...S.exclude, ...slots.filter(Boolean).map(f => f.slug)].slice(-560); slots = []; return think(); }
  if(d.dd && started()) return addKnown(dd[d.dd]);
  if(d.st) begin(D.starters[d.st]); else if(d.dd) begin(dd[d.dd]);
  else if(d.film){ open = cards()[d.film] || null; S.ui.ask = null; panel(); }
  else if(d.k) react(open, d.k);
  else if('next' in d || 'shut' in d){ open = null; S.ui.ask = null; store(); panel(); }
}
// Named by hand: a film to steer and search from, not a verdict on it.
function addKnown(f){
  const old = D.pool && D.pool.films.find(x => x.slug === f.slug), on = S.reacts.find(r => r.slug === f.slug);
  if(D.pool && on && on.w > 0) $('#msg').textContent = f.title + ' is already in this pool.';
  else if(old && !(on && on.mine)){ mark(); S.out = S.out.filter(s => s !== f.slug); S.reacts = [...S.reacts.filter(r => r !== on), old.v ? fromVerdict({slug: f.slug, title: f.title, ...old.v}) : {slug: f.slug, title: f.title, w: KIND.seed, kind: 'seed', why: []}]; }
  else put1(f, 'seed');
  $('#q').value = ''; $('#dd').hidden = true; dd = []; think(); }
function onSubmit(t){
  const hit = dd.find(f => f.title.toLowerCase() === t.toLowerCase()); if(started()) return (hit || dd[0]) && addKnown(hit || dd[0]);
  if(hit) return begin(hit);
  mark(); S.text = t; S.ui.said = t; render(); think();
}
document.addEventListener('keydown', e => {
  if(e.repeat && !e.target.matches('input')) return e.preventDefault();   // one press, one step
  if(e.key === 'Escape' && open) return leave({shut: ''});
  if(e.target.matches('input') || e.metaKey || e.ctrlKey) return;
  if(e.key === 'z') return undo();
  if(e.key === 'v' && started() && R && !open) return setView(view === 'web' ? 'wall' : 'web');
  if(!open) return;
  if(!S.reacts.some(x => x.slug === open.slug) && '1234'.includes(e.key)) react(open, ['want', 'loved', 'no', 'hated'][e.key - 1]);
  else if(e.key === 'Enter' && !e.target.closest('button')) leave({next: ''});
});
let rs; addEventListener('resize', () => { clearTimeout(rs); rs = setTimeout(() => { if(R && $('#web')) draw(); }, 150); });
S.ui.ask = null; render(); if(started()) think();
"""

def page(profile, titles, hit, up, starters, draft=None, back="/", pool=None):
    data = json.dumps({"profile": profile, "titles": titles, "hit": hit, "up": up, "starters": starters, "undo": UNDO_ICON,
                       "draft": draft, "pool": pool}, ensure_ascii=False).replace("<", "\\u003c")
    return (HEAD.replace("__TITLE__", (pool["title"] + " · related web").replace("<", "&lt;") if pool else "New pool").replace("</head>", CSS + "</head>")
            + '<body><div class="top"><a class="mark" href="/">Cinescope</a>' + view_switch("web", "Grade" if pool else "Seed &amp; grade")
            + '<span class="tr-r"><a class="back" href="%s">&larr; Back</a>' % back
            + '<button class="undoi" data-undo title="Undo (Z)" aria-label="Undo" disabled>%s</button></span></div>' % UNDO_ICON
            + '<main class="lab"><div class="err" id="msg" role="alert" style="margin:0"></div><div id="app"></div></main><script>'
            + JS.replace("__DRAFT_JS__", DRAFT_JS).replace("__DATA__", data) + WEB + "</script></body></html>")
