"""The view switch and the Filters menu, shared by the grading page
(build_ui.py), the web and Wall (web_page.py) and new pools (intake_page.py),
so they look, sit and filter the same everywhere. The choice is kept in the
browser, per profile, and holds as you move between views.
"""

CSS = r""".gather{display:flex;align-items:center;gap:6px 16px;flex-wrap:wrap;padding:11px 56px 11px max(16px,3vw);position:relative;background:var(--acc-soft);border-top:1px solid var(--acc);font-size:14px;color:var(--mute)}.gather[hidden],.gchip[hidden]{display:none}
.gather b{display:flex;align-items:center;gap:9px;font-size:15px;color:var(--ink)}.gather b::before,.gchip::before{content:"";flex:none;width:9px;height:9px;border-radius:50%;background:var(--acc);animation:gpulse 1s ease-in-out infinite alternate}.gather b.still::before,.gchip.still::before{animation:none}@keyframes gpulse{to{opacity:.25}}
.gather .now{color:var(--acc)}.gather button{cursor:pointer;border:0;background:none}.gather .gx{position:absolute;right:max(10px,2vw);top:4px;width:36px;height:36px;color:var(--mute);font-size:18px}.gather .gx:hover{color:var(--ink)}.gather .see{height:30px;padding:0 14px;border-radius:15px;background:var(--acc);color:var(--on-acc);font-weight:700;font-size:13px}
.gchip{position:fixed;left:16px;bottom:16px;z-index:18;display:flex;align-items:center;gap:9px;height:34px;padding:0 14px;border:1px solid var(--acc);border-radius:17px;background:#07150e;color:var(--ink);font:600 13px/1 var(--font);cursor:pointer}
.vsw button:disabled{opacity:.35;cursor:not-allowed}
.vsw{flex:none;display:inline-flex;height:32px;border:1px solid var(--line);border-radius:16px;padding:2px;background:var(--bg)}
.vsw button{border:0;background:none;border-radius:13px;padding:0 13px;font:600 12px/1 var(--bill);letter-spacing:.12em;text-transform:uppercase;color:var(--mute);cursor:pointer;white-space:nowrap}
.vsw button:hover{color:var(--ink)}.vsw button.on{background:var(--acc-soft);color:var(--acc)}
.flt{flex:none}.flt[hidden]{display:none}.flt button{cursor:pointer;color:inherit}
.flt .fbtn{display:flex;align-items:center;gap:7px;height:32px;padding:0 13px;background:none;border:1px solid var(--line);border-radius:16px;font:600 12px/1 var(--bill);letter-spacing:.12em;text-transform:uppercase;color:var(--mute)}
.flt .fbtn:hover,.flt .fbtn[aria-expanded=true]{color:var(--ink);border-color:#4a4844}.flt .fbtn.on{border-color:var(--acc);color:var(--ink)}.fbtn b{display:grid;place-items:center;min-width:17px;height:17px;border-radius:9px;background:var(--acc);color:var(--on-acc);font-size:11px;letter-spacing:0}
.fbtn svg{width:13px;height:13px}
.fbody{position:absolute;right:max(16px,3vw);top:calc(100% + 6px);z-index:30;width:min(380px,calc(100vw - 32px));max-height:calc(100vh - 120px);overflow:auto;padding:4px 16px 16px;background:#0b0b0a;border:1px solid var(--line);border-radius:6px;box-shadow:0 18px 40px rgb(0 0 0/.7);text-align:left}
.fbody h6{margin:14px 0 8px;font:600 11px/1.2 var(--bill);letter-spacing:.18em;text-transform:uppercase;color:var(--mute)}.fbody h6 small{font:400 12px var(--font);letter-spacing:0;text-transform:none;margin-left:6px}
.decs{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px}.decs button{display:flex;justify-content:space-between;align-items:baseline;gap:6px;padding:8px 10px;background:none;border:1px solid var(--line);border-radius:4px;font:600 13px/1.2 var(--bill);letter-spacing:.04em}.decs small{font:400 11px var(--font);letter-spacing:0;color:var(--mute)}
.decs button:hover:not(:disabled){border-color:#4a4844}.flt .decs button.on{border-color:var(--acc);background:var(--acc-soft);color:var(--acc)}.flt .decs button:disabled{opacity:.35;cursor:default}
.gens{display:flex;flex-wrap:wrap;gap:6px}.gens button{padding:6px 10px;background:none;border:1px solid var(--line);border-radius:14px;font:500 13px/1.2 var(--font)}.gens small{font-size:11px;color:var(--mute);margin-left:5px}.gens button:hover:not(:disabled){border-color:#4a4844}.flt .gens button.on{border-color:var(--acc);background:var(--acc-soft);color:var(--acc)}.flt .gens button:disabled{opacity:.35;cursor:default}
.flt .linkbtn{margin-top:14px;padding:0;background:none;border:0;font-size:13px;color:var(--acc);text-decoration:underline;text-underline-offset:3px}
@media (max-width:640px){.fbtn span{display:none}.flt .fbtn{padding:0 10px}}
"""

# Needs nothing from the page. left(decade) and leftG(genre) -> how many films,
# or null.
JS = r"""// The notice while new films are being found, and when they're ready. It folds
// down to a small tag after ten seconds; the tag opens it again. The page
// supplies seeNew().
const DOING = [['pull grades', 'Reading your latest answers'], ['tune', 'Learning what matters most to you'], ['promote', 'Choosing the films to search from'], ['crawl', 'Searching Letterboxd for films you haven’t been shown'], ['score', 'Weighing everything it found against your taste'], ['', 'Putting your new films together']];
const doing = step => DOING.find(([k]) => (step || 'pull grades').toLowerCase().includes(k))[1];
let gKey = '', gOpen = true, gTimer = null, gNow = null;
function notice(n){   // {title, text, done}, or null for nothing
  gNow = n; const key = n ? n.title + !!n.done : '';
  if(key !== gKey){ gKey = key; openNotice(!!n); } else paintNotice();
}
function openNotice(on){ gOpen = on; clearTimeout(gTimer); if(on) gTimer = setTimeout(() => openNotice(false), 10000); paintNotice(); }
function paintNotice(){
  const n = gNow, g = document.querySelector('#gather'), c = document.querySelector('#gchip');
  g.hidden = !n || !gOpen; c.hidden = !n || gOpen; if(!n) return;
  const h = '<button class="gx" data-gx aria-label="Fold away">×</button>' + (n.done ? `<b class="still">New films are ready for ${esc(n.title)}</b><span>Your answers are saved.</span><button class="see" data-gsee>See them →</button>`
    : `<b>Gathering new suggestions for ${esc(n.title)}</b><span class="now">${esc(n.text)}…</span><span>Takes a few minutes. Carry on, and I’ll tell you when they’re ready.</span>`);
  if(g.dataset.h !== h){ g.dataset.h = h; g.innerHTML = h; }
  c.textContent = n.done ? 'New films are ready' : 'Finding new films'; c.classList.toggle('still', !!n.done);
}
document.addEventListener('click', e => { const t = e.target; if(t.closest('[data-gx]')) openNotice(false); else if(t.closest('[data-gsee]')) seeNew(); else if(t.closest('#gchip')) openNotice(true); });
const DECADES = [[1940, 'Pre-1950'], ...[1950, 1960, 1970, 1980, 1990, 2000, 2010, 2020].map(y => [y, y + 's'])];
const GENRES = ['Action', 'Adventure', 'Animation', 'Comedy', 'Crime', 'Documentary', 'Drama', 'Family', 'Fantasy', 'History', 'Horror', 'Music', 'Mystery', 'Romance', 'Science Fiction', 'Thriller', 'TV Movie', 'War', 'Western'];
const cutKey = p => 'cinescope-cuts:' + p;
function readCut(p, max){
  try{ const c = JSON.parse(localStorage.getItem(cutKey(p))) || {}; return {gems: !!max && !!c.gems, decs: new Set((c.decs || []).filter(d => DECADES.some(x => x[0] === d))), genres: new Set((c.genres || []).filter(g => GENRES.includes(g)))}; }
  catch(e){ return {gems: false, decs: new Set(), genres: new Set()}; }
}
function writeCut(p, c){ try{ localStorage.setItem(cutKey(p), JSON.stringify({gems: c.gems, decs: [...c.decs], genres: [...c.genres]})); }catch(e){} }
function filterHtml({gems, decs, genres, open, max}, left, leftG){
  const n = +gems + decs.size + genres.size;
  const g = max ? `<h6>How well known</h6><span class="vsw" role="group" aria-label="How well known">${[[1, 'Rare gems', `Only films rated by fewer than ${max.toLocaleString()} people (G)`], [0, 'Any / all', 'Big films and small ones (G)']].map(([v, l, t]) => `<button data-a="gems" data-v="${v}" class="${+gems === v ? 'on' : ''}" aria-pressed="${+gems === v}" title="${t}">${l}</button>`).join('')}</span>` : '';
  const ds = DECADES.map(([d, l]) => { const c = left(d), on = decs.has(d); return `<button data-a="dec" data-v="${d}" class="${on ? 'on' : ''}" aria-pressed="${on}" ${c === 0 && !on ? 'disabled' : ''}>${l}${c == null ? '' : `<small>${c}</small>`}</button>`; }).join('');
  const gn = GENRES.map(g => { const c = leftG(g), on = genres.has(g); return `<button data-a="genre" data-v="${g}" class="${on ? 'on' : ''}" aria-pressed="${on}" ${c === 0 && !on ? 'disabled' : ''}>${g}${c == null ? '' : `<small>${c}</small>`}</button>`; }).join('');
  return `<button class="fbtn ${n ? 'on' : ''}" data-a="filters" aria-expanded="${!!open}" aria-label="Filters${n ? ', ' + n + ' on' : ''}"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><path d="M2 4h12M4.5 8h7M7 12h2"/></svg><span>Filters</span>${n ? `<b>${n}</b>` : ''}</button>`
    + (open ? `<div class="fbody">${g}<h6>Decade <small>pick any number</small></h6><div class="decs">${ds}</div><h6>Genre <small>any of the ones you pick</small></h6><div class="gens">${gn}</div>${n ? '<button class="linkbtn" data-a="nofilter">Clear filters</button>' : ''}</div>` : '');
}
"""

# For the pages that ask the server for films. The page supplies D (profile,
# gem_max), decadeLeft(decade), genreLeft(genre) and onCut(), which fetches again.
PAGE_JS = JS + r"""const CUT = {...readCut(D.profile, D.gem_max), open: false, max: D.gem_max};
const cutBody = () => ({gems: CUT.gems, decs: [...CUT.decs], genres: [...CUT.genres]}), cutOn = () => CUT.gems || CUT.decs.size + CUT.genres.size > 0;
const NOFIT = 'Nothing left that’s close to this with these filters. <button class="linkish" data-a="nofilter">Clear filters</button>';
function paintFilters(show){ const f = document.querySelector('#flt'); if(show != null) f.hidden = !show; f.innerHTML = filterHtml(CUT, decadeLeft, genreLeft); }
document.addEventListener('click', e => {
  const b = e.target.closest('[data-a]'), a = b && b.dataset.a;
  if(CUT.open && !e.target.closest('.flt')){ CUT.open = false; paintFilters(); }
  if(a === 'filters'){ CUT.open = !CUT.open; return paintFilters(); }
  if(a === 'gems'){ if(CUT.gems === (b.dataset.v === '1')) return; CUT.gems = !CUT.gems; }
  else if(a === 'dec'){ const d = +b.dataset.v; if(!CUT.decs.delete(d)) CUT.decs.add(d); }
  else if(a === 'genre'){ const g = b.dataset.v; if(!CUT.genres.delete(g)) CUT.genres.add(g); }
  else if(a === 'nofilter'){ CUT.gems = false; CUT.decs.clear(); CUT.genres.clear(); }
  else return;
  writeCut(D.profile, CUT); paintFilters(); onCut();
});
document.addEventListener('keydown', e => {
  if(e.key === 'Escape' && CUT.open){ CUT.open = false; paintFilters(); e.stopImmediatePropagation(); return; }
  if((e.key !== 'g' && e.key !== 'G') || e.repeat || e.metaKey || e.ctrlKey || e.altKey || e.target.matches('input,textarea') || document.querySelector('#flt').hidden || !CUT.max) return;
  CUT.gems = !CUT.gems; writeCut(D.profile, CUT); paintFilters(); onCut();
});
"""


def switch(on):
    """Filters, then Card / Web / Wall. The grading page draws its own."""
    return '<div class="flt" id="flt" hidden></div><div class="vsw" id="views" role="group" aria-label="View">%s</div>' % "".join(
        '<button data-go="%s"%s aria-pressed="%s" title="%s">%s</button>' % (
            k, ' class="on"' if k == on else "", "true" if k == on else "false", tip, label)
        for k, label, tip in (("seed", "Card", "One film at a time"), ("web", "Web", "Follow what a film stirs up"),
                              ("wall", "Wall", "The same matches as a grid")))
