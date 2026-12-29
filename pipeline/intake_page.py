"""HTML for adding a profile (/new), starting a pool (/p/<profile>/new) and the
"building your reel" screen for a pool that has no reel yet. Same studio
tokens as the grading page (build_ui.py) so moving between them is seamless.
"""
import json

import viewbar

# A circular arrow hooking left. Undo sits top right on every page.
UNDO_ICON = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/></svg>')

# The two-key grading grammar, for both views. Needs D.scale and esc().
VERDICT_JS = r"""const HIT = D.scale.hit_min, MISS = D.scale.miss_max, DIS = D.scale.dislike_max, UP = Math.min(5, HIT + 1);
const LAND = {
  L: {ArrowLeft: MISS, ArrowRight: HIT, ArrowUp: UP, ArrowDown: 'nv'},
  R: {ArrowLeft: DIS, ArrowRight: HIT, ArrowUp: UP, ArrowDown: 1}};
const cap1 = t => { t = String(t || '').split(' -- ')[0]; return t.charAt(0).toUpperCase() + t.slice(1); };
const label = (side, lv) => side === 'R' ? cap1(D.scale.rating_tips[lv])
  : lv === 'nv' ? 'Never' : lv === HIT ? 'Maybe' : lv === MISS ? 'Not for me' : lv === Math.max(MISS + 1, HIT - 1) ? 'Not sure' : lv === HIT + 1 ? 'Watchlist' : cap1(D.scale.interest_tips[lv]);
const isPos = lv => lv !== 'nv' && lv >= HIT;
// The two-key pad: have you seen it, then what do you make of it.
function pads(first){
  if(!first) return `<div class="pads"><button class="pl" data-key="ArrowLeft">Haven’t seen<small>←</small></button><span class="pm">Seen it?</span><button data-key="ArrowRight">Seen it<small>→</small></button></div>`;
  const L = LAND[first], b = (cls, k, a) => `<button class="${cls} ${isPos(L[k]) ? 'pos' : ''}" data-key="${k}">${esc(label(first, L[k]))}<small>${a}</small></button>`;
  return `<div class="pads">${b('pu', 'ArrowUp', '↑')}${b('pl', 'ArrowLeft', '←')}<span class="pm">${first === 'L' ? 'Haven’t seen' : 'Seen it'}</span>${b('', 'ArrowRight', '→')}${b('pd', 'ArrowDown', '↓')}</div>`;
}"""

# An unfinished pool, saved as you go. Both views of /new use this; each page
# supplies draftBody(), and reads the other's work back when it loads.
DRAFT_JS = r"""let draftId = null, draftT, saving = Promise.resolve(), keeping = false, unsaved = false;
const bare = b => !b.named && !b.seeds.length && !b.text && !Object.keys(b.verdicts).length && !(b.web && ((b.web.reacts || []).length || Object.keys(b.web.pulls || {}).length));
const viewUrl = v => D.pool ? D.pool.url + (v === 'seed' ? '' : 'web') : '/p/' + encodeURIComponent(D.profile) + '/new' + ((v === 'seed' ? '' : '?view=web') + (draftId ? '&draft=' + draftId : '')).replace(/^&/, '?');
function saveDraft(){
  if(D.pool) return savePool();   // a kept pool has no draft: see web_page.py
  if(keeping) return;
  if(!draftId){
    const b = draftBody(); if(bare(b)) return;
    draftId = Array.from(crypto.getRandomValues(new Uint8Array(6)), x => x.toString(16).padStart(2, '0')).join('');
    history.replaceState(null, '', viewUrl(b.view));
  }
  unsaved = true; clearTimeout(draftT); draftT = setTimeout(saveNow, 500);
}
function saveNow(){
  clearTimeout(draftT); const b = draftBody(); unsaved = false;
  return saving = saving.then(() => post(API + '/drafts/' + draftId + (bare(b) ? '/delete' : ''), b))
    .then(r => { if(r && r.down && !keeping){ unsaved = true; clearTimeout(draftT); draftT = setTimeout(saveNow, 4000); } });   // keep trying until it's back
}
// Closing the page inside the half second before a save: send it on the way out.
addEventListener('pagehide', () => { if(D.pool || keeping || !unsaved) return; const b = draftBody(); if(!bare(b)) navigator.sendBeacon(API + '/drafts/' + draftId, JSON.stringify(b)); });
async function flushDraft(){ if(D.pool) return flushPool(); clearTimeout(draftT); if(!draftId) return; if(keeping) return saving; await saveNow(); }
// Switching view: save first, then the other page picks the draft up.
document.addEventListener('click', async e => {
  const b = e.target.closest('[data-go]'); if(!b || b.classList.contains('on')) return;
  e.stopPropagation(); const v = b.dataset.go;
  if(v !== 'seed'){ try{ sessionStorage.setItem('cinescope-view', v); }catch(e){} if(typeof setView === 'function') return setView(v); }
  if(await flushDraft() === false) return; location.href = viewUrl(v);
});"""


# A new pool is named before anything else, so it starts with an intention.
# The page calls namer(el, then); D.titles are the names already taken.
NAME_JS = r"""function namer(el, then){
  el.innerHTML = `<div class="kick">New pool</div><h1>Name your pool</h1><p class="lede">A mood, an occasion, a person, a feeling you’re after. You can change it any time.</p>
    <form class="namer" id="namer"><input type="text" id="first" maxlength="48" placeholder="Rainy Sunday, or films to argue about" aria-label="Name this pool" autocomplete="off" spellcheck="false"><button class="cta" disabled>Continue &rarr;</button></form><div class="err" id="ferr" role="alert"></div>`;
  const i = el.querySelector('#first'), b = el.querySelector('.cta'), dup = () => D.titles.some(x => x.toLowerCase() === i.value.trim().toLowerCase());
  i.oninput = () => { b.disabled = !i.value.trim() || dup(); el.querySelector('#ferr').textContent = dup() ? 'There’s already a pool with that name.' : ''; };
  el.querySelector('#namer').onsubmit = e => { e.preventDefault(); e.stopPropagation(); if(!b.disabled) then(i.value.trim()); };
  i.focus({preventScroll: true});
}"""


HEAD = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__ · Cinescope</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo:wght@400;500;600;700&family=Cinzel:wght@600;700;900&family=Oswald:wght@400;500;600;700&display=swap">
<style>
:root{
  --bg:#050505; --ink:#f3f0e8; --mute:#8b877e; --line:#232220; --fill:#0f0f0e; --fill2:#1d1c1a;
  --acc:#2ee88a; --on-acc:#02130a; --acc-soft:rgb(46 232 138/.12); --glow:0 0 18px rgb(46 232 138/.45);
  --chrome:linear-gradient(180deg,#ffffff 0%,#e4e7eb 34%,#8d949e 49%,#2b2f35 51%,#aab1ba 66%,#f2f4f6 100%);
  --font:Archivo,system-ui,-apple-system,"Segoe UI",sans-serif;
  --title:Cinzel,"Trajan Pro",Georgia,serif;
  --bill:Oswald,"Arial Narrow",Impact,sans-serif;
  --ease:cubic-bezier(.2,.7,0,1);
  color-scheme:dark;
}
@view-transition{navigation:auto}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 var(--font);-webkit-font-smoothing:antialiased}
a{color:inherit}
button,input,textarea{font:inherit;color:inherit}
:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
.top{display:flex;align-items:center;justify-content:space-between;padding:18px 28px;border-bottom:1px solid var(--line)}
.mark{font:700 13px/1 var(--bill);letter-spacing:.32em;text-transform:uppercase;text-decoration:none}
.mark{transition:color .15s}.mark:hover{color:var(--acc)}.mark:active{opacity:.7}
.vsw[hidden]{display:none!important}
.back{font-size:13px;color:var(--mute);text-decoration:none}
.back:hover{color:var(--ink)}
__VIEW_CSS__/* Same header heights as the grading page, so the view switch never moves. */
.hd2{position:sticky;top:0;z-index:15;background:color-mix(in srgb,var(--bg) 92%,transparent);backdrop-filter:blur(12px);border-bottom:1px solid var(--line)}
.hd2 .top{height:56px;padding:0 max(16px,3vw);border:0}
.vrow{display:flex;flex-wrap:wrap;align-items:center;gap:0 14px;min-height:43px;padding:0 max(16px,3vw)}.vrow{position:relative}.vrow .flt,.vrow .flt[hidden]+.vsw{margin-left:auto}
.vl{flex:1;display:flex;align-items:center;gap:10px}.vl[hidden]{display:none}.vl b{font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.vl .sub{margin:0;white-space:nowrap}
.vl input[type=text]{flex:0 1 300px;height:32px;padding:0 12px}.vl .cta{flex:none;height:32px;padding:0 16px;font-size:12px;letter-spacing:.12em}.vl .linkish{flex:none}
.vrow .err{flex-basis:100%;margin:0 0 8px}.vrow .err:empty{display:none}
.me{flex:none;width:36px;height:36px;display:grid;place-items:center;overflow:hidden;border:1px solid var(--line);border-radius:50%;font:500 15px/1 var(--bill);text-decoration:none}.me:hover{border-color:var(--acc)}.me img{width:100%;height:100%;object-fit:cover;display:block}
.tr-r{margin-left:0;display:flex;align-items:center;gap:16px}
.undoi{flex:none;width:36px;height:36px;display:grid;place-items:center;padding:0;background:none;border:1px solid var(--line);border-radius:50%;color:var(--ink);cursor:pointer;transition:border-color .15s,color .15s,opacity .15s}
.undoi svg{width:17px;height:17px;transition:transform .25s}
.undoi:hover:not(:disabled){border-color:var(--acc);color:var(--acc)}.undoi:hover:not(:disabled) svg{transform:rotate(-40deg)}
.undoi:disabled{opacity:.3;cursor:default}
.undoi[hidden]{display:none}
main{max-width:860px;margin:0 auto;padding:44px 28px 120px}
.kick{font:600 11px/1 var(--bill);letter-spacing:.3em;text-transform:uppercase;color:var(--acc)}
h1{font:900 clamp(34px,6vw,58px)/1.02 var(--title);margin:14px 0 10px;letter-spacing:.01em;
  background:var(--chrome);-webkit-background-clip:text;background-clip:text;color:transparent}
.lede{color:var(--mute);max-width:600px;margin:0 0 34px}
section{border-top:1px solid var(--line);padding:26px 0 30px;animation:rise .4s var(--ease) both}
section[hidden]{display:none}
@keyframes rise{from{opacity:0;transform:translateY(8px)}}
h2{display:flex;gap:14px;align-items:baseline;font:600 13px/1 var(--bill);letter-spacing:.22em;text-transform:uppercase;margin:0 0 14px}
h2 i{font-style:normal;color:var(--acc)}
h2 small{font:400 13px/1.3 var(--font);letter-spacing:0;text-transform:none;color:var(--mute)}
textarea,input[type=text],input[type=number]{width:100%;background:var(--fill);border:1px solid var(--line);border-radius:4px;padding:12px 14px;outline:0;transition:border-color .15s}
textarea:focus,input:focus{border-color:var(--acc)}
textarea{font-size:22px;line-height:1.35;min-height:104px;resize:vertical}
.ex{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}
.chip{border:1px solid var(--line);background:var(--fill);border-radius:999px;padding:6px 12px;font-size:13px;cursor:pointer;color:var(--mute);transition:all .15s}
.chip:hover{color:var(--ink);border-color:#3a3936}
.chip.on{background:var(--acc-soft);border-color:var(--acc);color:var(--ink)}
.chip.no{border-color:#5b5853;color:var(--ink);text-decoration:line-through;text-decoration-color:var(--mute)}
.chip em{font-style:normal;color:var(--mute);font-size:11px;margin-left:6px}
.search{position:relative}
.dd{position:absolute;left:0;right:0;top:calc(100% + 4px);background:#0b0b0a;border:1px solid var(--line);border-radius:4px;z-index:5;max-height:360px;overflow:auto;box-shadow:0 18px 40px rgb(0 0 0/.6)}
.dd button{display:flex;gap:12px;align-items:center;width:100%;text-align:left;background:none;border:0;padding:8px 12px;cursor:pointer}
.dd button.hl,.dd button:hover{background:var(--fill2)}
.dd img,.dd .ph{width:30px;height:45px;object-fit:cover;border-radius:2px;background:var(--fill2);flex:none}
.dd b{font-weight:600}.dd em{font-style:normal;color:var(--mute);font-size:13px}
.dd .look{color:var(--acc)}
.dd .look-ic{display:grid;place-items:center;color:var(--acc);font-size:16px}
.dd .hd{padding:10px 12px 4px;font:600 11px var(--bill);letter-spacing:.2em;text-transform:uppercase;color:var(--mute);border-top:1px solid var(--line)}
.dd .info{padding:9px 12px;font-size:13px;color:var(--mute)}
.dd .info.err{color:#ffb27a}
.dd .tag{margin-left:auto;font-size:11px;color:var(--acc);border:1px solid var(--acc);border-radius:999px;padding:1px 8px}
.qmsg{min-height:20px;margin-top:8px;font-size:13px;color:#ffb27a}
.qmsg.ok{color:var(--acc)}
.tile.flash .pic{animation:flash 1.2s var(--ease)}
@keyframes flash{0%,40%{border-color:var(--acc);box-shadow:0 0 0 2px var(--acc),var(--glow)}100%{box-shadow:none}}
.tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(112px,1fr));gap:14px;margin-top:16px}
.tile{position:relative;text-align:left;background:none;border:0;padding:0;cursor:pointer}
.tile .pic{aspect-ratio:2/3;border-radius:3px;overflow:hidden;background:var(--fill2);border:1px solid var(--line);position:relative}
.tile img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;display:block}
.tile .pic .pt{position:absolute;inset:auto 0 0;padding:10px;font:600 12px/1.2 var(--bill);text-transform:uppercase;letter-spacing:.04em;color:var(--mute)}
.tile b{display:block;font-size:13px;font-weight:600;margin-top:7px;line-height:1.25}
.tile em{display:block;font-style:normal;font-size:12px;color:var(--mute);line-height:1.3}
.tile .pic .x{position:absolute;top:auto;bottom:8px;right:8px;z-index:1;width:26px;height:26px;border-radius:50%;background:rgb(0 0 0/.75);display:grid;place-items:center;font-size:15px;opacity:0;transition:opacity .15s}
.tile:hover .x,.tile:focus-visible .x,.tile .tmain:focus-visible .x{opacity:1}
.tile:not(.add) .pic .x{top:6px;bottom:auto}
.tile.add .pic .x{opacity:1;background:var(--acc);color:var(--on-acc);font-weight:700}
.tile.add:hover .pic{border-color:var(--acc)}
.empty{color:var(--mute);font-size:14px;border:1px dashed var(--line);border-radius:4px;padding:18px;margin-top:14px}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:18px 26px}
@media (max-width:640px){.grid2{grid-template-columns:1fr}h2{flex-wrap:wrap;row-gap:8px}h2 small{flex-basis:100%}textarea{font-size:19px}}
label.f{display:block;font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:var(--mute);margin-bottom:7px}
.row{display:flex;gap:8px;align-items:center}
.row input{width:110px}
.seg{display:inline-flex;border:1px solid var(--line);border-radius:4px;overflow:hidden}
.seg button{background:var(--fill);border:0;padding:9px 14px;font-size:13px;cursor:pointer;color:var(--mute)}
.seg button+button{border-left:1px solid var(--line)}
.seg button.on{background:var(--acc-soft);color:var(--ink);box-shadow:inset 0 -2px 0 var(--acc)}
.why{font-size:12px;color:var(--acc);margin-top:6px;min-height:16px}
.why.m{color:var(--mute)}
.sub{color:var(--mute);font-size:13px;margin:0 0 6px}
.go{display:flex;flex-wrap:wrap;gap:16px;align-items:center;justify-content:space-between;margin-top:10px}
.cta{background:var(--acc);color:var(--on-acc);border:0;border-radius:4px;padding:14px 22px;font:700 14px/1 var(--bill);letter-spacing:.16em;text-transform:uppercase;cursor:pointer;box-shadow:var(--glow);transition:transform .15s,opacity .15s}
.cta:hover{transform:translateY(-1px)}
.cta:disabled{opacity:.35;cursor:not-allowed;box-shadow:none;transform:none}
.sum{color:var(--mute);font-size:14px}
.err{color:#ff8a7a;font-size:14px;margin-top:10px;min-height:20px}
.spin{display:inline-block;width:12px;height:12px;border:2px solid var(--line);border-top-color:var(--acc);border-radius:50%;animation:sp .7s linear infinite;vertical-align:-1px;margin-right:6px}
@keyframes sp{to{transform:rotate(1turn)}}
.opt{display:block;width:100%;text-align:left;background:var(--fill);border:1px solid var(--line);border-radius:4px;padding:14px 16px;cursor:pointer;margin-bottom:10px}
.opt.on{border-color:var(--acc);background:var(--acc-soft)}
.opt b{display:block}.opt em{font-style:normal;color:var(--mute);font-size:13px}
/* building screen */
.steps{list-style:none;padding:0;margin:26px 0;display:grid;gap:8px}
.steps li{display:flex;gap:12px;align-items:center;color:var(--mute);font:500 14px/1.2 var(--bill);letter-spacing:.12em;text-transform:uppercase}
.steps li::before{content:"";width:10px;height:10px;border-radius:50%;border:1px solid var(--line)}
.steps li.done{color:var(--ink)}.steps li.done::before{background:var(--acc);border-color:var(--acc)}
.steps li.now{color:var(--ink)}.steps li.now::before{border-color:var(--acc);box-shadow:var(--glow);animation:pulse 1s ease-in-out infinite alternate}
@keyframes pulse{to{background:var(--acc)}}
pre.log{background:var(--fill);border:1px solid var(--line);border-radius:4px;padding:12px 14px;font:12px/1.5 ui-monospace,Menlo,monospace;color:var(--mute);white-space:pre-wrap;max-height:240px;overflow:auto}
.picks{display:grid;gap:10px;margin-top:22px;padding-top:18px;border-top:1px dashed var(--line)}
.prow{display:grid;grid-template-columns:70px minmax(0,1fr);gap:6px 12px;align-items:center}
.prow .ex{margin-top:0}
.prow .pl{font:600 11px var(--bill);letter-spacing:.2em;text-transform:uppercase;color:var(--mute)}
.prow .pw{grid-column:2;font-size:12px;color:var(--acc);margin-top:-2px}
.trow{display:grid;grid-template-columns:150px minmax(0,1fr);gap:8px 14px;align-items:start;margin-bottom:12px}
.trow .tl{font:600 11px/32px var(--bill);letter-spacing:.2em;text-transform:uppercase;color:var(--mute)}
.trow .ex{margin-top:0}
.tok{display:inline-flex;align-items:center;gap:8px;border:1px solid var(--acc);background:var(--acc-soft);border-radius:999px;padding:5px 6px 5px 12px;font-size:13px;cursor:pointer;color:var(--ink);transition:all .15s}
.tok i{font-style:normal;width:20px;height:20px;border-radius:50%;display:grid;place-items:center;font-size:14px;line-height:1;background:rgb(255 255 255/.08);color:var(--mute);transition:all .15s}
.tok:hover i{background:var(--ink);color:var(--bg)}
.tok:hover{border-color:var(--ink)}
.tok.neg{border-color:#8a5a4f;background:rgb(255 120 90/.08)}
.tok.neg b{font:600 10px var(--bill);letter-spacing:.16em;text-transform:uppercase;color:#ffb27a}
.tok.ghost{border-color:var(--line);background:none;color:var(--mute);padding:4px 12px 4px 6px}
.tok.ghost i{background:none;color:var(--acc)}
.tok.ghost:hover{color:var(--ink);border-color:var(--acc)}
.removed{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:2px 0 8px;font-size:12px;color:var(--mute)}
.removed>span{font:600 11px var(--bill);letter-spacing:.2em;text-transform:uppercase;margin-right:4px}
.linkish{background:none;border:0;padding:0;color:var(--acc);cursor:pointer;font-size:13px;text-decoration:underline;text-underline-offset:3px}
.fhead{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-top:26px}
.fhead .sub{margin:0}
.btn2{background:var(--fill);border:1px solid var(--line);color:var(--ink);border-radius:4px;padding:8px 14px;font:600 12px var(--bill);letter-spacing:.14em;text-transform:uppercase;cursor:pointer;transition:all .15s;white-space:nowrap}
.btn2:hover:not(:disabled){border-color:var(--acc);color:var(--acc)}
.btn2:disabled{opacity:.35;cursor:default}
.tile .tmain{display:block;width:100%;text-align:left;background:none;border:0;padding:0;cursor:pointer;color:inherit}
.tile .pass{position:absolute;top:6px;right:6px;z-index:2;width:26px;height:26px;border-radius:50%;border:0;background:rgb(0 0 0/.72);color:var(--ink);font-size:15px;line-height:1;cursor:pointer;opacity:.85;transition:opacity .15s}
.tile:hover .pass,.tile .pass:focus-visible{opacity:1}
.tile .pass:hover{background:var(--ink);color:var(--bg)}
@media (max-width:640px){.trow,.prow{grid-template-columns:1fr}.prow .pw{grid-column:1}.trow .tl{line-height:1.4}}
/* ---- start a pool: pick, grade a mini-reel, keep ---- */
main.wide{max-width:1040px}
.slots{display:grid;grid-template-columns:repeat(auto-fill,minmax(104px,1fr));gap:14px;margin:18px 0 0;max-width:620px}
.slot{aspect-ratio:2/3;border:1px dashed #35332f;border-radius:3px;display:grid;place-items:center;font:600 22px var(--bill);color:#4a4844}
.wallhead{display:flex;justify-content:space-between;align-items:center;gap:12px;margin:0 0 4px}
.wallhead h2{margin:0;line-height:1.4}.wallhead .btn2{flex:none}
.bar{position:sticky;bottom:0;z-index:4;display:flex;gap:16px;align-items:center;justify-content:space-between;padding:16px 0;margin-top:26px;background:linear-gradient(transparent,var(--bg) 26%)}
details.mood{border-top:1px solid var(--line);padding:18px 0}
details.mood summary{cursor:pointer;font:600 13px/1.4 var(--bill);letter-spacing:.22em;text-transform:uppercase}
details.mood summary small{font:400 13px/1.3 var(--font);letter-spacing:0;text-transform:none;color:var(--mute);margin-left:10px}
details.mood[open] summary{margin-bottom:14px}
#tuned{margin-top:20px}
.mini{display:grid;grid-template-columns:minmax(0,300px) minmax(0,1fr);gap:34px;align-items:start;margin-top:8px}
.mini .big{aspect-ratio:2/3;border-radius:4px;overflow:hidden;background:var(--fill2);position:relative;border:1px solid var(--line)}
.mini .big img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.mini .big span{position:absolute;inset:auto 0 0;padding:16px;font:600 20px/1.2 var(--bill);text-transform:uppercase;color:var(--mute)}
.mini.in{animation:rise .3s var(--ease) both}
.namer{display:flex;gap:10px;max-width:620px}.namer input{flex:1;font-size:17px}
.ttl{--fs:clamp(26px,4vw,42px);display:flex;justify-content:space-between;gap:20px;margin:10px 0 6px}.ttl>span{flex:none;display:grid;align-items:center;height:calc(var(--fs)*1.02)}
.mini h1{font-size:var(--fs);margin:0}
.mini .from{font-size:13px;margin-top:-8px}
.mini .mt{color:var(--mute);margin:0 0 12px}
.mini .cast{color:var(--ink)}
.mini .wy{display:inline-block;border-left:2px solid var(--acc);padding:2px 0 2px 12px;margin:0 0 14px;font-weight:600}
.mini .sy{margin:0 0 20px;color:#c9c5ba;max-width:58ch}
.pads{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;max-width:460px}
.pads button{min-height:56px;background:var(--fill);border:1px solid var(--line);border-radius:4px;cursor:pointer;padding:8px;font:600 13px/1.2 var(--bill);letter-spacing:.08em;text-transform:uppercase}
.pads button small{display:block;font:400 12px var(--font);letter-spacing:0;color:var(--mute);text-transform:none}
.pads button:hover{border-color:var(--ink)}
.pads .pos{border-color:rgb(46 232 138/.5);color:var(--acc)}
.pads .pos:hover{background:var(--acc-soft);border-color:var(--acc)}
.pads .pu{grid-column:2}.pads .pl{grid-column:1}.pads .pm{display:grid;place-items:center;text-align:center;font-size:12px;color:var(--mute)}.pads .pd{grid-column:2}
.under{display:flex;gap:18px;margin-top:14px;font-size:13px;color:var(--mute);flex-wrap:wrap}
.wait{padding:60px 0;text-align:center;color:var(--mute)}
@media (max-width:900px){#keeph{display:none}}
@media (max-width:640px){.vl{order:2;flex-basis:100%;padding:8px 0}.vl input[type=text]{flex:1}.back{display:none}.mini{grid-template-columns:110px minmax(0,1fr);gap:16px}.mini .sy,.mini .pads,.mini .under{grid-column:1/-1}.mini .side{display:contents}.mini .txt{grid-column:2}.bar{flex-wrap:wrap}main{padding:30px 18px 80px}}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
</style>
</head>
""".replace("__VIEW_CSS__", viewbar.CSS)

NEW_PROFILE = HEAD + r"""<body>
<div class="top"><a class="mark" href="/">Cinescope</a></div>
<main>
  <div class="kick">New profile</div>
  <h1>Who’s grading?</h1>
  <p class="lede">Each person gets their own profile: their verdicts, their pools, their star scale. Nothing leaves this machine.</p>
  <section>
    <label class="f" for="pname">Profile name</label>
    <input type="text" id="pname" placeholder="alex" autocomplete="off" spellcheck="false" maxlength="40">
    <div style="height:18px"></div>
    <label class="f">How do they use stars?</label>
    <div id="scales"></div>
    <div class="go"><span class="sum">Next: pick a few films.</span><button class="cta" id="pgo" disabled>Continue &rarr;</button></div>
    <div class="err" id="perr"></div>
  </section>
</main>
<script>
const D = __DATA__;
const $ = s => document.querySelector(s);
const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
async function post(url, body){
  try{
    const res = await fetch(url, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
    return await res.json();
  }catch(e){ return {down: true, error: 'The server didn’t answer. Is serve.sh running?'}; }
}
const slugify = s => s.toLowerCase().normalize('NFKD').replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 40);
let scale = D.scales[0].name;
$('#scales').innerHTML = D.scales.map((s, i) => `<button class="opt ${i === 0 ? 'on' : ''}" data-scale="${esc(s.name)}"><b>${esc(s.name)}</b><em>${esc(s.description)}</em></button>`).join('');
document.addEventListener('click', e => {
  const b = e.target.closest('[data-scale]'); if(!b) return;
  scale = b.dataset.scale; document.querySelectorAll('[data-scale]').forEach(x => x.classList.toggle('on', x === b));
});
$('#pname').addEventListener('input', () => { $('#pgo').disabled = !slugify($('#pname').value); $('#perr').textContent = ''; });
$('#pname').addEventListener('keydown', e => { if(e.key === 'Enter' && !$('#pgo').disabled) $('#pgo').click(); });
$('#pgo').addEventListener('click', async () => {
  const r = await post('/api/profiles', {name: slugify($('#pname').value), scale});
  if(r.error) return $('#perr').textContent = r.error;
  location.href = r.url;
});
$('#pname').focus();
</script>
</body>
</html>
"""

START = HEAD + r"""<body>
<div class="hd2"><div class="top"><a class="mark" href="/">Cinescope</a><span class="tr-r"><a class="back" id="back" href="/">&larr; Back</a>__ME__</span></div>
<div class="vrow"><div class="vl" id="keep" hidden><input type="text" id="name" maxlength="48" autocomplete="off" spellcheck="false" aria-label="Pool name" placeholder="Name this pool"><button class="cta" id="go">Keep this pool</button><span class="sub" id="keeph"></span></div>__SWITCH__<div class="err" id="err"></div></div></div>
<main class="wide">
  <div id="name1" hidden></div>
  <div id="pick" hidden>
    <div class="kick" id="kick"></div>
    <h1>Where would you like to begin?</h1>
    <p class="lede">Pick three films: ones you love, one you half remember, anything with the right feeling. There’s no wrong place to start.</p>
    <div class="search">
      <input type="text" id="q" placeholder="Search" autocomplete="off" spellcheck="false" aria-label="Search a film title">
      <div class="dd" id="dd" hidden></div>
    </div>
    <div class="qmsg" id="qmsg" aria-live="polite"></div>
    <div class="slots" id="seeds"></div>
    <section style="margin-top:26px">
      <div class="wallhead"><h2 id="wallh"></h2><button class="btn2" id="more">&#8635; Show different films</button></div>
      <div class="tiles" id="wall"></div>
      <div class="empty" id="wall-empty" hidden></div>
    </section>
    <details class="mood" id="mood"><summary>Add a mood <small>Optional: words, era, length</small></summary>
      <textarea id="want" placeholder="slow and eerie, from the 70s, nothing too gory" aria-label="Describe the mood"></textarea>
      <div class="picks" id="picks"></div>
      <div id="tuned" hidden>
        <div class="trow"><span class="tl">Looking for</span><div class="ex" id="themes"></div></div>
        <div class="trow" id="avoid-wrap" hidden><span class="tl">Steering away from</span><div class="ex" id="avoid"></div></div>
        <div class="removed" id="removed" hidden></div>
        <p class="sub" id="unread" hidden></p>
      </div>
    </details>
    <div class="bar"><span class="sum" id="sum"></span><button class="cta" id="deal" disabled>Open the web &rarr;</button></div>
  </div>

  <div id="reel" hidden>
    <div id="card"></div>
  </div>
</main>
<script>
const D = __DATA__;
const $ = s => document.querySelector(s);
const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
async function post(url, body){
  try{
    const res = await fetch(url, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
    return await res.json();
  }catch(e){ return {down: true, error: 'The server didn’t answer. Is serve.sh running?'}; }
}
const API = '/api/p/' + encodeURIComponent(D.profile);
// picks: what the person chose on the era / length / lean rows. A key only
// exists once they've clicked; until then the server reads it from the words.
const S = {stage: 'pick', seeds: [], sugg: null, removed: new Set(), picks: {}, seen: new Set(), passed: new Set(),
  nameTouched: false, verdicts: {}, order: [], queue: [], pending: null, shownAt: 0, shown: null,
  web: null, wallAt: 0, fetching: 0, offline: false};
const ERA = [['any', 'Any era', null, null], ['pre70', 'Before 1970', null, 1969], ['7080', '70s\u201380s', 1970, 1989],
  ['9000', '90s\u201300s', 1990, 2009], ['10on', '2010 on', 2010, null]];
const LEN = [['any', 'Any length', null], ['120', 'Under 2 hours', 120], ['90', 'Under 90 min', 90]];
const LEAN = [['0', 'Either', 0], ['gems', 'Hidden gems', 0.4], ['crowd', 'Crowd favourites', -0.3]];

// ---- the same two-key grammar as the grading page ----------------------------
__VERDICT_JS__
__FILTER_JS__// The mini-reel deals again when a filter changes. No counts here.
const decadeLeft = () => null, genreLeft = () => null;
function onCut(){ if(S.stage !== 'reel') return; S.queue = []; S.shown = S.pending = S.sugg = null; drawReel(); refresh(); }
const doc = (side, lv) => side === 'R' ? {status: 'seen', rating: lv, interest: null, never: false}
  : lv === 'nv' ? {status: 'unseen', never: true, interest: null, rating: null} : {status: 'unseen', interest: lv, never: false, rating: null};

document.addEventListener('click', e => {
  const b = e.target.closest('button'); if(!b) return;
  if(b.dataset.add){ const f = wallFilms().find(x => x.slug === b.dataset.add); if(f) addSeed(f); }
  else if(b.dataset.pass){ S.passed.add(b.dataset.pass); if(S.sugg) S.sugg.films = S.sugg.films.filter(x => x.slug !== b.dataset.pass); drawWall(); if(S.seeds.length && S.sugg.films.length < 6) refresh(); save(); }
  else if(b.dataset.rm){ S.seeds = S.seeds.filter(x => x.slug !== b.dataset.rm); S.sugg = S.seeds.length ? S.sugg : null; drawSeeds(); drawWall(); refresh(); save(); }
  else if(b.dataset.drop){ S.removed.add(b.dataset.drop); drawThemes(); refresh(); save(); }
  else if(b.dataset.restore){ b.dataset.restore === '*' ? S.removed.clear() : S.removed.delete(b.dataset.restore); refresh(); save(); }
  else if(b.dataset.pk){ setPick(b.dataset.pk, b.dataset.v); save(); }
  else if(b.id === 'more'){ if(S.sugg && S.seeds.length){ S.sugg.films.forEach(f => S.seen.add(f.slug)); refresh(); } else { S.wallAt += 12; drawWall(); } }
  else if(b.id === 'reset-seen'){ S.seen.clear(); S.passed.clear(); refresh(); }
  else if(b.dataset.pick != null){ pick(+b.dataset.pick); }
  else if(b.dataset.key){ key(b.dataset.key); }
  else if(b.id === 'undo'){ undo(); }
  else if(b.id === 'later'){ later(); }
  else if(b.id === 'tofilms'){ show('pick'); }
});

// ---- pick: search -------------------------------------------------------------
let qT, results = [], lb = null, lbFor = '', lbErr = '', looking = false, hl = 0;
const q = () => $('#q').value.trim();
const items = () => results.concat(lb && lbFor === q() ? lb : []);
const canLook = () => !(lb && lbFor === q()) && q().length >= 2;
$('#q') && $('#q').addEventListener('input', () => { clearTimeout(qT); qT = setTimeout(search, 160); note(''); });
$('#q') && $('#q').addEventListener('focus', () => { if(q().length >= 2) drawDD(); });
$('#q') && $('#q').addEventListener('keydown', e => {
  const n = items().length + (canLook() ? 1 : 0);
  if(e.key === 'ArrowDown'){ e.preventDefault(); hl = Math.min(n - 1, hl + 1); drawDD(); }
  else if(e.key === 'ArrowUp'){ e.preventDefault(); hl = Math.max(0, hl - 1); drawDD(); }
  else if(e.key === 'Enter'){ e.preventDefault(); if(n && !looking) pick(hl); }
  else if(e.key === 'Escape'){ $('#dd').hidden = true; }
});
document.addEventListener('mousedown', e => { if(!e.target.closest('.search')) $('#dd').hidden = true; });
async function search(){
  const text = q();
  if(text.length < 2){ results = []; $('#dd').hidden = true; return; }
  try{ results = await (await fetch('/api/films?q=' + encodeURIComponent(text))).json(); }catch(e){ results = []; }
  if(text !== q()) return;  // a newer keystroke owns the dropdown
  hl = 0; drawDD();
}
const thumb = f => f.poster ? `<img src="${esc(f.poster)}" alt="" onerror="this.replaceWith(Object.assign(document.createElement('span'),{className:'ph'}))">` : '<span class="ph"></span>';
const has = slug => S.seeds.some(x => x.slug === slug);
function row(f, i){
  return `<button data-pick="${i}" class="${i === hl ? 'hl' : ''}">${thumb(f)}<span><b>${esc(f.title)}</b> <em>${esc(f.year || '')}${f.dirs && f.dirs.length ? ' · ' + esc(f.dirs[0]) : ''}</em></span>${has(f.slug) ? '<span class="tag">added</span>' : ''}</button>`;
}
function drawDD(){
  const text = q(), mine = lb && lbFor === text ? lb : [];
  let h = results.map((f, i) => row(f, i)).join('');
  if(!results.length) h += `<div class="info">Nothing called “${esc(text)}” in the local catalogue.</div>`;
  if(lb && lbFor === text && lbErr){
    h += `<div class="info err">${esc(lbErr)}</div>`;
  } else if(mine.length){
    h += `<div class="hd">On letterboxd</div>` + mine.map((f, j) => row(f, results.length + j)).join('')
      + `<div class="info">Not the one? Use the exact title, or add the year (“${esc(text)} 1967”).</div>`;
  } else if(looking){
    h += `<div class="info"><span class="spin"></span>Looking up “${esc(text)}” on letterboxd…</div>`;
  } else if(canLook()){
    const i = results.length;
    h += `<button data-pick="${i}" class="${i === hl ? 'hl' : ''}"><span class="ph look-ic">↗</span><span class="look">Look up “${esc(text)}” on letterboxd<em> · add the year for a better match</em></span></button>`;
  }
  $('#dd').innerHTML = h; $('#dd').hidden = false;
}
async function pick(i){
  const all = items();
  if(i < all.length) return addSeed(all[i]);
  if(!canLook() || looking) return;
  const text = q();
  looking = true; drawDD();
  const r = await post('/api/resolve', {q: text});
  looking = false;
  if(text !== q()) return;
  lbFor = text; lb = r.error ? [] : r.films; lbErr = r.error || '';
  hl = r.error ? 0 : results.length; drawDD();
}
function note(t, ok){ const n = $('#qmsg'); n.textContent = t; n.classList.toggle('ok', !!ok); }
function addSeed(f){
  if(has(f.slug)){
    note(`${f.title} (${f.year || '?'}) is already one of your films.`);
    const el = document.querySelector(`#seeds [data-rm="${CSS.escape(f.slug)}"]`);
    if(el){ el.classList.remove('flash'); void el.offsetWidth; el.classList.add('flash'); }
    return;
  }
  S.seeds.push(f);
  $('#q').value = ''; results = []; lb = null; $('#dd').hidden = true;
  note(`Added ${f.title} (${f.year || '?'}).`, true);
  drawSeeds(f.slug); drawWall(); refresh(); save();
}
const pic = (f, act) => `<div class="pic"><span class="pt">${esc(f.title)}</span>${f.poster ? `<img src="${esc(f.poster)}" alt="" loading="lazy" onerror="this.remove()">` : ''}<span class="x">${act === 'add' ? '+' : '×'}</span></div>`;
const cap = f => `<b>${esc(f.title)}</b><em>${f.why && f.why.length ? esc(f.why[0]) : esc(f.year || '')}</em>`;
const tile = (f, act, fresh) => act === 'add'
  ? `<div class="tile add"><button class="tmain" data-add="${esc(f.slug)}" title="Add it">${pic(f, 'add')}${cap(f)}</button><button class="pass" data-pass="${esc(f.slug)}" title="Not this one" aria-label="Not this one: ${esc(f.title)}">×</button></div>`
  : `<button class="tile ${fresh ? 'flash' : ''}" data-rm="${esc(f.slug)}" title="Remove" aria-label="Remove ${esc(f.title)}">${pic(f, 'rm')}<b>${esc(f.title)}</b><em>${esc(f.year || '')}</em></button>`;
function drawSeeds(fresh){
  let h = S.seeds.map(f => tile(f, 'rm', f.slug === fresh)).join('');
  for(let i = S.seeds.length; i < 3; i++) h += `<div class="slot">${i + 1}</div>`;
  $('#seeds').innerHTML = h; summary();
}
// One wall, two jobs: well-known films to click before you've picked any,
// then matches for what you've picked.
function wallFilms(){
  if(S.seeds.length && S.sugg) return (S.sugg.films || []).filter(f => !has(f.slug));
  const pool = D.starters.filter(f => !has(f.slug) && !S.passed.has(f.slug)), n = pool.length;
  return n <= 12 ? pool : Array.from({length: 12}, (_, i) => pool[(S.wallAt + i) % n]);
}
function drawWall(){
  const on = S.seeds.length > 0, fs = on && !S.sugg ? [] : wallFilms();
  $('#wallh').textContent = on ? 'Already matching' : 'Or start from one of these';
  $('#wall').innerHTML = fs.map(f => tile(f, 'add')).join('');
  $('#more').hidden = on && !(S.sugg && S.sugg.more);
  $('#wall-empty').hidden = fs.length > 0;
  $('#wall-empty').innerHTML = !on ? 'Search for a film above to start.'
    : !S.sugg || S.fetching ? '<span class="spin"></span>Finding films like that…'
    : S.offline ? 'Letterboxd isn’t answering, and nothing on this machine is close yet. Try another film, or try again in a minute.'
    : S.seen.size || S.passed.size ? 'That’s everything close to this so far. <button class="linkish" id="reset-seen">Start the list over</button> or add another film.'
    : 'Nothing close yet. Add another film, or loosen the mood below.';
}

// ---- pick: mood ---------------------------------------------------------------
let wantT;
$('#want').addEventListener('input', () => { clearTimeout(wantT); wantT = setTimeout(() => { refresh(); save(); }, 350); });
const crit = () => (S.sugg && S.sugg.criteria) || {};
function rowState(kind){
  const c = crit(), w = (S.sugg && S.sugg.why) || {};
  if(kind === 'era'){
    const lo = c.year_min || null, hi = c.year_max || null;
    let id = (ERA.find(e => e[2] === lo && e[3] === hi) || [])[0];
    const custom = !id && (lo || hi) ? [lo && hi && hi - lo === 9 && lo % 10 === 0 ? `${lo}s` : `${lo || '…'}–${hi || 'now'}`, lo, hi] : null;
    return {id: id || 'custom', custom, why: 'year_min' in S.picks ? '' : w.year};
  }
  if(kind === 'len'){
    const v = c.runtime_max || null, id = (LEN.find(e => e[2] === v) || [])[0];
    return {id: id || 'custom', custom: id ? null : [`Under ${v} min`, v], why: 'runtime_max' in S.picks ? '' : w.runtime};
  }
  const v = c.popularity_lean || 0, id = (LEAN.find(e => e[2] === v) || [])[0];
  return {id: id || 'custom', custom: id ? null : [v > 0 ? 'Lesser-known' : 'Well-known', v], why: 'popularity_lean' in S.picks ? '' : w.lean};
}
function drawPicks(){
  const row = (kind, label, opts) => {
    const st = rowState(kind);
    const chips = opts.map(o => `<button class="chip ${st.id === o[0] ? 'on' : ''}" data-pk="${kind}" data-v="${o[0]}">${esc(o[1])}</button>`).join('')
      + (st.custom ? `<button class="chip on" data-pk="${kind}" data-v="custom">${esc(st.custom[0])}</button>` : '');
    return `<div class="prow"><span class="pl">${label}</span><div class="ex">${chips}</div>${st.why ? `<span class="pw">from your words: ${esc(st.why.replace(/^you /, ''))}</span>` : ''}</div>`;
  };
  $('#picks').innerHTML = row('era', 'Era', ERA) + row('len', 'Length', LEN) + row('lean', 'Lean', LEAN);
}
function setPick(kind, v){
  if(v === 'custom') return;
  if(kind === 'era'){ const e = ERA.find(x => x[0] === v); S.picks.year_min = e[2]; S.picks.year_max = e[3]; }
  else if(kind === 'len'){ S.picks.runtime_max = LEN.find(x => x[0] === v)[2]; }
  else { S.picks.popularity_lean = LEAN.find(x => x[0] === v)[2] || null; }
  // reflect it now; the server confirms on the next draft
  if(S.sugg){ const c = S.sugg.criteria;
    for(const [k, val] of Object.entries(S.picks)) val == null ? delete c[k] : c[k] = val; }
  
  drawPicks(); summary();
  if(ready()) refresh(); else localCrit();
}
// Before there's a draft, the rows still show what was clicked.
function localCrit(){ S.sugg = S.sugg || {criteria: {}, why: {}, themes: [], avoid: [], films: [], _local: true};
  for(const [k, val] of Object.entries(S.picks)) val == null ? delete S.sugg.criteria[k] : S.sugg.criteria[k] = val;
  drawPicks(); summary(); }
function drawThemes(){
  const r = S.sugg; if(!r) return;
  const on = r.themes.filter(t => !t.removed), av = r.avoid.filter(t => !t.removed);
  const gone = r.themes.concat(r.avoid).filter(t => t.removed);
  $('#themes').innerHTML = on.length
    ? on.map(t => `<button class="tok" data-drop="${esc(t.token)}" title="${esc(t.films ? 'A theme of ' + t.why.join(', ') : 'You said ' + t.why.join(', '))}. Click to remove"><span>${esc(t.label)}</span><i aria-label="remove">×</i></button>`).join('')
    : `<span class="sub">${r.themes.length ? 'All removed.' : 'No themes to go on, so matches follow your films’ directors and similar films.'}</span>`;
  $('#avoid-wrap').hidden = !av.length;
  $('#avoid').innerHTML = av.map(t => `<button class="tok neg" data-drop="${esc(t.token)}" title="Remove"><b>${t.kind === 'genres' ? 'No' : 'Less'}</b><span>${esc(t.kind === 'genres' ? t.label.toLowerCase() + ' at all' : t.label)}</span><i aria-label="remove">×</i></button>`).join('');
  $('#removed').hidden = !gone.length;
  $('#removed').innerHTML = gone.length ? `<span>Removed</span>${gone.map(t => `<button class="tok ghost" data-restore="${esc(t.token)}" title="Put it back"><i>+</i><span>${esc(t.label)}</span></button>`).join('')}${gone.length > 1 ? '<button class="linkish" data-restore="*">put all back</button>' : ''}` : '';
}
function summary(){
  const n = S.seeds.length, c = crit(), bits = [n < 3 ? `${n} of 3 films picked` : n + ' films picked'];
  if(c.year_min || c.year_max) bits.push((c.year_min || '…') + '–' + (c.year_max || 'now'));
  if(c.runtime_max) bits.push('≤ ' + c.runtime_max + ' min');
  if((c.genres_exclude || []).length) bits.push('no ' + c.genres_exclude.join(', '));
  if(S.fetching) bits.push('finding more on letterboxd…');
  $('#sum').textContent = bits.join(' · ');
  $('#deal').disabled = n < 3;
}

// ---- suggestions: one call feeds the wall and the mini-reel ----------------------
const ready = () => S.seeds.length > 0 || $('#want').value.trim().length >= 4;
let seq = 0, pollT;
// How strongly each verdict should steer what's dealt next. Having seen it
// says more than a hunch, and loving it says more than liking it.
function feeling({side, lv}){
  if(lv === 'nv') return -1;
  if(side === 'R') return lv > HIT ? 1 : lv >= HIT ? .7 : lv <= 1 ? -1 : -.7;
  return lv > HIT ? .6 : lv >= HIT ? .4 : lv <= MISS ? -.35 : 0;
}
let wasDown = false;
async function refresh(){
  clearTimeout(pollT);
  if(!ready()){ S.sugg = null; seq++; localCrit(); $('#tuned').hidden = true; drawWall(); return; }
  const my = ++seq, reel = S.stage === 'reel';
  const r = await post(API + '/intake', {
    text: $('#want').value.trim(), seeds: S.seeds.map(f => f.slug), removed: [...S.removed], picks: S.picks, reel, cut: reel ? cutBody() : null,
    exclude: reel ? [...S.passed, ...Object.keys(S.verdicts)] : [...S.seen, ...S.passed],
    signals: S.order.map(s => [s, feeling(S.verdicts[s])]), feelings: told() ? S.web.beliefs : {}});
  if(my !== seq) return;
  if(r.error){ if(!S.sugg) S.sugg = {criteria: {}, why: {}, themes: [], avoid: [], films: []}; S.fetching = 0; note(r.error); drawWall(); drawReel(); wasDown = !!r.down; if(r.down) pollT = setTimeout(refresh, 4000); return; }
  if(wasDown){ wasDown = false; note(''); }
  S.sugg = r; S.fetching = r.fetching || 0; S.offline = !!r.offline;
  $('#tuned').hidden = !(r.themes.length || r.avoid.length || (r.unread || []).length);
  const un = r.unread || [];
  $('#unread').hidden = !un.length;
  $('#unread').textContent = un.length ? `Letterboxd has no theme for ${un.map(w => '“' + w + '”').join(', ')}, so ${un.length > 1 ? 'those words are' : 'that word is'} left out rather than guessed at.` : '';
  drawPicks(); drawThemes(); summary();
  if(reel){
    // The film on screen stays put; everything behind it is re-dealt.
    const now = S.queue.find(f => f.slug === S.shown && !S.verdicts[f.slug]);
    S.queue = (now ? [now] : []).concat(r.films.filter(f => !(now && f.slug === now.slug) && !S.verdicts[f.slug]));
    if(!now) drawReel();
  } else drawWall();
  if(S.fetching) pollT = setTimeout(refresh, 2200);
}
const taken = t => D.titles.some(x => x.toLowerCase() === t.toLowerCase());

// ---- the mini-reel --------------------------------------------------------------
function show(stage){
  S.stage = stage;
  paintFilters(stage === 'reel');
  $('#name1').hidden = stage !== 'name'; $('#pick').hidden = stage !== 'pick'; $('#reel').hidden = $('#go').hidden = $('#keeph').hidden = stage !== 'reel';
  $('#keep').hidden = stage === 'name'; $('#views').hidden = stage !== 'reel';   // the name can change at any point
  $('#kick').textContent = 'New pool';
  S.pending = null; S.shown = null; S.queue = [];
  scrollTo(0, 0);
  if(stage === 'reel') drawReel(); else { S.sugg = null; drawWall(); }
  refresh(); save();
}
$('#deal').addEventListener('click', async () => {
  $('#deal').disabled = true; S.stage = 'reel'; save();
  try{ sessionStorage.setItem('cinescope-view', 'web'); }catch(e){}
  await flushDraft(); location.href = viewUrl('web');
});
const current = () => S.queue.find(f => !S.verdicts[f.slug]) || null;
const undoBtn = () => `<button class="undoi" id="undo" title="Undo (Z)" aria-label="Undo" ${S.order.length || S.pending ? '' : 'disabled'}>__UNDO__</button>`;
function drawReel(){
  if(S.stage !== 'reel') return;
  const f = current(), n = S.order.length, liked = S.order.filter(s => isPos(S.verdicts[s].lv)).length;
  $('#keeph').textContent = n ? `${liked} of ${n} look right so far` : '';
  if(!f){
    S.shown = null;
    const links = `<div class="under" style="justify-content:center;align-items:center">${n ? undoBtn() : ''}<button class="linkish" id="tofilms">Change my films</button></div>`;
    $('#card').innerHTML = S.fetching || !S.sugg ? `<div class="wait"><p><span class="spin"></span>Finding films next to ${esc(S.seeds.map(x => x.title).join(', '))}…</p>${links}</div>`
      : `<div class="wait"><p>${S.offline ? 'Letterboxd isn’t answering, so there’s nothing new to show yet.' : cutOn() ? NOFIT : 'That’s everything close to these for now. Keeping the pool searches much further.'}</p>${links}</div>`;
    return;
  }
  const fresh = S.shown !== f.slug;
  if(fresh){ S.shown = f.slug; S.shownAt = Date.now(); S.pending = null; }
  const rt = f.runtime ? (f.runtime >= 60 ? Math.floor(f.runtime / 60) + 'h ' + f.runtime % 60 + 'm' : f.runtime + 'm') : '';
  $('#card').innerHTML = `<div class="mini ${fresh ? 'in' : ''}"><div class="big"><span>${esc(f.title)}</span>${f.poster ? `<img src="${esc(f.poster)}" alt="" onerror="this.remove()">` : ''}</div>
    <div class="side"><div class="txt"><div class="kick">${n ? n + ' graded' : 'First film'}</div><div class="ttl"><h1>${esc(f.title)}</h1><span>${undoBtn()}</span></div>
    <p class="mt">${[f.year, (f.dirs || []).join(', '), rt, (f.genres || []).join(', ')].filter(Boolean).map(esc).join(' · ')}</p>
    ${(f.countries || []).length ? `<p class="mt from">${esc(f.countries[0])}</p>` : ''}
    ${(f.cast || []).length ? `<p class="mt cast">With ${esc(f.cast.slice(0, 3).join(', '))}</p>` : ''}
    <p class="wy">${esc((f.why || [])[0] || '')}</p></div>
    <p class="sy">${esc(f.synopsis || '')}</p>${pads(S.pending)}
    <div class="under"><button class="linkish" id="later">Not sure (space)</button><button class="linkish" id="tofilms">Change my films</button></div></div></div>`;
  S.queue.filter(x => x !== f && x.poster).slice(0, 3).forEach(x => { new Image().src = x.poster; });
}
function key(k){
  if(!current()) return;
  if(!S.pending){ if(k === 'ArrowLeft' || k === 'ArrowRight'){ S.pending = k === 'ArrowLeft' ? 'L' : 'R'; drawReel(); } return; }
  judge(S.pending, LAND[S.pending][k], k === 'ArrowUp' || k === 'ArrowDown' ? 'strong' : 'fast');
}
function later(){ if(current()) judge('L', Math.max(MISS + 1, HIT - 1), 'pass'); }
function judge(side, lv, src){
  const f = current();
  S.verdicts[f.slug] = {slug: f.slug, title: f.title, side, lv, src, ms: Date.now() - S.shownAt};
  S.order.push(f.slug); S.pending = null;
  drawReel(); refresh(); save();
}
function undo(){
  if(S.pending){ S.pending = null; return drawReel(); }
  const s = S.order.pop(); if(!s) return;
  const v = S.verdicts[s]; delete S.verdicts[s];
  // Put it back in front. A resumed draft no longer has its full card.
  S.queue = [S.queue.find(x => x.slug === s) || {slug: s, title: v.title, poster: '/posters/' + s + '.jpg'}, ...S.queue.filter(x => x.slug !== s)];
  S.shown = null; drawReel(); refresh(); save();
}
document.addEventListener('keydown', e => {
  if(S.stage !== 'reel' || e.metaKey || e.ctrlKey || e.altKey || e.target.matches('input,textarea')) return;
  // One press, one step: a held key must not answer twice.
  if(e.repeat && (e.key.startsWith('Arrow') || e.key === ' ' || e.key === 'Enter')){ e.preventDefault(); return; }
  if(e.key.startsWith('Arrow')){ e.preventDefault(); key(e.key); }
  else if(e.key === ' ' && !e.target.closest('button')){ e.preventDefault(); later(); }
  else if(e.key === 'Escape' && S.pending){ S.pending = null; drawReel(); }
  else if(e.key === 'z' || e.key === 'Z' || e.key === 'Backspace'){ e.preventDefault(); undo(); }
});

// ---- keep ------------------------------------------------------------------------
$('#name').addEventListener('input', () => { S.nameTouched = true; $('#err').textContent = taken($('#name').value.trim()) ? 'There’s already a pool with that name.' : ''; save(); });
$('#name').addEventListener('keydown', e => { if(e.key === 'Enter') $('#go').click(); });
$('#go').addEventListener('click', async () => {
  const title = $('#name').value.trim(), go = $('#go'), c = crit();
  if(!title || taken(title)){ $('#err').textContent = title ? 'There’s already a pool with that name.' : 'Give it a name.'; return $('#name').focus(); }
  keeping = true;
  go.disabled = true; go.innerHTML = '<span class="spin"></span>Cutting your reel';
  await flushDraft();
  const r = await post(API + '/pools', {title, description: $('#want').value.trim(), draft: draftId, notes: notes(), web: S.web,
    seeds: S.seeds.map(f => ({slug: f.slug, title: f.title, year: f.year})), criteria: told() ? {...c, feelings: S.web.beliefs} : c, lean: c.popularity_lean || 0,
    verdicts: S.order.map(s => { const v = S.verdicts[s]; return {slug: s, title: v.title, src: v.src, ms: v.ms, ...doc(v.side, v.lv)}; })});
  if(r.error){ keeping = false; $('#err').textContent = r.error; go.disabled = false; go.innerHTML = 'Keep this pool'; return; }
  location.href = r.url;
});

// ---- draft: saved as you go, so leaving never loses it -----------------------------
__DRAFT_JS__
__NAME_JS__
const save = saveDraft;
// What was said in the related web still counts here: its feelings help pick
// the films, and both go with the pool.
function told(){ const w = S.web; return !!(w && w.beliefs && (Object.keys(w.pulls || {}).length || (w.reacts || []).some(r => r.note || (r.why || []).length))); }
const notes = () => ((S.web && S.web.reacts) || []).filter(r => r.note && (has(r.slug) || S.verdicts[r.slug] || S.passed.has(r.slug))).map(({slug, title, kind, note, why, drop}) => ({slug, title, kind, note, why, drop: drop || []}));
function draftBody(){
  return {title: $('#name').value.trim() || (S.seeds[0] ? 'Like ' + S.seeds[0].title : $('#want').value.trim().slice(0, 40)), named: !!$('#name').value.trim(), text: $('#want').value.trim(), view: 'seed',
    seeds: S.seeds.map(({slug, title, year, poster, dirs}) => ({slug, title, year, poster, dirs})), picks: S.picks,
    removed: [...S.removed], passed: [...S.passed], stage: S.stage, verdicts: Object.fromEntries(S.order.map(s => [s, S.verdicts[s]])), web: S.web};
}
(function setup(){
  $('#back').href = D.back; if(D.back === '/') $('#back').hidden = true;
  const d = D.draft;
  if(d){
    draftId = d.id; S.web = d.web || null; S.seeds = d.seeds || []; S.picks = d.picks || {}; S.removed = new Set(d.removed || []); S.passed = new Set(d.passed || []);
    S.verdicts = d.verdicts || {}; S.order = Object.keys(S.verdicts);
    $('#want').value = d.text || ''; if(d.text || Object.keys(S.picks).length) $('#mood').open = true;
    // Only a name you typed comes back; older drafts didn't say which it was.
    if(d.title && (d.named || d.named == null && !d.title.startsWith('Like '))){ $('#name').value = d.title; S.nameTouched = true; }
  }
  drawPicks(); drawSeeds(); drawWall();
  const begin = () => { show('pick'); $('#q').focus({preventScroll: true}); };
  if(!d || !$('#name').value && !S.seeds.length && !S.order.length && !$('#want').value){ S.stage = 'name'; $('#views').hidden = true; $('#name1').hidden = false; namer($('#name1'), t => { $('#name').value = t; begin(); }); }
  else if(d && d.stage === 'reel' && S.seeds.length) show('reel');
  else begin();
})();
</script>
</body>
</html>
"""

BUILDING = HEAD + r"""<body>
<div class="top"><a class="mark" href="/">Cinescope</a><a class="back" href="__BACK__">__BACKLABEL__</a></div>
<main>
  <div class="kick">__KICK__</div>
  <h1>__POOL__</h1>
  <p class="lede" id="lede">__LEDE__</p>
  <ol class="steps" id="steps"></ol>
  <div id="act"></div>
  <pre class="log" id="log" hidden></pre>
</main>
<script>
const D = __DATA__;
const $ = s => document.querySelector(s);
const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const STEPS = [[['pull grades', 'tune', 'promote'], 'Gathering verdicts'], [['crawl'], 'Crawling letterboxd from your films'],
  [['score', 'report'], 'Scoring candidates'], [['fetch posters'], 'Fetching posters'], [['build', 'keepers'], 'Cutting the reel']];
const api = '/api/p/' + encodeURIComponent(D.profile) + '/reweigh';
let seenRun = false;
function draw(st){
  const step = (st.step || '').toLowerCase();
  const at = st.running ? STEPS.findIndex(s => s[0].some(k => step.includes(k))) : (seenRun && !st.error ? STEPS.length : -1);
  $('#steps').innerHTML = STEPS.map(([, l], i) => `<li class="${i === at ? 'now' : i < at ? 'done' : ''}">${l}</li>`).join('');
  const log = (st.log || []).slice(-14).join('\n');
  $('#log').hidden = !log; $('#log').textContent = log; $('#log').scrollTop = 1e9;
  if(st.running && st.pool && st.pool !== D.pool && st.pool !== 'mix'){
    $('#lede').textContent = 'Another pool (' + st.pool + ') is being recut. This one starts when you press Build after it finishes.';
  }
}
async function tick(){
  let st;
  try{ st = await (await fetch(api)).json(); }catch(e){ return setTimeout(tick, 3000); }
  const mine = st.running && (st.pool === D.pool || st.pool === 'mix');
  if(mine) seenRun = true;
  draw(st);
  if(mine) return setTimeout(tick, 1500);
  if(seenRun && !st.error){ $('#act').innerHTML = '<p class="sub"><span class="spin"></span>Done. Opening the reel…</p>'; return setTimeout(() => location.reload(), 600); }
  if(st.error) $('#act').innerHTML = `<p class="err">${esc(st.error)}</p>`;
  $('#act').innerHTML += D.seeds ? `<button class="cta" id="build">${st.error ? 'Try again' : 'Build it now'} &rarr;</button>`
    : `<p class="sub">This pool has no films to start from yet.</p><a class="cta" style="display:inline-block;text-decoration:none" href="${esc(D.intake)}">Set it up &rarr;</a>`;
  const b = $('#build');
  if(b) b.onclick = async () => {
    b.disabled = true;
    const r = await fetch(api + '?pool=' + encodeURIComponent(D.pool), {method: 'POST'});
    if(r.status === 409){ $('#act').innerHTML = '<p class="err">Something else is being recut. Try again when it finishes.</p>'; return; }
    seenRun = true; $('#act').innerHTML = ''; tick();
  };
  if(st.running) setTimeout(tick, 3000);
}
tick();
</script>
</body>
</html>
"""


def _data(d):
    return json.dumps(d, ensure_ascii=False).replace("</", "<\\/")


def new_profile(scales):
    return NEW_PROFILE.replace("__TITLE__", "New profile").replace("__DATA__", _data({"scales": scales}))


def start(profile, titles, back, scale, starters, gem_max=0, draft=None):
    from profile_page import badge
    return START.replace("__ME__", badge(profile)).replace("__UNDO__", UNDO_ICON).replace("__SWITCH__", viewbar.switch("seed")).replace("__VERDICT_JS__", VERDICT_JS).replace("__FILTER_JS__", viewbar.PAGE_JS).replace("__DRAFT_JS__", DRAFT_JS).replace("__NAME_JS__", NAME_JS).replace("__TITLE__", "New pool").replace("__DATA__", _data({
        "profile": profile, "titles": titles, "back": back, "scale": scale,
        "starters": starters, "gem_max": gem_max, "draft": draft}))


def building(profile, pool, has_seeds, back, back_label):
    import html
    lede = ("Crawling letterboxd outward from your films, then scoring and cutting the first reel. "
            "This takes a few minutes; the page opens the reel when it's done."
            if has_seeds else "This pool has no films to start from yet.")
    return (BUILDING.replace("__TITLE__", html.escape(pool))
            .replace("__KICK__", "First cut · " + html.escape(profile))
            .replace("__POOL__", html.escape(pool))
            .replace("__LEDE__", html.escape(lede))
            .replace("__BACK__", html.escape(back))
            .replace("__BACKLABEL__", html.escape(back_label))
            .replace("__DATA__", _data({"profile": profile, "pool": pool, "seeds": has_seeds,
                                        "intake": "/p/%s/new" % profile})))
