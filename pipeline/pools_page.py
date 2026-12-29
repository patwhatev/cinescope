"""HTML for /p/<profile>/pools: every pool as a card. Data and changes go
through /api/p/<profile>/pools (see poolops.py)."""
import html

import common
from intake_page import HEAD, _data
from profile_page import badge

CSS = """
main.wide{max-width:1120px}
.ph1{display:flex;justify-content:space-between;align-items:end;gap:18px;flex-wrap:wrap;margin-bottom:26px}
.ph1 h1{margin-bottom:0}
.sorts{display:flex;gap:8px;flex-wrap:wrap;align-items:center;font-size:13px;color:var(--mute)}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:16px}
.pc{border:1px solid var(--line);border-radius:4px;background:#0a0a09;display:flex;flex-direction:column;position:relative}
.pc:hover{border-color:#3a3936}
.pc.drag{opacity:.4}
.pc.over{border-color:var(--acc);box-shadow:var(--glow)}
.pc .art{display:grid;grid-template-columns:repeat(4,1fr);gap:2px;text-decoration:none;border-radius:3px 3px 0 0;overflow:hidden;background:var(--fill2)}
.pc .art i{aspect-ratio:2/3;background:var(--fill2) center/cover}
.pc .bd{padding:14px 16px 12px;display:grid;gap:8px;flex:1;align-content:start}
.pc h3{margin:0;font:700 19px/1.2 var(--bill);letter-spacing:.05em;overflow-wrap:anywhere}
.pc h3 a{text-decoration:none}
.pc h3 a::after{content:"";position:absolute;inset:0;z-index:0}
.pc .ds{margin:0;color:var(--mute);font-size:14px;overflow-wrap:anywhere}
.pc .st{display:flex;gap:18px;margin-top:4px;font-size:12px;color:var(--mute)}
.pc .st b{display:block;font:600 18px/1.2 var(--bill);color:var(--ink)}
.pc .ft{display:flex;gap:4px;padding:6px 8px;border-top:1px solid var(--line);position:relative;z-index:1;flex-wrap:wrap}
.pc .ft button,.pc .ft a{background:none;border:0;border-radius:3px;min-height:34px;padding:6px 9px;cursor:pointer;color:var(--mute);font-size:13px;text-decoration:none;display:inline-flex;align-items:center}
.pc .ft button:hover,.pc .ft a:hover{background:var(--fill2);color:var(--ink)}
.pc .ft .danger:hover{color:#ff8a7a}
.pc .ft .grip{margin-left:auto}
.pc .badge{font:600 11px var(--bill);letter-spacing:.14em;text-transform:uppercase;color:var(--acc)}
.pc form{display:grid;gap:8px;position:relative;z-index:1}
.pc form div{display:flex;gap:8px}
.pc.new{border-style:dashed;min-height:220px;display:grid;place-items:center;text-align:center;text-decoration:none;padding:24px;background:none}
.pc.new:hover{border-color:var(--acc)}
.pc.new b{display:block;font:700 19px/1.3 var(--bill);letter-spacing:.05em}
.pc.new i{font-style:normal;font-size:34px;line-height:1;color:var(--acc);display:block;margin-bottom:10px}
.pc.new span{color:var(--mute);font-size:14px}
.grp{margin:38px 0 14px}
.arch .art{filter:grayscale(1) brightness(.6)}
.confirm{position:relative;z-index:1;font-size:14px;display:grid;gap:10px}
.confirm div{display:flex;gap:8px;flex-wrap:wrap}
.btn2.bad{border-color:#8a5a4f;color:#ff8a7a}
</style>"""

PAGE = HEAD.replace("</style>", CSS, 1) + r"""<body>
<div class="top"><a class="mark" href="/">Cinescope</a><span class="tr-r"><a class="back" href="/p/__P__/">&larr; Back to grading</a>__ME__</span></div>
<main class="wide">
  <div class="ph1"><div><div class="kick">__WHO__</div><h1>Pools</h1></div>
    <div class="sorts" id="sorts"></div></div>
  <div class="err" id="err" aria-live="polite"></div>
  <div id="body"></div>
</main>
<script>
const D = __DATA__;
const $ = s => document.querySelector(s);
const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const P = '/p/' + encodeURIComponent(D.profile), API = '/api' + P;
const S = {pools: null, drafts: [], edit: null, del: null, sort: 'mine', run: null};
try{ S.sort = localStorage.getItem('cinescope-poolsort') || 'mine'; }catch(e){}
const SORTS = [['mine', 'My order'], ['recent', 'Recently searched'], ['todo', 'Most to grade'], ['hits', 'Hit rate']];
const BY = {recent: p => p.cut_at || 0, todo: p => p.to_grade, hits: p => p.hit_rate == null ? -1 : p.hit_rate};

async function call(path, body){
  try{
    const r = await fetch(API + path, body === undefined ? {cache: 'no-store'} : {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
    const d = await r.json(); $('#err').textContent = d.error || ''; return d;
  }catch(e){ $('#err').textContent = 'The server didn’t answer. Is serve.sh running?'; return {error: 1}; }
}
async function load(){ const d = await call('/pools'); if(!d.error){ S.pools = d.pools; S.drafts = d.drafts; draw(); } }
const ago = ts => { if(!ts) return 'never'; const d = Math.floor((Date.now() - ts) / 864e5); return d < 1 ? 'today' : d === 1 ? 'yesterday' : d < 60 ? d + ' days ago' : Math.round(d / 30) + ' months ago'; };
const art = ps => `${[0,1,2,3].map(i => `<i${ps[i] ? ` style="background-image:url('${esc(encodeURI(ps[i]).replace(/'/g, '%27'))}')"` : ''}></i>`).join('')}`;
const busy = p => S.run && ((S.run.running && (S.run.pool === p.name || S.run.pool === 'mix')) || (S.run.queued || []).includes(p.name));

function card(p, i, n){
  const url = `${P}/${encodeURIComponent(p.name)}/`, mine = S.sort === 'mine' && !p.archived;
  let bd;
  if(S.edit === p.name) bd = `<form data-n="${esc(p.name)}"><input type="text" name="title" value="${esc(p.title)}" maxlength="48" aria-label="Name"><input type="text" name="description" value="${esc(p.description)}" maxlength="200" placeholder="What is it for?" aria-label="Description"><div><button class="btn2">Save</button><button type="button" class="btn2" data-a="cancel">Cancel</button></div></form>`;
  else if(S.del === p.name) bd = `<div class="confirm"><b>Delete ${esc(p.title)}?</b><span>Its reel and settings go. Your ${p.verdicts} verdict${p.verdicts === 1 ? '' : 's'} stay and move to your other pools.</span><div><button class="btn2 bad" data-a="reallydel" data-n="${esc(p.name)}">Delete</button><button class="btn2" data-a="cancel">Keep it</button></div></div>`;
  else bd = `<h3><a href="${url}">${esc(p.title)}</a></h3>${busy(p) ? '<span class="badge"><span class="spin"></span>Finding new films</span>' : ''}
    ${p.description ? `<p class="ds">${esc(p.description)}</p>` : ''}
    <div class="st"><span><b>${p.to_grade}</b>to grade</span><span><b>${p.verdicts}</b>verdicts</span><span title="Share of the films you’ve seen here that you liked"><b>${p.hit_rate == null ? '–' : p.hit_rate + '%'}</b>hit rate</span><span><b>${p.seeds}</b>seeds</span></div>
    <span class="sub" style="margin:0">Last searched ${ago(p.cut_at)}</span>`;
  const f = p.archived
    ? `<button data-a="restore" data-n="${esc(p.name)}">Bring back</button><button class="danger" data-a="del" data-n="${esc(p.name)}">Delete</button>`
    : `<button data-a="edit" data-n="${esc(p.name)}">Rename</button><button data-a="archive" data-n="${esc(p.name)}">Archive</button><button class="danger" data-a="del" data-n="${esc(p.name)}">Delete</button>`
      + (mine && n > 1 ? `<span class="grip"><button data-a="left" data-n="${esc(p.name)}" aria-label="Move ${esc(p.title)} earlier" ${i ? '' : 'disabled'}>←</button><button data-a="right" data-n="${esc(p.name)}" aria-label="Move ${esc(p.title)} later" ${i < n - 1 ? '' : 'disabled'}>→</button></span>` : '');
  return `<div class="pc ${p.archived ? 'arch' : ''}" data-card="${esc(p.name)}" ${mine && S.edit !== p.name ? 'draggable="true"' : ''}><a class="art" href="${url}" tabindex="-1" aria-hidden="true">${art(p.posters)}</a><div class="bd">${bd}</div><div class="ft">${f}</div></div>`;
}
function draw(){
  const live = S.pools.filter(p => !p.archived), gone = S.pools.filter(p => p.archived);
  if(BY[S.sort]) live.sort((a, b) => BY[S.sort](b) - BY[S.sort](a));
  $('#sorts').innerHTML = live.length > 1 ? SORTS.map(([k, l]) => `<button class="chip ${S.sort === k ? 'on' : ''}" data-sort="${k}">${l}</button>`).join('') : '';
  $('#body').innerHTML = `<div class="cards">${live.map((p, i) => card(p, i, live.length)).join('')}
    <a class="pc new" href="${P}/new"><div><i>+</i><b>New pool</b><span>Pick three films, see matches right away</span></div></a></div>`
    + (S.drafts.length ? `<h2 class="grp">Unfinished</h2><div class="cards">${S.drafts.map(d => `<div class="pc"><a class="art" href="${P}/new?draft=${esc(d.id)}${d.view === 'web' ? '&view=web' : ''}" tabindex="-1" aria-hidden="true">${art(d.posters)}</a><div class="bd"><h3><a href="${P}/new?draft=${esc(d.id)}${d.view === 'web' ? '&view=web' : ''}">${esc(d.title)}</a></h3><p class="ds">${d.films} film${d.films === 1 ? '' : 's'} picked · ${d.graded} graded</p></div><div class="ft"><a href="${P}/new?draft=${esc(d.id)}${d.view === 'web' ? '&view=web' : ''}">Resume</a><button class="danger" data-a="discard" data-n="${esc(d.id)}">Discard</button></div></div>`).join('')}</div>` : '')
    + (gone.length ? `<h2 class="grp">Archived <small>Out of the mix and recuts. Verdicts still count.</small></h2><div class="cards">${gone.map(p => card(p, 0, 1)).join('')}</div>` : '');
}
async function move(names){
  S.pools.sort((a, b) => (names.indexOf(a.name) + 1 || 999) - (names.indexOf(b.name) + 1 || 999));
  draw(); await call('/pool-order', {order: S.pools.map(p => p.name)});
}
const liveNames = () => S.pools.filter(p => !p.archived).map(p => p.name);
document.addEventListener('click', async e => {
  const s = e.target.closest('[data-sort]');
  if(s){ S.sort = s.dataset.sort; try{ localStorage.setItem('cinescope-poolsort', S.sort); }catch(x){} return draw(); }
  const b = e.target.closest('[data-a]'); if(!b) return;
  const n = b.dataset.n, path = '/pools/' + encodeURIComponent(n || '');
  switch(b.dataset.a){
    case 'edit': S.edit = n; S.del = null; draw(); $('form [name=title]').select(); return;
    case 'del': S.del = n; S.edit = null; draw(); return;
    case 'cancel': S.edit = S.del = null; draw(); return;
    case 'left': case 'right': { const o = liveNames(), i = o.indexOf(n), j = i + (b.dataset.a === 'left' ? -1 : 1); [o[i], o[j]] = [o[j], o[i]]; await move(o); document.querySelector(`[data-card="${CSS.escape(n)}"] [data-a="${b.dataset.a}"]`)?.focus(); return; }
    case 'archive': await call(path, {archived: true}); break;
    case 'restore': await call(path, {archived: false}); break;
    case 'reallydel': b.disabled = true; S.del = null; if((await call(path + '/delete', {})).error) return draw(); break;
    case 'discard': await call('/drafts/' + n + '/delete', {}); break;
    default: return;
  }
  load();
});
document.addEventListener('submit', async e => {
  e.preventDefault(); const f = e.target;
  const r = await call('/pools/' + encodeURIComponent(f.dataset.n), {title: f.title.value, description: f.description.value});
  if(!r.error){ S.edit = null; load(); }
});
let dragging = null;
document.addEventListener('dragstart', e => { const c = e.target.closest?.('[data-card]'); if(!c || !c.draggable) return; dragging = c.dataset.card; c.classList.add('drag'); e.dataTransfer.effectAllowed = 'move'; e.dataTransfer.setData('text/plain', dragging); });
document.addEventListener('dragover', e => { const c = e.target.closest?.('[data-card][draggable]'); document.querySelectorAll('.over').forEach(x => x.classList.remove('over')); if(dragging && c){ e.preventDefault(); if(c.dataset.card !== dragging) c.classList.add('over'); } });
document.addEventListener('drop', e => { const c = e.target.closest?.('[data-card][draggable]'); if(!dragging || !c) return; e.preventDefault(); const o = liveNames(), to = o.indexOf(c.dataset.card); o.splice(o.indexOf(dragging), 1); o.splice(to, 0, dragging); move(o); });
document.addEventListener('dragend', () => { dragging = null; document.querySelectorAll('.drag,.over').forEach(x => x.classList.remove('drag', 'over')); });
let watchT;
async function watch(now){
  clearTimeout(watchT);
  const was = S.run && S.run.running;
  try{ S.run = await (await fetch(API + '/reweigh', {cache: 'no-store'})).json(); }catch(e){}
  if(S.pools && !S.edit && !S.del && (now || was || (S.run && S.run.running))) load();
  watchT = setTimeout(watch, S.run && S.run.running ? 5000 : 20000);
}
load(); watch();
</script>
</body>
</html>
"""


def page(profile):
    return (PAGE.replace("__TITLE__", "Pools").replace("__ME__", badge(profile))
            .replace("__WHO__", html.escape(common.profile_title(profile))).replace("__P__", html.escape(profile))
            .replace("__DATA__", _data({"profile": profile})))
