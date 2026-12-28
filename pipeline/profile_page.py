"""HTML for /p/<profile>/profile: the name and picture a person goes by, and
the round badge the other pages show. The folder name (and so every link)
never changes; see common.profile_title and common.avatar_path."""
import html

import common
from intake_page import HEAD, _data

CSS = """
main.pf{max-width:620px}
.pfrow{display:flex;gap:28px;align-items:center;flex-wrap:wrap}
.face{position:relative;flex:none;width:200px;height:200px;border-radius:50%;overflow:hidden;border:1px solid var(--line);background:var(--fill);display:grid;place-items:center;font:600 76px/1 var(--bill);color:var(--mute)}
.face>*{grid-area:1/1;width:100%;height:100%;object-fit:cover;display:block}.face>span{display:grid;place-items:center}
.face canvas{cursor:grab;touch-action:none;border-radius:50%}.face canvas:active{cursor:grabbing}.face.over{border-color:var(--acc);box-shadow:var(--glow)}
.face [hidden]{display:none}
.pfside{flex:1 1 220px;display:grid;gap:12px;justify-items:start}.pfside p{margin:0;color:var(--mute);font-size:14px}
.pfside .row{display:flex;gap:8px;flex-wrap:wrap}
.zoom{display:flex;align-items:center;gap:10px;font-size:13px;color:var(--mute);width:100%;max-width:260px}.zoom[hidden]{display:none}.zoom input{flex:1;accent-color:var(--acc)}
.pfdone{color:var(--acc);font-size:14px}
</style>"""

PAGE = HEAD.replace("</style>", CSS, 1) + r"""<body>
<div class="top"><a class="mark" href="/">Cinescope</a><span class="tr-r"><a class="back" id="back" href="/p/__P__/">&larr; Back</a></span></div>
<main class="pf">
  <div class="kick">__P__</div><h1>Edit profile</h1>
  <form id="form">
  <section><h2>Picture</h2>
    <div class="pfrow"><div class="face" id="face"><span id="letter"></span><img id="pic" alt="Your picture" hidden><canvas id="crop" width="400" height="400" tabindex="0" role="img" aria-label="Your new picture. Drag, or use the arrow keys, to move it." hidden></canvas></div>
      <div class="pfside"><div class="row"><button type="button" class="btn2" id="choose">Choose a picture</button><button type="button" class="btn2" id="drop" hidden>Remove</button></div>
        <label class="zoom" id="zoomer" hidden>Zoom <input type="range" id="zoom" min="1" max="4" step="0.01" value="1"></label>
        <p id="tip"></p><input type="file" id="file" accept="image/*" hidden></div></div>
  </section>
  <section><h2><label for="pname">Name</label></h2>
    <input type="text" id="pname" maxlength="40" autocomplete="off" spellcheck="false" placeholder="__P__">
    <p class="lede" style="margin:10px 0 0">Shown wherever your profile is. Links to your pages stay the same.</p>
    <div class="go"><span class="pfdone" id="done" role="status"></span><button class="cta" id="save" disabled>Save</button></div>
    <div class="err" id="err" role="alert"></div>
  </section></form>
</main>
<script>
const D = __DATA__, $ = s => document.querySelector(s), API = '/api/p/' + encodeURIComponent(D.name);
// Back to where you came from, which may be someone else's page.
try{ const r = new URL(document.referrer); if(r.origin === location.origin && r.pathname.startsWith('/p/') && r.pathname !== location.pathname) $('#back').href = r.pathname + r.search; }catch(e){}
const SIZE = 400;
let img = null, x = 0, y = 0, removed = false, busy = false;   // img: the new picture; x, y: its top left on the canvas
const scaleOf = () => Math.max(SIZE / img.naturalWidth, SIZE / img.naturalHeight) * +$('#zoom').value;
function draw(){
  const k = scaleOf(), w = img.naturalWidth * k, h = img.naturalHeight * k, c = $('#crop').getContext('2d');
  x = Math.min(0, Math.max(SIZE - w, x)); y = Math.min(0, Math.max(SIZE - h, y));   // never show an edge
  c.fillStyle = '#0f0f0e'; c.fillRect(0, 0, SIZE, SIZE); c.imageSmoothingQuality = 'high'; c.drawImage(img, x, y, w, h);
}
const changed = () => !!img || removed || $('#pname').value.trim() !== (D.title === D.name ? '' : D.title);
function paint(){
  const has = !!D.avatar && !removed && !img;
  $('#crop').hidden = !img; $('#pic').hidden = !has; if(has) $('#pic').src = D.avatar;
  $('#letter').hidden = has || !!img; $('#letter').textContent = ($('#pname').value.trim() || D.name).charAt(0).toUpperCase();
  $('#zoomer').hidden = !img; $('#drop').hidden = !img && !has; $('#drop').textContent = img ? 'Cancel' : 'Remove';
  $('#choose').textContent = has || img ? 'Choose another' : 'Choose a picture';
  $('#tip').textContent = img ? 'Drag the picture to position it.' : removed ? 'The picture goes when you save.' : 'Or drop one on the circle. It stays on this computer.';
  $('#save').disabled = busy || !changed(); $('#save').textContent = busy ? 'Saving…' : 'Save';
}
let asked = 0;
function take(file){
  if(!file || busy) return;
  const my = ++asked, url = URL.createObjectURL(file), i = new Image();
  $('#err').textContent = $('#done').textContent = '';
  const bad = () => { URL.revokeObjectURL(url); if(my === asked) $('#err').textContent = 'This browser can’t open that file as a picture. Try a JPEG or PNG.'; };
  i.onerror = bad;
  i.onload = () => {
    if(!i.naturalWidth || !i.naturalHeight) return bad();
    if(my !== asked) return URL.revokeObjectURL(url);
    img = i; removed = false; $('#zoom').value = $('#zoom').dataset.was = 1;
    const k = scaleOf(); x = (SIZE - i.naturalWidth * k) / 2; y = (SIZE - i.naturalHeight * k) / 2;
    draw(); paint();
  };
  i.src = url;
}
$('#choose').onclick = () => $('#file').click();
$('#file').onchange = e => { take(e.target.files[0]); e.target.value = ''; };
$('#drop').onclick = () => { asked++; if(img) img = null; else removed = true; $('#done').textContent = ''; paint(); $('#choose').focus(); };
$('#zoom').oninput = () => {   // zoom about the middle
  const c = SIZE / 2, was = +($('#zoom').dataset.was || 1), r = +$('#zoom').value / was;
  x = c - (c - x) * r; y = c - (c - y) * r; $('#zoom').dataset.was = $('#zoom').value; draw();
};
let from = null;
$('#crop').onpointerdown = e => { if(busy) return; from = [e.clientX - x / 2, e.clientY - y / 2]; $('#crop').setPointerCapture(e.pointerId); };
$('#crop').onpointermove = e => { if(!from || busy) return; x = (e.clientX - from[0]) * 2; y = (e.clientY - from[1]) * 2; draw(); };
$('#crop').onpointerup = $('#crop').onpointercancel = () => from = null;
$('#crop').onkeydown = e => { const d = {ArrowLeft: [-12, 0], ArrowRight: [12, 0], ArrowUp: [0, -12], ArrowDown: [0, 12]}[e.key]; if(!d || busy) return; e.preventDefault(); x += d[0]; y += d[1]; draw(); };
addEventListener('dragover', e => { e.preventDefault(); $('#face').classList.add('over'); });
addEventListener('dragleave', e => { if(!e.relatedTarget) $('#face').classList.remove('over'); });
addEventListener('drop', e => { e.preventDefault(); $('#face').classList.remove('over'); take(e.dataTransfer.files[0]); });
$('#pname').oninput = () => { $('#done').textContent = $('#err').textContent = ''; paint(); };
async function send(path, body, type){
  try{ const r = await (await fetch(API + path, {method: 'POST', headers: {'Content-Type': type || 'application/json'}, body})).json(); if(!r.error) Object.assign(D, r); return r.error; }
  catch(e){ return 'The server didn’t answer. Is serve.sh running?'; }
}
$('#form').onsubmit = async e => {
  e.preventDefault(); if(busy || !changed()) return;
  busy = true; $('#pname').disabled = $('#zoom').disabled = $('#choose').disabled = $('#drop').disabled = true; $('#err').textContent = $('#done').textContent = ''; paint();
  let err = await send('/profile', JSON.stringify({title: $('#pname').value}));
  if(!err && img){ err = await send('/avatar', await new Promise(r => $('#crop').toBlob(r, 'image/jpeg', .9)), 'image/jpeg'); if(!err) img = null; }
  else if(!err && removed){ err = await send('/avatar/delete', '{}'); if(!err) removed = false; }
  busy = false; $('#pname').disabled = $('#zoom').disabled = $('#choose').disabled = $('#drop').disabled = false;
  if(err) $('#err').textContent = err; else { $('#done').textContent = 'Saved'; $('#pname').value = D.title === D.name ? '' : D.title; }
  paint();
};
addEventListener('beforeunload', e => { if(changed()) e.preventDefault(); });
$('#pname').value = D.title === D.name ? '' : D.title; paint();
</script>
</body>
</html>
"""


def info(profile):
    return {"name": profile, "title": common.profile_title(profile), "avatar": common.avatar_url(profile)}


def badge(profile):
    """The round picture at the top right, linking to the profile page."""
    me = info(profile)
    t = html.escape(me["title"])
    face = '<img src="%s" alt="">' % html.escape(me["avatar"]) if me["avatar"] else html.escape(me["title"][:1].upper())
    return '<a class="me" id="me" href="/p/%s/profile" title="%s" aria-label="Your profile, %s">%s</a>' % (profile, t, t, face)


def page(profile):
    return (PAGE.replace("__TITLE__", "Edit profile").replace("__P__", html.escape(profile))
            .replace("__DATA__", _data(info(profile))))
