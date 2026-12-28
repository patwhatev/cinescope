"""Three ways to start a pool without knowing what you want, to try side by side.

  call   a question to recognise yourself in, then films, then "what was it?"
  duel   two films at a time; no words at all
  web    one film (or one sentence) opened out into everything it might mean

All of them talk to moodwork.think through /api/p/<profile>/feel and finish
the same way: a read-back, a reel that has been building the whole time, and
"Keep this pool".
"""
import json

from intake_page import HEAD, UNDO_ICON

CSS = r"""<style>
main.lab{max-width:1180px;padding-top:30px}
.tabs{display:flex;gap:6px}.tabs a{font:600 12px/1 var(--bill);letter-spacing:.14em;text-transform:uppercase;text-decoration:none;color:var(--mute);padding:9px 12px;border:1px solid transparent;border-radius:999px}
.tabs a:hover{color:var(--ink)}.tabs a.on{color:var(--ink);border-color:var(--line)}
.lab h1{font-size:clamp(28px,4.4vw,50px);max-width:20ch}
.scenes{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:30px 0 18px;max-width:900px}
.scene{min-height:112px;text-align:left;background:var(--fill);border:1px solid var(--line);border-radius:4px;padding:20px 22px;font:600 21px/1.3 var(--font);cursor:pointer;transition:border-color .2s,background .2s,transform .2s;animation:rise .45s var(--ease) both}
.scene:nth-child(2){animation-delay:.06s}.scene:nth-child(3){animation-delay:.12s}.scene:nth-child(4){animation-delay:.18s}
.scene:hover{border-color:var(--acc);background:var(--acc-soft);transform:translateY(-2px)}
.say{display:flex;gap:10px;max-width:900px}.say input{flex:1;font-size:17px}
.row2{display:flex;flex-wrap:wrap;gap:20px;margin:16px 0 0;font-size:14px}
.split{display:grid;grid-template-columns:minmax(0,1fr) 290px;gap:44px;align-items:start}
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
.side h2{margin-bottom:10px}.side{position:sticky;top:20px}
.th{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:2px 8px;align-items:center;padding:8px 0;border-bottom:1px solid var(--line)}
.th b{font-weight:600}.th i{grid-column:1/-1;height:2px;background:var(--fill2);border-radius:2px;overflow:hidden}.th i::after{content:"";display:block;height:100%;width:var(--w);background:var(--acc);opacity:.45;transition:width .5s var(--ease)}
.th.sure i::after{opacity:1;box-shadow:var(--glow)}
.th span{display:flex;gap:4px}.mini-b{width:30px;height:30px;border-radius:50%;border:1px solid var(--line);background:none;cursor:pointer;color:var(--mute);font-size:15px;line-height:1}
.mini-b:hover{color:var(--ink);border-color:var(--ink)}
.nh{margin:12px 0 0}.nh .fe{margin:6px 0 0}.nh .fc{min-height:34px;font-size:13px;padding:4px 12px}
.vbar{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:12px 20px;margin-bottom:10px}.vbar .sub{margin:0}
.seg{display:inline-flex;border:1px solid var(--line);border-radius:999px;padding:3px}.seg button{border:0;background:none;border-radius:999px;padding:9px 18px;font:600 12px/1 var(--bill);letter-spacing:.14em;text-transform:uppercase;color:var(--mute);cursor:pointer}.seg button:hover{color:var(--ink)}.seg button.on{background:var(--fill2);color:var(--ink)}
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
.verdict{border:1px solid rgb(46 232 138/.5);border-radius:4px;padding:28px 30px;background:#0a0a09;animation:rise .35s var(--ease) both}
.verdict p.l{font:600 clamp(22px,3vw,32px)/1.35 var(--font);margin:12px 0 22px}
.verdict p.l button{all:unset;cursor:pointer;border-bottom:1px dashed var(--mute)}.verdict p.l button:hover{color:#ffb27a;border-color:#ffb27a}.verdict p.l button:focus-visible{outline:2px solid var(--acc)}
/* duel */
.duel{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:28px;max-width:760px;margin:22px auto 0}
.side-b{all:unset;box-sizing:border-box;cursor:pointer;display:block;animation:rise .3s var(--ease) both}
.side-b .pic{transition:border-color .15s,transform .2s,opacity .2s}.side-b:hover .pic{border-color:var(--acc);transform:translateY(-4px)}.side-b:focus-visible .pic{outline:2px solid var(--acc);outline-offset:3px}
.side-b.won .pic{border-color:var(--acc);box-shadow:var(--glow)}.side-b.lost{opacity:.3}
.side-b h3{font:700 19px/1.25 var(--font);margin:12px 0 2px}.side-b p{margin:0;color:var(--mute);font-size:14px}.side-b p.ed{color:var(--ink);margin-top:6px}
.mid{display:flex;flex-wrap:wrap;gap:8px;justify-content:center;margin:22px 0 0}.center{text-align:center}.center h1{margin-inline:auto}
.hear{min-height:26px;text-align:center;margin:18px 0 0;color:var(--acc);font-weight:600}
.dots{display:flex;gap:5px;max-width:300px;margin:0 auto}.dots i{flex:1;height:3px;border-radius:2px;background:var(--fill2)}.dots i.d{background:var(--acc)}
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
.hub{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px;margin-top:10px}
.hub a{display:flex;flex-direction:column;text-decoration:none;border:1px solid var(--line);border-radius:4px;padding:24px;background:var(--fill);transition:border-color .15s,transform .2s}.hub a:hover{border-color:var(--acc);transform:translateY(-3px)}
.hub b{font:700 24px/1.2 var(--title);margin:0 0 12px}.hub p{margin:0 0 14px;color:#c9c5ba}.hub small{color:var(--mute);font-size:13px;margin-top:auto}
@media (max-width:900px){.split{grid-template-columns:1fr}.side{position:static}.hub{grid-template-columns:1fr}.strip{grid-template-columns:repeat(4,minmax(0,1fr))}
 .web{height:auto}.web svg,.web .nd{display:none}.wl{display:block}.wl .tr{border-bottom:1px solid var(--line);padding:14px 0}.wl .tr>div:first-child{display:flex;justify-content:space-between;align-items:center;font-weight:600}.wl .tr>div:last-child{display:flex;gap:10px;margin-top:10px}.wl .f{width:84px;padding:0;border:0;background:none}}
@media (max-width:640px){.scenes{grid-template-columns:1fr}.scene{min-height:0;font-size:18px;padding:16px 18px}.film{grid-template-columns:104px minmax(0,1fr);gap:16px}.film .sy,.film .acts,.film .ask{grid-column:1/-1}.film .tx{display:contents}.film .hd{grid-column:2}.duel{gap:14px}.keepr{grid-template-columns:1fr}.top{flex-wrap:wrap;gap:10px;padding:14px 18px}.tabs a{padding:8px 9px;letter-spacing:.08em}.back{display:none}.say{flex-wrap:wrap}.say input{flex-basis:100%}.act kbd{display:none}}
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
const blank = () => ({text: '', pulls: {}, reacts: [], duels: [], exclude: [], ui: {}});
let view = 'web'; try{ view = sessionStorage.getItem('cinescope-view') || 'web'; }catch(e){}
let S = blank(), R = null, past = [], seq = 0, busy = false;
const KEY = 'cinescope-try:' + D.profile + ':' + D.way;
try{ const k = JSON.parse(sessionStorage.getItem(KEY)); if(k && k.S){ S = k.S; past = k.past || []; } }catch(e){}
const undoable = () => document.querySelectorAll('[data-undo]').forEach(b => b.disabled = !past.length);
const mark = () => { past.push(JSON.stringify(S)); past = past.slice(-40); undoable(); };
const store = () => { undoable(); try{ sessionStorage.setItem(KEY, JSON.stringify({S, past})); }catch(e){} };
undoable();
const started = () => S.text || Object.keys(S.pulls).length || S.reacts.length || S.duels.length;
async function think(){
  const my = ++seq; busy = true; store();
  const r = await post(API + '/feel', {mode: D.mode, wall: D.mode === 'web' && view === 'wall', text: S.text, pulls: S.pulls, exclude: S.exclude,
    duels: S.duels, reacts: S.reacts.map(({slug, w, why, note, drop}) => ({slug, w, why, note, drop}))});
  if(my !== seq) return false;
  busy = false;
  if(r.error){ $('#msg').textContent = r.error; return false; }
  $('#msg').textContent = ''; R = r;
  // An answer can land mid-sentence; redrawing must not take the cursor.
  const a = document.activeElement, at = a && a.id === 'fnote' ? a.selectionStart : null;
  render();
  if(at !== null && $('#fnote')){ $('#fnote').focus(); $('#fnote').setSelectionRange(at, at); }
  return true;
}
function undo(){ if(!past.length) return; typing = null; S = JSON.parse(past.pop()); if(D.mode === 'web'){ slots = []; open = null; } if(!started()) { R = null; store(); render(); if(D.mode !== 'duel') return; } think(); }
function restart(){ mark(); S = blank(); R = null; store(); render(); if(D.mode === 'duel') think(); }
function pull(id, w){ mark(); S.pulls[id] = w; think(); }
const pic = f => `<div class="pic"><span>${esc(f.title)}</span>${f.poster ? `<img src="${esc(f.poster)}" alt="" onerror="this.remove()">` : ''}</div>`;
const meta = f => { const rt = f.runtime ? (f.runtime >= 60 ? Math.floor(f.runtime / 60) + 'h ' + f.runtime % 60 + 'm' : f.runtime + 'm') : ''; return [f.year, (f.dirs || []).join(', '), rt].filter(Boolean).map(esc).join(' · '); };
// "What was it?" -- offered after every reaction, never required.
const KIND = {seed: .9, want: .6, loved: 1, no: -.6, hated: -1};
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
  S.reacts.push({slug: f.slug, title: f.title, w: KIND[kind], kind, why: []}); S.ui.ask = f; if(R) render(); think();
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
function threadList(){
  const t = R.threads, max = Math.max(1, ...t.on.map(x => x.w));
  return `<h2>What I’m hearing</h2>${t.on.map(x => `<div class="th ${x.sure ? 'sure' : ''}"><b>${esc(x.label)}</b><span><button class="mini-b" data-pull="${x.id}" title="More of this" aria-label="More: ${esc(x.label)}">+</button><button class="mini-b" data-cut="${x.id}" title="Not this" aria-label="Not: ${esc(x.label)}">×</button></span><i style="--w:${Math.round(100 * x.w / max)}%"></i></div>`).join('') || '<p class="sub">Nothing yet.</p>'}
    ${maybes()}${t.cut.length ? `<div class="maybe">Cut<div class="fe">${t.cut.map(x => `<button class="fc" data-back="${x.id}" title="Put it back">${esc(x.label)} ↺</button>`).join('')}</div></div>` : ''}`;
}
function maybes(){ return R.threads.maybe.length ? `<div class="maybe">Might it also be…<div class="fe">${R.threads.maybe.map(x => `<button class="fc" data-pull="${x.id}">${esc(x.label)}</button>`).join('')}</div></div>` : ''; }
function reelBox(){
  if(!R || !started() || !R.reel.length) return '';
  const L = R.readback.lines;
  return `<div class="reelbox"><div class="kick">Your reel so far</div>${L.length ? `<p class="rb">${esc(L.join(' '))}</p>` : ''}
    <div class="strip">${R.reel.slice(0, 8).map(f => `<a href="https://letterboxd.com/film/${esc(f.slug)}/" target="_blank" rel="noopener" title="${esc(f.because)}">${pic(f)}${esc(f.title)}</a>`).join('')}</div>
    <div class="keepr"><input type="text" id="name" maxlength="48" aria-label="Pool name" placeholder="Name it, or keep mine" value="${esc(S.ui.name ?? free(R.readback.name))}"><button class="cta" id="keep">Keep this pool</button></div>
    <div class="err" id="kerr"></div><div class="row2"><button class="linkish" data-restart>Start over</button></div></div>`;
}
const free = t => { let n = t, i = 2; while(t && D.titles.some(x => x.toLowerCase() === n.toLowerCase())) n = t + ' ' + i++; return n; };
function verdictCard(more){
  const L = R.readback.lines, ids = R.readback.ids;
  if(!L.length) return `<div class="verdict"><div class="kick">Honestly?</div><p class="l">You’re pulling in a few directions. A few more and I’ll have it.</p><div class="acts"><button class="act y" data-more>${more}</button></div></div>`;
  return `<div class="verdict"><div class="kick">I think you’re after</div><p class="l">${L.map((l, i) => ids[i] ? `<button data-cut="${ids[i]}" title="Not this">${esc(l)}</button>` : esc(l)).join(' ')}</p>
    <div class="acts"><button class="act y" data-yes>That’s it</button><button class="act" data-more>${more}</button></div><p class="sub" style="margin-top:14px">Something off? Tap the part that’s wrong and I’ll drop it.</p></div>`;
}
async function keep(){
  const title = $('#name').value.trim(), b = $('#keep');
  if(!title){ $('#kerr').textContent = 'Give it a name.'; return $('#name').focus(); }
  b.disabled = true; b.innerHTML = '<span class="spin"></span>Cutting your reel';
  // "Pulls me in" and "loved it" are real verdicts. "Hated it" is too. "Not this" only means not this mood, so it isn't saved as one.
  const verdicts = S.reacts.filter(r => r.kind !== 'seed' && (r.w > 0 || r.kind === 'hated')).map(r => ({slug: r.slug, title: r.title, src: 'fast',
    ...(r.kind === 'hated' ? {status: 'seen', rating: 1, interest: null, never: false} : r.kind === 'loved' ? {status: 'seen', rating: D.up, interest: null, never: false} : {status: 'unseen', interest: D.hit, rating: null, never: false})}));
  const notes = S.reacts.filter(r => r.note).map(({slug, title, kind, note, why, drop}) => ({slug, title, kind, note, why, drop: drop || []}));
  const r = await post(API + '/pools', {title, notes, description: R.readback.lines.join(' '), seeds: R.seeds, criteria: {feelings: R.beliefs}, lean: 0, verdicts});
  if(r.error){ b.disabled = false; b.textContent = 'Keep this pool'; $('#kerr').textContent = r.error; return; }
  sessionStorage.removeItem(KEY); location.href = r.url;
}
document.addEventListener('click', e => {
  const b = e.target.closest('button'); if(!b) return; const d = b.dataset;
  if(d.pull) pull(d.pull, 1); else if(d.cut) pull(d.cut, -1);
  else if(d.back){ mark(); delete S.pulls[d.back]; think(); }
  else if('undo' in d) undo(); else if('restart' in d) restart();
  else if(d.why) why(d.why);
  else if(d.unhear){ const r = reacted(); if(r){ mark(); r.drop = [...(r.drop || []), d.unhear]; think(); } }
  else if('next' in d || 'shut' in d) leave(d); else if(b.id === 'keep') keep();
  else if('yes' in d){ S.ui.checked = S.reacts.length; S.ui.done = true; render(); $('#name').focus(); $('#name').scrollIntoView({block: 'center', behavior: 'smooth'}); }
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

CALL = r"""
let deck = S.ui.deck || 0;
const cur = () => S.ui.ask || (R && R.deal && R.deal[0]);
const due = () => S.reacts.length >= 5 && S.reacts.length - (S.ui.checked || 0) >= 5 && !S.ui.ask;
function render(){
  const m = $('#app');
  if(!started()){
    const four = Array.from({length: 4}, (_, i) => (deck * 4 + i) % D.scenes.length);
    m.innerHTML = `<div class="kick">New pool</div><h1>The day’s not ready to end. What are you hoping finds you?</h1>
      <div class="scenes">${four.map(i => `<button class="scene" data-scene="${i}">${esc(D.scenes[i][0])}</button>`).join('')}</div>
      <form class="say"><input type="text" maxlength="200" placeholder="Or say it badly. “lonely, but funny”" aria-label="Say it in your own words" autocomplete="off"><button class="btn2">Find it</button></form>
      <div class="row2"><button class="linkish" data-deck>None of these. Ask me again</button><a class="linkish" href="/p/${esc(D.profile)}/try/web">It’s a bit like a film I know</a></div>`;
    return;
  }
  if(!R){ m.innerHTML = '<p class="sub"><span class="spin"></span>Listening…</p>'; return; }
  const f = cur(), r = f && S.reacts.find(x => x.slug === f.slug), key = f && f.slug;
  const old = m.dataset.f; m.dataset.f = key || '';
  let left;
  if(due()) left = verdictCard('Not quite. Show me more');
  else if(!f) left = '<p class="sub">That’s everything close to this. Keep the pool to search further.</p>';
  else left = `<div class="film" ${old === key ? 'style="animation:none"' : ''}>${pic(f)}<div class="tx"><div class="hd">${S.ui.scene && !S.reacts.length ? `<p class="sub">“${esc(S.ui.scene)}”</p>` : ''}<h1>${esc(f.title)}</h1><p class="mt">${meta(f)}</p>${r ? '' : `<p class="bc">${esc(f.because)}</p>`}</div>
      ${r ? ask(f) : `<p class="sy">${esc(f.synopsis)}</p>${acts()}`}</div></div>`;
  m.innerHTML = `<div class="split"><div>${unreadNote()}${left}</div><aside class="side">${threadList()}</aside></div>${reelBox()}`;
  (R.deal || []).slice(1, 3).forEach(x => { if(x.poster) new Image().src = x.poster; });
}
function onClick(b, d){
  if(d.scene){ mark(); const s = D.scenes[d.scene]; S.pulls = {...s[1]}; S.ui.scene = s[0]; render(); think(); }
  else if('deck' in d){ deck++; S.ui.deck = deck; render(); }
  else if(d.k) react(cur(), d.k);
  else if('next' in d){ S.ui.ask = null; store(); render(); scrollTo({top: 0}); }
  else if('more' in d){ S.ui.checked = S.reacts.length; store(); render(); }
}
function onSubmit(t){ mark(); S.text = t; render(); think(); }
document.addEventListener('keydown', e => {
  if(e.repeat && !e.target.matches('input')) return e.preventDefault();   // one press, one step
  if(e.target.matches('input') || e.metaKey || e.ctrlKey || e.altKey) return;
  const f = started() && !due() && cur(); if(!f) return;
  const asked = S.reacts.some(x => x.slug === f.slug);
  if(!asked && '1234'.includes(e.key)) react(f, ['want', 'loved', 'no', 'hated'][e.key - 1]);
  else if(asked && e.key === 'Enter' && !e.target.closest('button')){ e.preventDefault(); leave({next: ''}); }
  else if(e.key === 'z') undo();
});
render(); if(started()) think();
"""

DUEL = r"""
const goal = () => S.ui.goal || 8;
function render(){
  const m = $('#app'), n = S.duels.length;
  if(!R){ m.innerHTML = '<p class="sub center"><span class="spin"></span>Picking two films…</p>'; return; }
  const top = R.threads.on.slice(0, 2).map(x => x.label.toLowerCase());
  const hear = !n ? 'Don’t think about it. Seen it or not, go with the pull.' : top.length ? 'I’m hearing: ' + top.join(', ') : 'Too early to call.';
  const dots = `<div class="dots" role="img" aria-label="${n} of ${goal()}">${Array.from({length: goal()}, (_, i) => `<i class="${i < n ? 'd' : ''}"></i>`).join('')}</div>`;
  if(n >= goal() || !R.pair){
    m.innerHTML = `${dots}<div class="split" style="margin-top:30px"><div>${verdictCard('Four more rounds')}</div><aside class="side">${threadList()}</aside></div>${reelBox()}`; return;
  }
  m.innerHTML = `${dots}<div class="center"><h1 style="margin-top:22px">${n ? 'And now?' : 'Which one’s calling?'}</h1></div>
    <div class="duel">${R.pair.map((f, i) => `<button class="side-b" data-side="${i}">${pic(f)}<h3>${esc(f.title)}</h3><p>${meta(f)}</p><p class="ed">${f.edge.map(esc).join(' · ')}</p></button>`).join('')}</div>
    <div class="mid"><button class="act" data-ans="both">Both<kbd>↑</kbd></button><button class="act" data-ans="neither">Neither<kbd>↓</kbd></button></div>
    <p class="hear" aria-live="polite">${esc(hear)}</p>${n >= 2 ? reelBox() : ''}`;
}
function answer(ans, side){
  if(busy || !R || !R.pair || S.duels.length >= goal()) return;
  const [a, b] = R.pair.map(f => f.slug); mark();
  S.duels.push(side === 1 ? [b, a, ans] : [a, b, ans]);
  if(ans === 'win') document.querySelectorAll('.side-b').forEach((x, i) => x.classList.add(i === side ? 'won' : 'lost'));
  think();
}
function onClick(b, d){
  if(d.side) answer('win', +d.side); else if(d.ans) answer(d.ans, 0);
  else if('more' in d){ mark(); S.ui.goal = S.duels.length + 4; store(); render(); scrollTo({top: 0}); }
}
function onSubmit(){}
document.addEventListener('keydown', e => {
  if(e.repeat && !e.target.matches('input')) return e.preventDefault();   // one press, one step
  if(e.target.matches('input') || e.metaKey || e.ctrlKey || e.altKey) return;
  const k = {ArrowLeft: ['win', 0], ArrowRight: ['win', 1], ArrowUp: ['both', 0], ArrowDown: ['neither', 0]}[e.key];
  if(k && R && R.pair && S.duels.length < goal()){ e.preventDefault(); answer(...k); } else if(e.key === 'z') undo();
});
render(); think();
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
const vbar = t => `${unreadNote()}<div class="vbar"><p class="sub">${t}</p><div class="seg" role="group" aria-label="View">${[['web', 'Web'], ['wall', 'Wall']].map(([k, l]) => `<button data-view="${k}" class="${view === k ? 'on' : ''}" aria-pressed="${view === k}" title="Switch view (V)">${l}</button>`).join('')}</div></div>`;
function setView(v){ view = v; slots = []; try{ sessionStorage.setItem('cinescope-view', v); }catch(e){} render(); if(v === 'wall') think(); }
const inPool = () => S.reacts.filter(r => r.w > 0);
const tray = () => inPool().map(r => `<div class="ti ${r.why.length || r.note ? 'why' : ''}"><button data-mine="${esc(r.slug)}" title="${esc(r.title)}: say why" aria-label="${esc(r.title)}: say why">${pic({title: r.title, poster: '/posters/' + r.slug + '.jpg'})}</button><button class="rm" data-unadd="${esc(r.slug)}" title="Take it out" aria-label="Take out ${esc(r.title)}">×</button></div>`).join('');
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
function put1(f, kind){ mark(); S.reacts = S.reacts.filter(r => r.slug !== f.slug); S.reacts.push({slug: f.slug, title: f.title, w: KIND[kind], kind, why: []}); }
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
  mark(); S.reacts = [{slug: f.slug, title: f.title, w: 1, kind: 'loved', why: []}]; render();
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
  if(d.unadd){ mark(); S.reacts = S.reacts.filter(r => r.slug !== d.unadd); if(!started()){ S = blank(); R = null; slots = []; store(); return render(); } return think(); }
  if('fresh' in d){ mark(); S.exclude = [...S.exclude, ...slots.filter(Boolean).map(f => f.slug)].slice(-560); slots = []; return think(); }
  if(d.dd && started()) return addKnown(dd[d.dd]);
  if(d.st) begin(D.starters[d.st]); else if(d.dd) begin(dd[d.dd]);
  else if(d.film){ open = cards()[d.film] || null; S.ui.ask = null; panel(); }
  else if(d.k) react(open, d.k);
  else if('next' in d || 'shut' in d){ open = null; S.ui.ask = null; store(); panel(); }
}
// Named by hand: a film to steer and search from, not a verdict on it.
function addKnown(f){ put1(f, 'seed'); $('#q').value = ''; $('#dd').hidden = true; dd = []; think(); }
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

WAYS = [("call", "The Call", "A question, not a form. Pick the moment that sounds like you, then tell each film what it did to you.",
         "Best when you know the mood but not the word for it."),
        ("duel", "This or That", "Two films. Which one\u2019s calling? Eight taps, no typing, and it works out what your choices have in common.",
         "Fastest. Best when you can\u2019t explain it at all."),
        ("web", "The Web", "Start from one film you\u2019ve never shaken. Watch it open into everything it might mean, and pull the threads that are true.",
         "Most to explore. Best when one film is stuck in your head.")]
SCRIPT = {"call": CALL, "duel": DUEL, "web": WEB}


def _top(profile, on):
    tabs = "".join('<a href="/p/%s/try/%s"%s>%s</a>' % (profile, k, ' class="on" aria-current="page"' if k == on else "", t)
                   for k, t, _, _ in WAYS)
    return ('<div class="top"><a class="mark" href="/">Cinescope</a><nav class="tabs">%s</nav>'
            '<span class="tr-r"><a class="back" href="/p/%s/try">All three</a>'
            '<button class="undoi" data-undo title="Undo (Z)" aria-label="Undo" disabled>%s</button></span></div>' % (tabs, profile, UNDO_ICON))


def hub(profile):
    cards = "".join('<a href="/p/%s/try/%s"><b>%s</b><p>%s</p><small>%s</small></a>' % (profile, k, t, d, s)
                    for k, t, d, s in WAYS)
    return (HEAD.replace("__TITLE__", "Start a pool").replace("</head>", CSS + "</head>")
            + '<body><div class="top"><a class="mark" href="/">Cinescope</a><a class="back" href="/p/%s/pools">Pools</a></div>'
              '<main class="lab"><div class="kick">New pool</div><h1>Three ways in</h1>'
              '<p class="lede">You don\u2019t need to know what you want. Each of these works it out with you.</p>'
              '<div class="hub">%s</div><p class="row2"><a class="linkish" href="/p/%s/new">Or name three films, the old way</a></p>'
              '</main></body></html>' % (profile, cards, profile))


def way(profile, which, titles, hit, up, scenes, starters):
    data = json.dumps({"profile": profile, "way": which, "undo": UNDO_ICON, "mode": {"call": "deal"}.get(which, which), "titles": titles,
                       "hit": hit, "up": up, "scenes": scenes, "starters": starters}, ensure_ascii=False).replace("<", "\\u003c")
    name = next(t for k, t, _, _ in WAYS if k == which)
    return (HEAD.replace("__TITLE__", name).replace("</head>", CSS + "</head>") + "<body>" + _top(profile, which)
            + '<main class="lab"><div class="err" id="msg" role="alert" style="margin:0"></div><div id="app"></div></main><script>'
            + JS.replace("__DATA__", data) + SCRIPT[which] + "</script></body></html>")
