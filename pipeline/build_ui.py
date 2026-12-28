"""Render a pool's scores.json into its Dailies grading page.

  python3 pipeline/build_ui.py            -- the current pool (CINESCOPE_POOL)
  CINESCOPE_POOL=mix python3 pipeline/build_ui.py
                                          -- the profile's mix reel: every pool's
                                             reel interleaved, each card tagged
                                             with the pool it came from

Static HTML/CSS/JS, no build step, no library. The film list is baked in as a
JSON blob. Grading state's storage is swappable via MODE:

  MODE=local (default) -- writes through the JSON API in pipeline/serve.py.
  MODE=artifact -- writes through the Claude Artifact `db` capability; only
    works served from claude.ai. pull_grades.py reads a dump of it back.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common
import fetch_posters
import pools

ITER = os.environ.get("ITER", "")
MODE = os.environ.get("MODE", "local")


def card(f, pool, poster_dir, triage=False, reserve=False):
    c = f["channels"]
    # Locally, serve.py fetches an uncached poster on request, so a known
    # image URL is enough; a static build can only point at files on disk.
    has_poster = os.path.exists(os.path.join(poster_dir, f["slug"] + ".jpg")) \
        or (MODE == "local" and bool(f.get("poster")))
    prefix = "/posters/" if MODE == "local" else "posters/"
    return {
        "slug": f["slug"], "title": f["title"], "year": f["year"], "pool": pool,
        "score": f["score"], "g": c["g"], "t": c["t"], "p": c["p"], "q": c["q"],
        "pop": f["pop_adj"], "rating": f["rating"], "count": f["rating_count"],
        "genres": f["genres"], "mini": f["mini_themes"][:3],
        "dirs": f["directors"], "cast": f.get("cast_billed") or f["cast"][:6],
        "viaSeeds": f["via_seeds"][:3], "shared": f["shared_tokens"][:3],
        "viaPeople": f["via_people"][:3],
        "imdb": f.get("imdb"), "tmdb": f.get("tmdb"),
        "synopsis": f.get("synopsis") or "",
        "runtime": f.get("runtime"),
        "poster": (prefix + "%s.jpg" % f["slug"]) if has_poster else None,
        "triage": triage, "reserve": reserve,
        "explore": bool(f.get("explore")),
    }


def pool_cards(P, recs, rows, assignment, poster_dir, top, with_triage=True):
    cfg = common.reel_config(P.pool, P.profile)
    S = common.load_json(P.scores)
    if not S:
        return None, []
    # Fresh candidates lead; anything already graded keeps a trailing slot so
    # it's still visible (dimmed, stamped) if you want to revisit a call.
    selected = common.select_for_reel(S["films"], top, cfg)
    triage = []
    if with_triage:
        # Graded films of this pool the reel doesn't carry -- promoted seeds,
        # films that fell out of the top slice -- trail at the end so they can
        # still be re-triaged. Seeds aren't scored, so they come straight
        # from films.jsonl with no channel data.
        byslug = {f["slug"]: f for f in S["films"]}
        for slug in common.triage_slugs([f["slug"] for f in selected], P.pool, P.profile,
                                        assignment):
            f = byslug.get(slug) or (unscored(recs[slug]) if slug in recs else None)
            if f:
                triage.append(f)
    # Rare gems and single decades would run dry on the reel alone, so the
    # next-best films that fit them ride along, shown only when one is on.
    have = {f["slug"] for f in selected + triage}
    few = cfg.get("gem_max_rating_count") or 0
    rare = lambda f: 0 < (f.get("rating_count") or 0) < few
    decade = lambda f: max(1940, int(f.get("year") or 0) // 10 * 10) if int(f.get("year") or 0) else None
    judged = {s for s, r in rows.items() if common.verdict(r)}   # scores can predate these
    spare = [f for f in S["films"] if f["slug"] not in judged and f["slug"] not in have]
    n, extra, took = cfg.get("filter_reserve", 0), set(), {}
    for f in spare:   # best first: n rare ones, and half that from each decade, rare or not
        keys = [("rare", n)] * rare(f) + [((decade(f), r), n // 2) for r in {False, rare(f)}]
        if any(took.get(k, 0) < cap for k, cap in keys):
            extra.add(f["slug"])
            for k, _ in keys:
                took[k] = took.get(k, 0) + 1
    reserve = [f for f in spare if f["slug"] in extra]
    # Every card gets its poster: the reel shifts between recuts (wildcards,
    # films pulled up by grading), so don't rely on the recut's fetch step.
    # POSTERS=0 skips the network (offline builds).
    if os.environ.get("POSTERS") != "0":
        got, _, miss = fetch_posters.ensure([f["slug"] for f in selected + triage + reserve], recs)
        if got or miss:
            print("%s: posters %d downloaded, %d unavailable" % (P.pool, got, miss))
    out = [card(f, P.pool, poster_dir) for f in selected]
    out += [card(f, P.pool, poster_dir, triage=True) for f in triage]
    out += [card(f, P.pool, poster_dir, reserve=True) for f in reserve]
    return S, out


def main():
    profile = common.profile_name()
    prof = common.load_profile(profile)
    pool_names = common.active_pools(profile)
    pool = os.environ.get("CINESCOPE_POOL") or common.pool_name(profile)
    mix = pool == common.MIX
    cfg = common.config(None if mix else pool, profile)
    sc = common.scale(cfg)
    top = int(os.environ.get("BUILD_TOP") or cfg.get("reel_size", 80))
    poster_dir = os.path.join(common.DATA, "posters")
    recs = common.load_films()
    rows = common.read_db_grades(profile)
    assignment = pools.assign(profile, rows, recs)

    if not mix:
        P = common.paths(profile, pool)
        S, films = pool_cards(P, recs, rows, assignment, poster_dir, top)
        if S is None:
            sys.exit("no scores for %s/%s yet -- run crawl.py + score.py first" % (profile, pool))
        people = [p for p in S["people"][:16] if p["score"] >= 0.5]
        stats = {"films": S["pool_size"], "scored": S["scored"], "seeds": S["seed_count"]}
        weights = cfg["weights"]
        out_path = P.dailies
    else:
        # Round-robin across pools, each pool's own reel order preserved; a
        # film two pools both want shows once, under the pool ranking it higher.
        per = max(12, top // max(1, len(pool_names)))
        lanes, stats = [], {"films": 0, "scored": 0, "seeds": 0}
        for name in pool_names:
            S, cards = pool_cards(common.paths(profile, name), recs, rows, assignment,
                                  poster_dir, per, with_triage=False)
            if S is None:
                continue
            lanes.append(cards)
            stats["films"] = max(stats["films"], S["pool_size"])
            stats["scored"] += S["scored"]
            stats["seeds"] += S["seed_count"]
        if not lanes:
            sys.exit("no pool of %s has scores yet -- run the pipeline first" % profile)
        best = {}
        for cards in lanes:
            for i, c in enumerate(cards):
                if c["slug"] not in best or i < best[c["slug"]][0]:
                    best[c["slug"]] = (i, c["pool"])
        films, i = [], 0
        while any(i < len(l) for l in lanes):
            for cards in lanes:
                if i < len(cards) and best[cards[i]["slug"]][1] == cards[i]["pool"] \
                        and cards[i]["slug"] not in {f["slug"] for f in films}:
                    films.append(cards[i])
            i += 1
        people, weights = [], None
        out_path = common.paths(profile, pool_names[0]).mix_html

    payload = {
        "iteration": ITER, "profile": profile, "pool": pool,
        "pools": [{"name": n, "title": common.pool_title(prof["pools"][n], n),
                   "description": (prof["pools"][n] or {}).get("description", "")}
                  for n in pool_names],
        "stats": stats, "weights": weights, "films": films, "people": people,
        "scale": {k: sc[k] for k in ("hit_min", "miss_max", "dislike_max", "seed_tiers",
                                     "rating_tips", "interest_tips", "description")},
        "mode": MODE, "gem_max": cfg.get("gem_max_rating_count") or 0,
        # Verdicts newer than this count toward "since the last cut" on the
        # Recut button.
        "built_at": int(os.environ.get("BUILT_AT") or time.time() * 1000),
    }
    data_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")

    backend_js = LOCAL_BACKEND_JS if MODE == "local" else ARTIFACT_BACKEND_JS
    html = (HTML_TEMPLATE
            .replace("__DATA_JSON__", data_json)
            .replace("__BACKEND_JS__", backend_js))

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open("%s.%d.tmp" % (out_path, os.getpid()), "w", encoding="utf-8") as fh:
        fh.write(html)
    os.replace("%s.%d.tmp" % (out_path, os.getpid()), out_path)  # someone may be grading on it

    n_posters = sum(1 for f in films if f["poster"])
    print("wrote %s [mode=%s] (%d cards, %d with posters, %d bytes of embedded data)"
          % (out_path, MODE, len(films), n_posters, len(data_json)))


def unscored(rec):
    """A films.jsonl record shaped like a scores.json entry, for a graded film
    that isn't a candidate any more (i.e. it was promoted to a seed)."""
    names = lambda k: [n for _, n in rec.get(k) or []]
    return {
        "slug": rec["slug"], "title": rec.get("title") or rec["slug"],
        "year": rec.get("year"), "score": None,
        "channels": {"g": 0, "t": 0, "p": 0, "q": 0}, "pop_adj": None,
        "rating": rec.get("rating"), "rating_count": rec.get("rating_count"),
        "genres": names("genres"), "mini_themes": names("mini_themes"),
        "directors": names("directors"), "cast": names("cast")[:6],
        "cast_billed": rec.get("cast_billed"),
        "via_seeds": [], "shared_tokens": [], "via_people": [],
        "imdb": rec.get("imdb"), "tmdb": rec.get("tmdb"),
        "synopsis": rec.get("synopsis"), "runtime": rec.get("runtime"),
        "poster": rec.get("poster"),
    }


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Cinescope</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo:wght@400;500;600;700&family=Cinzel:wght@600;700;900&family=Oswald:wght@400;500;600;700&display=swap">
<style>
/* ---- tokens: a studio-ident black. Chrome for titles, one phosphor green
   for "for"; everything "against" stays in silver. One palette in both themes. ---- */
:root{
  --bg:#050505; --ink:#f3f0e8; --mute:#8b877e; --line:#232220; --fill:#0f0f0e; --fill2:#1d1c1a;
  --acc:#2ee88a; --on-acc:#02130a; --acc-soft:rgb(46 232 138/.12); --glow:0 0 18px rgb(46 232 138/.45);
  --shade:rgb(0 0 0/.7);
  --chrome:linear-gradient(180deg,#ffffff 0%,#e4e7eb 34%,#8d949e 49%,#2b2f35 51%,#aab1ba 66%,#f2f4f6 100%);
  --silver:linear-gradient(180deg,#fafafa,#c9ccd1 48%,#9ba1a9 52%,#e6e8eb);
  --font:Archivo,system-ui,-apple-system,"Segoe UI",sans-serif;
  --title:Cinzel,"Trajan Pro",Georgia,serif;
  --bill:Oswald,"Arial Narrow",Impact,sans-serif;
  --ease:cubic-bezier(.2,.7,0,1); --t1:110ms; --t2:220ms; --t3:380ms;
  color-scheme:dark;
}
@view-transition{navigation:auto}
::view-transition-old(root),::view-transition-new(root){animation-duration:.22s}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 var(--font);
  font-variant-numeric:tabular-nums;overflow-x:clip;-webkit-font-smoothing:antialiased}
button{font:inherit;color:inherit;background:none;border:0;padding:0;cursor:pointer}
button:focus-visible,input:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
img{max-width:100%;display:block}
.kbd{display:inline-grid;place-items:center;min-width:20px;height:20px;padding:0 4px;font-size:12px;
  font-weight:600;color:var(--mute);border:1px solid var(--line);border-radius:4px;line-height:1}

/* ---- header ---- */
header{position:sticky;top:0;z-index:20;background:color-mix(in srgb,var(--bg) 90%,transparent);
  backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);border-bottom:1px solid var(--line)}
.hrow{display:flex;align-items:center;gap:8px;padding:10px max(16px,3vw);min-height:56px}
.mark{display:flex;align-items:center;gap:8px;font-weight:800;font-size:18px;letter-spacing:-.03em;margin-right:10px}
.mark i{width:14px;height:14px;border-radius:50%;background:var(--acc);position:relative;flex:none}
.mark i::after{content:"";position:absolute;inset:4px;border-radius:50%;background:var(--bg)}
.pick{white-space:nowrap;flex:none;display:flex;align-items:center;gap:6px;height:36px;padding:0 12px;
  border-radius:18px;background:var(--fill);font-weight:600;font-size:14px;transition:background var(--t1)}
.pick:hover{background:var(--fill2)}
.pick small{color:var(--mute);font-weight:500;font-size:13px}
.pick svg{width:10px;height:10px;opacity:.6}
.pick.static{cursor:default}.pick.static:hover{background:var(--fill)}
.sp{flex:1}
.ghostbtn{height:36px;padding:0 10px;border-radius:18px;display:flex;align-items:center;gap:8px;color:var(--mute);font-size:13px}
.ghostbtn:hover{background:var(--fill)}
.plink{text-decoration:none;color:var(--ink);font-weight:600}
.pop .opt[disabled]{opacity:.5}
.undoi{flex:none;width:36px;height:36px;display:grid;place-items:center;padding:0;background:none;border:1px solid var(--line);border-radius:50%;color:var(--ink);cursor:pointer;transition:border-color .15s,color .15s,opacity .15s}
.undoi svg{width:17px;height:17px;transition:transform .25s}
.undoi:hover:not(:disabled){border-color:var(--acc);color:var(--acc)}.undoi:hover:not(:disabled) svg{transform:rotate(-40deg)}
.undoi:disabled{opacity:.3;cursor:default}
.inpools{background:none;border:0;padding:0;color:var(--mute);text-decoration:underline;cursor:pointer;font:inherit}
.inpools:hover{color:var(--ink)}
.recut{flex:none;display:flex;align-items:center;gap:8px;height:36px;padding:0 14px;border-radius:18px;
  background:var(--ink);color:var(--bg);font-weight:600;font-size:14px;transition:transform var(--t1)}
.recut:active{transform:scale(.97)}
.recut .ct{background:var(--acc);color:var(--on-acc);border-radius:9px;min-width:18px;height:18px;font-size:12px;
  display:grid;place-items:center;padding:0 5px}
.recut .ring{width:16px;height:16px}
.avatar{flex:none;width:36px;height:36px;border-radius:50%;background:var(--fill);font-weight:700;font-size:14px}
.vsw{flex:none;display:inline-flex;height:32px;border:1px solid var(--line);border-radius:16px;padding:2px;background:var(--bg)}
.vsw button{border:0;background:none;border-radius:13px;padding:0 13px;font:600 12px/1 var(--bill);letter-spacing:.12em;text-transform:uppercase;color:var(--mute);cursor:pointer;white-space:nowrap}
.vsw button:hover{color:var(--ink)}.vsw button.on{background:var(--acc-soft);color:var(--acc)}
.tabrow{display:flex;align-items:center;gap:14px;height:43px;padding-right:max(16px,3vw)}
.tabs{flex:1;display:flex;gap:22px;padding:0 max(16px,3vw);position:relative;overflow-x:auto;scrollbar-width:none}
.tabs button{padding:10px 0 12px;font-weight:600;font-size:14px;color:var(--mute);white-space:nowrap;transition:color var(--t1)}
.tabs button.on{color:var(--ink)}
.tabs button span{font-weight:500;margin-left:5px}
.tabs .bar{position:absolute;bottom:-1px;height:2px;background:var(--ink);
  transition:left var(--t2) var(--ease),width var(--t2) var(--ease)}
.chips{display:flex;gap:6px;flex-wrap:wrap;padding:0 max(16px,3vw) 10px}
.chip{height:28px;padding:0 10px;border-radius:14px;background:var(--fill);font-size:13px;font-weight:500;display:flex;align-items:center;gap:6px}
.chip::after{content:"\00d7";color:var(--mute)}

/* ---- recut panel: grid-rows trick animates to its natural height ---- */
.rc{display:grid;grid-template-rows:0fr;transition:grid-template-rows var(--t3) var(--ease)}
.rc.open{grid-template-rows:1fr;border-top:1px solid var(--line)}
.rc>div{overflow:hidden}
.rc .in{padding:14px max(16px,3vw) 16px;display:grid;gap:10px}
.rc .top{display:flex;gap:12px;align-items:baseline;flex-wrap:wrap}
.rc .top b{font-weight:700;font-size:16px}
.rc .top .ln{color:var(--mute);font-size:13px;flex:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.rc .top button{font-size:13px;font-weight:600;color:var(--mute)}
.rc .top button:hover{color:var(--ink)}
.rc .err{color:var(--ink);font-weight:600;font-size:14px}
.rc pre{margin:0;max-height:220px;overflow:auto;background:var(--fill);border-radius:6px;padding:10px 12px;
  font:12px/1.55 ui-monospace,Menlo,monospace;color:var(--mute);white-space:pre-wrap}
.st{display:grid;gap:6px;font-size:12px;color:var(--mute)}
.st i{height:4px;background:var(--fill2);border-radius:2px;overflow:hidden;display:block}
.st i::after{content:"";display:block;height:100%;width:var(--w,0%);background:var(--ink);transition:width .4s var(--ease)}
.st.now{color:var(--ink);font-weight:600}
.st.now i::after{background:var(--acc);animation:breathe 1.2s ease-in-out infinite alternate}
@keyframes breathe{from{opacity:.55}}

/* ---- popovers, palette, help ---- */
.pop{position:fixed;z-index:40;min-width:260px;max-width:min(380px,calc(100vw - 32px));max-height:70vh;overflow:auto;
  background:var(--bg);border:1px solid var(--line);border-radius:14px;box-shadow:0 18px 50px -12px var(--shade);padding:6px;
  opacity:0;transform:translateY(-6px) scale(.98);transform-origin:top left;pointer-events:none;
  transition:opacity var(--t1),transform var(--t2) var(--ease)}
.pop.open{opacity:1;transform:none;pointer-events:auto}
.pop h6{margin:8px 10px 4px;font-size:12px;font-weight:600;color:var(--mute)}
.pop .hint{margin:4px 10px 8px;font-size:13px;color:var(--mute)}
.pop a.opt.new{text-decoration:none;color:inherit;border-top:1px solid var(--line);margin-top:4px}
.pop .dot.plus{width:16px;height:16px;display:grid;place-items:center;font:700 13px/1 var(--font);color:var(--acc);background:none;border:1px solid var(--acc)}
.pop code{font:12px ui-monospace,Menlo,monospace;background:var(--fill);padding:1px 5px;border-radius:4px;color:var(--ink)}
.opt{display:flex;width:100%;text-align:left;align-items:center;gap:10px;padding:9px 10px;border-radius:9px;min-height:44px}
.opt:hover,.opt.hl{background:var(--fill)}
.opt .l{flex:1}
.opt .l b{display:block;font-weight:600;font-size:14px}
.opt .l em{font-style:normal;color:var(--mute);font-size:13px}
.opt .c{color:var(--mute);font-size:13px}
.opt .dot{width:8px;height:8px;border-radius:50%;flex:none}
.opt.on .dot{background:var(--acc)}
.opt .tick{width:16px;height:16px;border-radius:4px;border:1.5px solid var(--line);flex:none;display:grid;place-items:center}
.opt.on .tick{background:var(--ink);border-color:var(--ink)}
.opt.on .tick::after{content:"";width:7px;height:4px;border:2px solid var(--bg);border-top:0;border-right:0;transform:rotate(-45deg) translate(1px,-1px)}
.scrim{position:fixed;inset:0;z-index:39;pointer-events:none;transition:background var(--t2)}
.scrim.open{pointer-events:auto}
.scrim.dim{background:rgb(0 0 0/.35)}
.pal{left:50%;top:12vh;transform:translate(-50%,-8px) scale(.98);width:min(560px,calc(100vw - 32px));max-width:none;padding:0}
.pal.open{transform:translate(-50%,0)}
.pal input{width:100%;border:0;border-bottom:1px solid var(--line);background:none;font:500 18px var(--font);padding:16px 18px;color:var(--ink);outline:none}
.pal .list{max-height:52vh;overflow:auto;padding:6px}
.help{left:50%;top:10vh;transform:translate(-50%,-8px) scale(.98);width:min(640px,calc(100vw - 32px));max-width:none;padding:20px 22px}
.help.open{transform:translate(-50%,0)}
.help h2{margin:0 0 12px;font-size:22px;font-weight:800;letter-spacing:-.02em}
.help .g2{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.help h3{margin:0 0 6px;font-size:14px}
.help .k{display:grid;grid-template-columns:3.6em minmax(0,1fr);gap:8px;padding:5px 0;border-top:1px solid var(--line);font-size:13.5px;align-items:center}
.help .k b.pos{color:var(--acc)}
.help p{font-size:13.5px;color:var(--mute);margin:12px 0 0}
.help p b{color:var(--ink)}

/* ---- main ---- */
main{padding:0 max(16px,3vw) 80px}
.enter>*{animation:rise var(--t3) var(--ease) both}
@keyframes rise{from{opacity:0;transform:translateY(10px)}}
.ps{container-type:inline-size;position:relative;aspect-ratio:2/3;background:var(--fill);overflow:hidden;border-radius:4px}
.ps::before{content:attr(data-i);position:absolute;inset:0;display:grid;place-items:center;font-weight:800;
  font-size:42cqi;color:var(--fill2)}
.ps img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;opacity:0;transform:scale(1.02);
  transition:opacity var(--t3) var(--ease),transform .7s var(--ease)}
.ps img.ok{opacity:1;transform:none}

/* ---- grade: one film at a time ---- */
.hud{padding-top:16px;display:grid;grid-template-columns:repeat(5,minmax(0,1fr)) auto;gap:4px}
.hud div{background:var(--fill);border-radius:5px;padding:6px 8px;display:grid}
.hud b{font-weight:800;font-size:20px;line-height:1.1}
.hud small{font-size:12px;color:var(--mute);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.hud .pos b{color:var(--acc)}
.hud .rate{background:none;text-align:right}
.stage{position:relative;padding-top:clamp(18px,2.5vw,32px)}
.focus{display:grid;grid-template-columns:minmax(0,4fr) minmax(0,7fr);gap:clamp(20px,4vw,52px);align-items:start;background:var(--bg)}
.focus .ps{border-radius:6px;width:100%;max-width:400px;justify-self:end}
.focus .ps img{transition:none}
.fhd{display:flow-root}.tools{float:right;position:relative;z-index:6;display:grid;justify-items:end;gap:8px;margin:0 0 12px 24px}
.cast{margin:-4px 0 12px;font-size:15px;font-weight:600}
.flt{position:relative}.fbtn{display:flex;align-items:center;gap:7px;height:34px;padding:0 14px;border:1px solid var(--line);border-radius:17px;font:600 12px/1 var(--bill);letter-spacing:.12em;text-transform:uppercase;color:var(--mute)}
.fbtn:hover,.fbtn[aria-expanded=true]{color:var(--ink);border-color:#4a4844}.fbtn.on{border-color:var(--acc);color:var(--ink)}.fbtn b{display:grid;place-items:center;min-width:17px;height:17px;border-radius:9px;background:var(--acc);color:var(--on-acc);font-size:11px;letter-spacing:0}
.fbtn svg{width:10px;height:10px;opacity:.6;transition:transform .2s}.fbtn[aria-expanded=true] svg{transform:rotate(180deg)}
.fbody{position:absolute;right:0;top:calc(100% + 8px);z-index:6;width:min(330px,calc(100vw - 32px));padding:4px 16px 16px;background:#0b0b0a;border:1px solid var(--line);border-radius:6px;box-shadow:0 18px 40px rgb(0 0 0/.7);text-align:left}
.empty .fbody{right:auto;left:0}.fbody h6{margin:14px 0 8px;font:600 11px/1.2 var(--bill);letter-spacing:.18em;text-transform:uppercase;color:var(--mute)}.fbody h6 small{font:400 12px var(--font);letter-spacing:0;text-transform:none;margin-left:6px}
.decs{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px}.decs button{display:flex;justify-content:space-between;align-items:baseline;gap:6px;padding:8px 10px;border:1px solid var(--line);border-radius:4px;font:600 13px/1.2 var(--bill);letter-spacing:.04em}.decs small{font:400 11px var(--font);letter-spacing:0;color:var(--mute)}
.decs button:hover:not(:disabled){border-color:#4a4844}.decs button.on{border-color:var(--acc);background:var(--acc-soft);color:var(--acc)}.decs button:disabled{opacity:.35;cursor:default}
.linkbtn{margin-top:14px;font-size:13px;color:var(--acc);text-decoration:underline;text-underline-offset:3px}
.lhead{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:12px 24px;max-width:860px;padding-top:20px}.lhead .intro{margin:0;flex:1 1 320px}.lhead .cut{flex:none}.lhead+.list{padding-top:12px}.lvl{color:var(--ink)}.lvl.pos{color:var(--acc)}
.recut.ready{box-shadow:var(--glow)}
.cut{display:inline-flex;border:1px solid var(--line);border-radius:18px;padding:2px;overflow:visible}
.cut button{padding:6px 13px;border-radius:16px;font:600 12px/1.2 var(--bill);letter-spacing:.1em;text-transform:uppercase;color:var(--mute);white-space:nowrap}
.cut button:hover{color:var(--ink)}.cut button.on{background:var(--acc-soft);color:var(--acc)}
.stamp{position:absolute;left:12px;bottom:12px;z-index:2;background:var(--ink);color:var(--bg);font-weight:700;font-size:15px;padding:8px 12px;border-radius:4px}
.stamp.pos{background:var(--acc);color:var(--on-acc)}
.side{display:grid;gap:14px;align-content:start}
.kick{font-size:13px;color:var(--mute);margin:0 0 8px;display:flex;gap:12px;flex-wrap:wrap}
.kick b{color:var(--ink);font-weight:600}
.kick .tag{background:var(--fill);color:var(--ink);border-radius:3px;padding:0 6px;font-weight:600}
h1.t{font-weight:800;font-size:clamp(32px,4.8vw,60px);line-height:1;letter-spacing:-.035em;margin:0 0 12px;text-wrap:balance}
.meta{font-size:15px;color:var(--mute);margin:0 0 12px}
.meta b{color:var(--ink);font-weight:600}
.syn{font-size:16px;line-height:1.5;max-width:58ch;margin:0 0 12px;display:-webkit-box;-webkit-line-clamp:4;-webkit-box-orient:vertical;overflow:hidden}
.why{font-size:14px;color:var(--mute);margin:0;max-width:62ch}
.why summary{cursor:pointer;list-style:none;display:inline-flex;gap:6px;font-weight:600;color:var(--ink)}
.why summary::-webkit-details-marker{display:none}
.why summary::after{content:"+";color:var(--mute);font-weight:500}
.why[open] summary::after{content:"\2212"}
.why .body{padding-top:10px;display:grid;gap:8px}
.why .body b{color:var(--ink);font-weight:600}
.chan{display:grid;grid-template-columns:4.5em minmax(0,1fr) 2.5em;gap:10px;align-items:center;font-size:13px}
.chan i{height:4px;background:var(--fill2);border-radius:2px;display:block;overflow:hidden}
.chan i::after{content:"";display:block;height:100%;width:var(--w);background:var(--ink)}
.links{display:flex;gap:12px;font-size:13px}
.links a{color:var(--mute)}

/* the compass: key 1 = seen or not, key 2 = for / against / strongly either */
.cp{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.1fr) minmax(0,1fr);grid-template-areas:". u ." "l c r" ". d .";
  gap:6px;border-top:2px solid var(--ink);padding-top:14px}
.cp button,.cp .c{min-height:52px;border-radius:6px;background:var(--fill);display:flex;flex-direction:column;align-items:center;
  justify-content:center;gap:2px;padding:6px 8px;text-align:center;transition:background var(--t1),color var(--t1),transform var(--t1)}
.cp button b{font-weight:700;font-size:16px;line-height:1.15}
.cp button small{font-size:12px;color:var(--mute);font-weight:500}
.cp button:hover{background:var(--ink);color:var(--bg)}
.cp button:hover small{color:inherit;opacity:.7}
.cp button.pos:hover{background:var(--acc);color:var(--on-acc)}
.cp button:active{transform:scale(.97)}
.cp .l{grid-area:l}.cp .r{grid-area:r}.cp .u{grid-area:u}.cp .d{grid-area:d}
.cp .c{grid-area:c;background:none;border:1.5px solid var(--line);font-weight:700;font-size:15px}
.cp .c small{font-weight:500;font-size:12px;color:var(--mute)}
.cp.armed .c{border-color:var(--ink);background:var(--ink);color:var(--bg)}
.cp.armed .c small{color:inherit;opacity:.7}
.cp .off{background:none;border:1.5px dashed var(--line);pointer-events:none}
.cp .off b{font-weight:500;font-size:13px;color:var(--mute)}
.cp.armed button{animation:pop .22s var(--ease) both}
@keyframes pop{from{transform:scale(.94);opacity:.4}}
.last{display:grid;grid-template-columns:40px minmax(0,1fr) auto;gap:12px;align-items:center;margin-top:12px;padding:10px 12px;
  background:var(--fill);border-radius:6px}
.last .ps{border-radius:3px}
.last .tt b{display:block;font-weight:700;font-size:14px;line-height:1.2;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.last .tt span{font-size:13px;color:var(--mute)}
.last .tt em{font-style:normal;font-weight:600;color:var(--ink)}
.last .tt em.pos{color:var(--acc)}
.ladder{display:flex;gap:3px;align-items:center}
.ladder i{width:14px;height:6px;border-radius:2px;background:var(--fill2);transition:background var(--t1),transform var(--t2) var(--ease)}
.ladder i.on{background:var(--ink)}.ladder i.on.pos{background:var(--acc)}
.ladder i.cur{transform:scaleY(1.9)}.ladder i.nv{width:8px}
.adj{display:flex;gap:4px;margin-left:8px}
.adj button{width:28px;height:28px;border-radius:4px;background:var(--bg);font-weight:700;font-size:13px}
.adj button:hover{background:var(--ink);color:var(--bg)}
.bump{animation:bump .3s var(--ease)}
@keyframes bump{40%{transform:scale(1.015)}}
.echo{font-size:13px;color:var(--mute);margin:8px 0 0;min-height:20px}
.echo b{color:var(--acc);font-weight:600}.echo b.neg{color:var(--ink)}
@keyframes up{from{transform:translateX(40px);opacity:0}}

/* ---- reel: poster sheet ---- */
.sheet{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:28px 18px;padding-top:24px}
.tile{text-align:left;display:grid;gap:8px;align-content:start;transition:transform var(--t2) var(--ease);animation:rise var(--t3) var(--ease) both}
.tile:hover{transform:translateY(-3px)}
.tile .cap{display:flex;gap:8px;align-items:baseline}
.tile .cap span{font-size:12px;color:var(--mute)}
.tile .cap b{font-weight:700;font-size:14px;line-height:1.25;flex:1}
.tile .vb{position:absolute;left:6px;top:6px;z-index:2;background:var(--ink);color:var(--bg);font-weight:600;font-size:12px;padding:3px 7px;border-radius:3px}
.tile .vb.pos{background:var(--acc);color:var(--on-acc)}
.tile.dim{opacity:.45}

/* ---- sort ---- */
.intro{margin:24px 0 18px;color:var(--mute);max-width:66ch}
.cols{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:14px}
.col{display:grid;align-content:start;gap:2px}
.col h3{font-weight:800;font-size:20px;line-height:1.1;margin:0;padding:10px 0 2px;border-top:2px solid var(--ink);display:flex;justify-content:space-between;align-items:baseline}
.col h3 small{font-weight:500;font-size:13px;color:var(--mute)}
.col.pos h3{border-top-color:var(--acc)}
.col .keys{font-size:12px;color:var(--mute)}
.lv{font-size:12px;color:var(--mute);padding:10px 0 4px;display:flex;justify-content:space-between;gap:8px}
.lv b{color:var(--ink);font-weight:600}
.it{display:grid;grid-template-columns:30px minmax(0,1fr);gap:10px;align-items:center;padding:5px 6px;border-radius:5px;text-align:left;transition:background var(--t1)}
.it:hover{background:var(--fill)}
.it.sel{background:var(--ink);color:var(--bg)}
.it b{font-weight:600;font-size:14px;line-height:1.2;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.it .ps{border-radius:2px}
.it.moved{animation:moved .5s var(--ease)}
@keyframes moved{from{background:var(--acc-soft)}}
.nothing{font-size:13px;color:var(--mute);padding:6px 0}

/* ---- watchlist ---- */
.list{max-width:860px;padding-top:24px}
.li{display:grid;grid-template-columns:48px minmax(0,1fr) auto;gap:16px;align-items:center;padding:12px 0;border-bottom:1px solid var(--line)}
.li .tt b{font-weight:700;font-size:16px;line-height:1.2;display:block}
.li .tt em{font-style:normal;font-size:13px;color:var(--mute)}
.li .act{display:flex;gap:6px;align-items:center;flex-wrap:wrap;justify-content:flex-end}
.li{cursor:pointer;transition:background var(--t1)}
.li.moved{animation:moved .5s var(--ease)}
.pill{height:36px;padding:0 14px;border-radius:18px;background:var(--fill);font-weight:600;font-size:13px}
.pill:hover{background:var(--ink);color:var(--bg)}
.mini{display:flex;gap:4px}
.mini button{width:36px;height:36px;border-radius:5px;background:var(--fill);font-weight:700;font-size:15px}
.mini button:hover{background:var(--acc);color:var(--on-acc)}
.empty{padding:60px 0;color:var(--mute);font-size:15px;max-width:46ch}
.empty b{display:block;color:var(--ink);font-weight:700;font-size:22px;margin-bottom:6px}
.empty .row{display:flex;gap:8px;margin-top:18px}

.toast{position:fixed;left:50%;bottom:24px;z-index:60;transform:translate(-50%,20px);opacity:0;pointer-events:none;background:var(--ink);color:var(--bg);
  padding:12px 16px;border-radius:10px;font-size:14px;display:flex;gap:14px;align-items:center;
  transition:opacity var(--t2),transform var(--t2) var(--ease);max-width:calc(100vw - 32px)}
.toast.open{opacity:1;transform:translate(-50%,0);pointer-events:auto}
.toast button{font-weight:700;color:var(--acc)}


/* ===================== studio layer: late-90s production graphics ===================== */
body{background:radial-gradient(120% 70% at 50% -10%,#16181b 0%,#050505 55%) fixed,#050505}
body::after{content:"";position:fixed;inset:0;pointer-events:none;z-index:70;opacity:.07;mix-blend-mode:screen;
  background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='160' height='160'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E")}
header{background:rgb(5 5 5/.86);border-bottom:1px solid #1a1a1a;box-shadow:0 1px 0 rgb(255 255 255/.03)}
.chrome{background:var(--chrome);-webkit-background-clip:text;background-clip:text;color:transparent}
.mark{font:900 19px/1 var(--title);letter-spacing:.14em;gap:10px}
.mark span{background:var(--chrome);-webkit-background-clip:text;background-clip:text;color:transparent;
  filter:drop-shadow(0 1px 0 rgb(0 0 0/.8))}
.mark i{background:conic-gradient(from 200deg,#fff,#7d848e,#fff,#3a3f45,#fff);box-shadow:0 0 12px rgb(255 255 255/.25)}
.mark i::after{background:#050505}
.pick,.ghostbtn,.avatar{background:transparent;border:1px solid var(--line);font-family:var(--bill);text-transform:uppercase;letter-spacing:.1em;font-weight:500;font-size:13px}
.pick:hover,.ghostbtn:hover{background:var(--fill2)}
.pick small{font-family:var(--bill);letter-spacing:.08em;font-size:12px}
.avatar{font-size:15px}
.recut{background:var(--silver);color:#0a0a0a;font-family:var(--bill);text-transform:uppercase;letter-spacing:.14em;font-weight:600;font-size:13px;
  box-shadow:inset 0 1px 0 #fff,0 0 0 1px #000,0 6px 20px -8px rgb(255 255 255/.25)}
.recut .ct{box-shadow:var(--glow);font-family:var(--font);letter-spacing:0}
.tabs button{font-family:var(--bill);text-transform:uppercase;letter-spacing:.16em;font-weight:500;font-size:13px}
.tabs .bar{background:var(--silver);height:2px}
.chip{background:transparent;border:1px solid var(--line);font-family:var(--bill);text-transform:uppercase;letter-spacing:.1em;font-size:12px}
.kbd{border-color:#2c2b29;background:#0c0c0b}

/* billing block: condensed caps, wide tracking */
.kick,.meta,.hud small,.st,.lv,.col .keys,.links,.tile .cap span,.li .tt em,.rc .top .ln,.pop h6{
  font-family:var(--bill);text-transform:uppercase;letter-spacing:.14em;font-size:12px}
.meta{font-size:13px;letter-spacing:.12em;line-height:1.7}
.meta b{color:var(--ink)}
.kick .tag{background:transparent;border:1px solid var(--line)}
h1.t{font:900 clamp(30px,4.4vw,58px)/1.02 var(--title);letter-spacing:.02em;text-transform:uppercase;
  background:var(--chrome);-webkit-background-clip:text;background-clip:text;color:transparent;
  filter:drop-shadow(0 2px 0 rgb(0 0 0/.9)) drop-shadow(0 0 22px rgb(255 255 255/.08))}
.syn{color:#cfcbc2}
.why summary{font-family:var(--bill);text-transform:uppercase;letter-spacing:.14em;font-size:12px;font-weight:500}
.chan i::after{background:var(--silver)}

/* the poster sits in a projector beam */
.focus>div:first-child::before{content:"";position:absolute;inset:-12% -20% -8%;z-index:-1;pointer-events:none;
  background:radial-gradient(50% 45% at 50% 40%,rgb(255 255 255/.10),transparent 70%)}
.focus .ps{box-shadow:0 0 0 1px #2a2a2a,0 30px 80px -20px rgb(0 0 0/.9),0 0 60px -10px rgb(255 255 255/.08);border-radius:2px}
.ps{background:#0d0d0c;border-radius:2px}
.ps::before{font-family:var(--title);color:#1f1e1c}
.focus{background:transparent;isolation:isolate}

/* compass: black slabs, chrome on hover, green with glow for "for" */
.cp{border-top:1px solid #3a3936;position:relative}
.cp::before{content:"";position:absolute;left:0;right:0;top:-1px;height:1px;background:linear-gradient(90deg,transparent,#d9dde2,transparent)}
.cp button,.cp .c{background:#0c0c0b;border:1px solid #232220;border-radius:2px}
.cp button b{font-family:var(--bill);text-transform:uppercase;letter-spacing:.12em;font-weight:600;font-size:15px}
.cp button small{font-family:var(--font)}
.cp button:hover{background:var(--silver);color:#050505;border-color:#fff}
.cp button.pos b{color:var(--acc)}
.cp button.pos:hover{background:var(--acc);color:var(--on-acc);box-shadow:var(--glow)}
.cp button.pos:hover b{color:var(--on-acc)}
.cp .c{font-family:var(--title);font-weight:700;letter-spacing:.06em;text-transform:uppercase;font-size:14px;border-color:#2c2b29}
.cp.armed .c{background:var(--silver);color:#050505;border-color:#fff}
.cp .off{border:1px dashed #262523;background:transparent}
.cp .off b{font-family:var(--bill);letter-spacing:.1em;font-size:12px}

/* the tour's practice card stamps your verdict */
.stamp{background:transparent;color:var(--ink);border:3px solid currentColor;border-radius:2px;font:700 17px/1 var(--bill);
  text-transform:uppercase;letter-spacing:.16em;padding:9px 12px;transform:rotate(-6deg);left:16px;bottom:18px;
  background:rgb(5 5 5/.75);animation:slam .26s cubic-bezier(.3,1.6,.5,1) both}
.stamp.pos{background:rgb(5 5 5/.75);color:var(--acc);box-shadow:var(--glow);text-shadow:0 0 10px rgb(46 232 138/.6)}
@keyframes slam{from{transform:rotate(-6deg) scale(1.8);opacity:0}}
.last{background:#0c0c0b;border:1px solid #1e1d1b;border-radius:2px}
.last .tt b{font-family:var(--bill);text-transform:uppercase;letter-spacing:.1em;font-weight:600}
.ladder i{border-radius:0;background:#1f1e1c}
.ladder i.on{background:#d9dde2}.ladder i.on.pos{background:var(--acc);box-shadow:0 0 6px rgb(46 232 138/.6)}
.adj button{background:#161615;border-radius:2px}
.echo b{font-family:var(--bill);text-transform:uppercase;letter-spacing:.12em;font-weight:600}
.echo b.neg{color:#d9dde2}

/* scoreboard */
.hud div{background:transparent;border:1px solid #1c1b19;border-radius:2px;padding:8px 10px}
.hud b{font:600 26px/1 var(--bill);letter-spacing:.02em}
.hud .pos b{text-shadow:0 0 14px rgb(46 232 138/.5)}


/* reel sheet, sort, lists */
.tile .cap b{font-family:var(--bill);text-transform:uppercase;letter-spacing:.08em;font-weight:500;font-size:14px}
.tile .ps{box-shadow:0 0 0 1px #1f1e1c}
.tile:hover .ps{box-shadow:0 0 0 1px #fff,0 0 40px -10px rgb(255 255 255/.25)}
.tile .vb{background:#050505;border:1px solid #d9dde2;font-family:var(--bill);text-transform:uppercase;letter-spacing:.1em;border-radius:1px}
.tile .vb.pos{background:#050505;color:var(--acc);border-color:var(--acc);box-shadow:var(--glow)}
.col h3{font:900 18px/1.1 var(--title);text-transform:uppercase;letter-spacing:.06em;border-top:1px solid #d9dde2}
.col.pos h3{border-top-color:var(--acc);color:var(--acc)}
.it b{font-family:var(--bill);text-transform:uppercase;letter-spacing:.08em;font-weight:500}
.it.sel{background:var(--silver);color:#050505}
.li .tt b{font:700 17px var(--title);text-transform:uppercase;letter-spacing:.04em}
.li.sel{background:#141413;box-shadow:inset 3px 0 0 #d9dde2}
.pill,.mini button{background:transparent;border:1px solid var(--line);font-family:var(--bill);text-transform:uppercase;letter-spacing:.12em;border-radius:2px}
.pill:hover{background:var(--silver);color:#050505}
.empty b{font:900 26px var(--title);text-transform:uppercase;letter-spacing:.04em}
.rc .top b{font:700 15px var(--title);text-transform:uppercase;letter-spacing:.08em}
.st i{border-radius:0}.st i::after{background:#d9dde2}.st.now i::after{background:var(--acc);box-shadow:var(--glow)}
.pop{background:#0b0b0a;border-color:#262523;border-radius:4px}
.opt{border-radius:2px}
.help h2{font:900 22px var(--title);text-transform:uppercase;letter-spacing:.06em}
.toast{background:var(--silver);color:#050505;border-radius:2px;font-family:var(--bill);text-transform:uppercase;letter-spacing:.1em;font-size:13px}
.toast button{color:#006b37}

/* ---- opening ident: letterbox, beam, chrome wordmark. Once per session; any key skips. ---- */
#ident[hidden]{display:none}
#ident{position:fixed;inset:0;z-index:100;background:#000;display:grid;place-items:center;overflow:hidden;cursor:pointer}
#ident .beam{position:absolute;inset:-20%;background:conic-gradient(from 180deg at 50% 120%,transparent 0deg,rgb(255 255 255/.0) 160deg,rgb(255 255 255/.16) 178deg,rgb(255 255 255/.0) 196deg,transparent 360deg);
  animation:sweep 1.5s var(--ease) both}
#ident .word{position:relative;text-align:center}
#ident .word b{display:block;font:900 clamp(40px,9vw,120px)/1 var(--title);letter-spacing:.18em;padding-left:.18em;
  background:linear-gradient(100deg,transparent 30%,rgb(255 255 255/.95) 48%,transparent 56%) no-repeat,var(--chrome);
  background-size:250% 100%,100% 100%;background-position:150% 0,0 0;-webkit-background-clip:text;background-clip:text;color:transparent;
  animation:arrive 1.1s .2s var(--ease) both,glint 1s .6s ease-in-out both}
#ident .word span{display:block;margin-top:18px;font:500 13px var(--bill);letter-spacing:.5em;text-transform:uppercase;color:#9b978e;animation:fadein .6s .7s both}
#ident .bar{position:absolute;left:0;right:0;height:50%;background:#000;z-index:2;animation:open .6s .05s var(--ease) forwards}
#ident .bar.t{top:0;transform-origin:top}#ident .bar.b{bottom:0}
#ident.gone{animation:fadeout .35s 1.7s forwards}
@keyframes sweep{from{transform:rotate(-38deg);opacity:0}40%{opacity:1}to{transform:rotate(22deg);opacity:.4}}
@keyframes arrive{from{letter-spacing:.6em;opacity:0;filter:blur(6px)}to{letter-spacing:.18em;opacity:1;filter:none}}
@keyframes glint{to{background-position:-60% 0,0 0}}
@keyframes fadein{from{opacity:0;transform:translateY(6px)}}
@keyframes open{to{height:12%}}
@keyframes fadeout{to{opacity:0;visibility:hidden}}

/* ---- model picks, wildcards, re-rank toggle ---- */
.picks{margin-top:40px}
.picks h2{font:900 22px var(--title);text-transform:uppercase;letter-spacing:.06em;margin:0;padding-top:14px;border-top:1px solid #d9dde2;max-width:860px;display:flex;justify-content:space-between;align-items:baseline}
.picks h2 small{font:500 13px var(--bill);letter-spacing:.1em;color:var(--mute)}
.picks .intro{margin:10px 0 0}
.picks .list{padding-top:8px}
.li.pk .tt b{color:#cfcbc2}
@media (hover:hover){.li.pk .act{opacity:0;transition:opacity var(--t1)}.li.pk:hover .act,.li.pk.sel .act{opacity:1}}
.pill.pos{border-color:rgb(46 232 138/.45);color:var(--acc)}
.pill.pos:hover{background:var(--acc);color:var(--on-acc);box-shadow:var(--glow)}
.kick .tag.wild{border-color:var(--acc);color:var(--acc);box-shadow:var(--glow)}
.hud .rr{display:grid;text-align:right;padding:8px 10px;border:1px solid transparent;border-radius:2px;transition:border-color var(--t1)}
.hud .rr:hover{border-color:#2c2b29}
.hud .rr small::before{content:"";display:inline-block;width:6px;height:6px;border-radius:50%;background:#3a3936;margin-right:6px;vertical-align:1px}
.hud .rr.on small::before{background:var(--acc);box-shadow:var(--glow)}
.help .row{margin-top:16px}

/* ---- first-run tour ---- */
#tour[hidden]{display:none}
#tour{position:fixed;inset:0;z-index:90;display:grid;place-items:center;padding:16px;
  background:radial-gradient(80% 60% at 50% 35%,rgb(30 32 35/.75),rgb(0 0 0/.92));backdrop-filter:blur(6px);-webkit-backdrop-filter:blur(6px)}
.tv{width:min(880px,100%);max-height:calc(100vh - 32px);overflow:auto;display:grid;grid-template-columns:minmax(0,1.05fr) minmax(0,1fr);grid-template-rows:1fr auto;
  background:#0a0a09;border:1px solid #2a2927;box-shadow:0 40px 120px -20px #000,0 0 0 1px #000,inset 0 1px 0 rgb(255 255 255/.05)}
.tv.in{animation:tvin .5s var(--ease) both}
.tv.turn .tv-art>*,.tv.turn .tv-copy{animation:rise .38s var(--ease) both}
@keyframes tvin{from{opacity:0;transform:scale(.96) translateY(12px)}}
.tv-art{position:relative;min-height:360px;display:grid;place-items:center;padding:28px;overflow:hidden;border-right:1px solid #1c1b19;
  background:radial-gradient(60% 55% at 50% 45%,rgb(255 255 255/.07),transparent 70%),#070707}
.tv-copy{padding:34px 32px 10px}
.tv-step{margin:0 0 10px;font:500 12px var(--bill);letter-spacing:.3em;color:var(--mute)}
.tv-copy h2{margin:0 0 16px;font:900 clamp(24px,3vw,32px)/1.05 var(--title);text-transform:uppercase;letter-spacing:.04em;
  background:var(--chrome);-webkit-background-clip:text;background-clip:text;color:transparent;filter:drop-shadow(0 2px 0 #000)}
.tv-copy p{margin:0 0 12px;color:#cfcbc2;font-size:15px;line-height:1.55}
.tv-copy b{color:var(--ink)}
.tv-copy code{font:12px ui-monospace,Menlo,monospace;background:var(--fill2);padding:1px 5px}
.tv-nav{grid-column:1/-1;display:flex;align-items:center;gap:8px;padding:14px 18px;border-top:1px solid #1c1b19}
.tv-skip{font:500 12px var(--bill);letter-spacing:.16em;text-transform:uppercase;color:var(--mute)}
.tv-skip:hover{color:var(--ink)}
.tv-nav .dots{flex:1;display:flex;justify-content:center;gap:6px}
.tv-nav .dots button{width:18px;height:3px;background:#2c2b29;transition:background var(--t1),width var(--t2) var(--ease)}
.tv-nav .dots button.on{width:34px;background:var(--acc);box-shadow:var(--glow)}
.tv-nav .pill:disabled{opacity:.3;pointer-events:none}
/* step art */
.ta-reel{display:flex;gap:10px;transform:rotate(-8deg) scale(1.05)}
.ta-reel>div{width:84px;animation:reelin .7s calc(var(--i)*70ms) var(--ease) both}
.ta-reel>div:nth-child(even){margin-top:34px}
@keyframes reelin{from{opacity:0;transform:translateY(40px)}}
.ta-word{position:absolute;bottom:26px;left:0;right:0;text-align:center;font:900 30px var(--title);letter-spacing:.3em;padding-left:.3em;
  background:var(--chrome);-webkit-background-clip:text;background-clip:text;color:transparent;filter:drop-shadow(0 2px 0 #000);animation:fadein .6s .5s both}
.ta-keys{display:flex;gap:22px;justify-content:center}
.ta-keys.wrap{display:grid;grid-template-columns:repeat(3,auto);gap:22px 18px;align-items:start}
.kc{display:grid;justify-items:center;gap:10px;text-align:center}
.kc .cap{min-width:84px;height:84px;padding:0 14px;display:grid;place-items:center;font:600 34px var(--bill);color:var(--ink);
  background:linear-gradient(180deg,#1b1b1a,#0d0d0c);border:1px solid #33322f;border-radius:6px;
  box-shadow:inset 0 1px 0 rgb(255 255 255/.1),0 6px 0 #000,0 10px 24px -6px #000}
.ta-keys.wrap .cap{min-width:62px;height:62px;font-size:24px}
.kc.wide .cap{min-width:110px;font-size:18px;letter-spacing:.12em;text-transform:uppercase}
.kc small{font:500 12px var(--bill);letter-spacing:.16em;text-transform:uppercase;color:var(--mute);max-width:12em}
.kc.a1 .cap{animation:press 2.4s infinite}.kc.a2 .cap{animation:press 2.4s 1.2s infinite}
.kc.a1 small,.kc.a2 small{animation:lit 2.4s infinite}.kc.a2 small{animation-delay:1.2s}
@keyframes press{0%,40%,100%{transform:none}8%,22%{transform:translateY(4px);box-shadow:inset 0 1px 0 rgb(255 255 255/.1),0 2px 0 #000;border-color:var(--acc);color:var(--acc)}}
@keyframes lit{0%,40%,100%{color:var(--mute)}8%,22%{color:var(--ink)}}
.ta-two{display:grid;gap:18px;width:100%}
.ta-two h4,.ta-col h4{margin:0 0 6px;font:500 12px var(--bill);letter-spacing:.2em;text-transform:uppercase;color:var(--mute)}
.ta-two .cp{padding-top:8px}
.ta-two .cp button,.ta-two .cp .c{min-height:40px;pointer-events:none}
.ta-two .cp button b{font-size:12px}
.ta-try{display:grid;grid-template-columns:120px minmax(0,1fr);gap:18px;align-items:start;width:100%}
.ta-try .stamp{font-size:12px;padding:6px 8px;left:8px;bottom:10px}
.ta-t{display:block;font:700 16px var(--title);text-transform:uppercase;letter-spacing:.04em;margin-bottom:10px}
.ta-try .cp button,.ta-try .cp .c{min-height:44px}
.ta-try .cp button b{font-size:12px}
.ta-n{font:500 12px var(--bill);letter-spacing:.14em;text-transform:uppercase;color:var(--mute);margin:10px 0 0}
.ta-cols{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;width:100%}
.ta-col{border-top:1px solid #d9dde2;padding-top:8px;animation:rise .5s var(--ease) both}
.ta-col:nth-child(2){animation-delay:.08s}.ta-col:nth-child(3){animation-delay:.16s}
.ta-col.pos{border-top-color:var(--acc)}.ta-col.pos h4{color:var(--acc)}
.ta-col>small{display:block;font-size:11px;color:var(--mute);margin-bottom:8px}
.ta-li{display:grid;grid-template-columns:26px minmax(0,1fr);gap:8px;align-items:center;padding:4px 0;font:500 11px var(--bill);letter-spacing:.06em;text-transform:uppercase}
.ta-li span{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ta-recut{display:grid;gap:12px;width:100%;max-width:320px}
.ta-recut div{display:grid;grid-template-columns:110px minmax(0,1fr);gap:12px;align-items:center;font:500 12px var(--bill);letter-spacing:.16em;text-transform:uppercase;color:var(--mute)}
.ta-recut i{order:2;height:4px;background:#1f1e1c;display:block;overflow:hidden}
.ta-recut i::after{content:"";display:block;height:100%;background:var(--acc);box-shadow:var(--glow);animation:fill 3.6s calc(var(--i)*.5s) var(--ease) infinite}
@keyframes fill{0%{width:0}14%,100%{width:100%}}
.ta-hdr{display:flex;gap:8px;flex-wrap:wrap;justify-content:center;align-items:center}
.ta-flow{display:grid;gap:12px;width:100%;max-width:360px}
.ta-flow .fr{display:grid;grid-template-columns:22px minmax(0,1fr);gap:12px;align-items:start;animation:rise .45s calc(var(--i)*.12s) var(--ease) both}
.ta-flow .fr>em{font:600 13px/26px var(--bill);font-style:normal;color:var(--acc);text-align:center;border:1px solid var(--acc);border-radius:50%;width:24px;height:24px;line-height:22px;font-size:11px}
.ta-flow .mm{background:#0c0c0b;border:1px solid #262523;border-radius:4px;padding:10px 12px}
.ta-flow h6{margin:0 0 6px;font:500 10px var(--bill);letter-spacing:.2em;text-transform:uppercase;color:var(--mute)}
.ta-flow .r{display:flex;align-items:center;gap:8px;padding:5px 6px;border-radius:3px;font:500 12px var(--bill);letter-spacing:.1em;text-transform:uppercase;color:var(--mute)}
.ta-flow .r.on{color:var(--ink)}
.ta-flow .r .d{width:7px;height:7px;border-radius:50%;background:var(--acc)}
.ta-flow .r .d.p{width:14px;height:14px;background:none;border:1px solid var(--acc);color:var(--acc);display:grid;place-items:center;font-size:11px}
.ta-flow .r.new{color:var(--ink);border-top:1px solid #1f1e1c;margin-top:2px}
.ta-flow .glow{animation:hl 2.4s .6s infinite}
@keyframes hl{0%,60%,100%{background:transparent}15%,40%{background:var(--acc-soft);box-shadow:inset 2px 0 0 var(--acc)}}
.ta-type{font:400 13px var(--font);border:1px solid #2a2926;border-radius:3px;padding:6px 8px;color:var(--ink);white-space:nowrap;overflow:hidden}
.ta-type span{display:inline-block;overflow:hidden;vertical-align:bottom;border-right:2px solid var(--acc);animation:typing 3.2s .5s steps(36) infinite,caret .7s step-end infinite;max-width:100%}
.ta-type.short span{animation:typing4 2.4s .5s steps(4) infinite,caret .7s step-end infinite}
@keyframes typing{0%{width:0}55%,100%{width:36ch}}
@keyframes typing4{0%{width:0}40%,100%{width:4.2ch}}
@keyframes caret{50%{border-color:transparent}}
.ta-seeds{display:flex;gap:6px;align-items:flex-end;margin-top:8px}
.ta-seeds>div:not(.chips){width:30px;flex:none}
.ta-seeds .chips{display:flex;flex-wrap:wrap;gap:4px;margin-left:6px}
.ta-seeds .chips i{font:500 10px var(--font);font-style:normal;border:1px solid var(--acc);background:var(--acc-soft);border-radius:999px;padding:2px 7px}
.ta-seeds .chips i.no{border-color:#4a4844;background:none;text-decoration:line-through;color:var(--mute)}
.ta-cta{display:inline-block;background:var(--acc);color:var(--on-acc);font:700 11px var(--bill);letter-spacing:.16em;text-transform:uppercase;padding:7px 10px;border-radius:3px;box-shadow:var(--glow)}
.ta-bar{height:3px;background:#1f1e1c;margin-top:9px;overflow:hidden}
.ta-bar i{display:block;height:100%;background:var(--acc);animation:fill 3.6s 1s var(--ease) infinite}
.ta-opts{display:grid;grid-template-columns:1fr 1fr;gap:6px;margin-top:8px}
.ta-opts b{font:600 11px var(--bill);letter-spacing:.1em;text-transform:uppercase;border:1px solid #2a2926;border-radius:3px;padding:6px 8px}
.ta-opts b.on{border-color:var(--acc);background:var(--acc-soft)}
.ta-opts small{display:block;font:400 10px var(--font);letter-spacing:0;text-transform:none;color:var(--mute)}
.ta-flow .av{width:22px;height:22px;border-radius:50%;border:1px solid #3a3936;display:inline-grid;place-items:center;font:700 11px var(--font);color:var(--ink);flex:none}
.ta-swap{display:flex;align-items:center;gap:10px}
.ta-swap .av{width:30px;height:30px;font-size:13px}
.ta-swap .av.on{border-color:var(--acc);box-shadow:var(--glow)}
.ta-swap .arr{color:var(--acc)}
.ta-swap small{font:500 11px var(--bill);letter-spacing:.12em;text-transform:uppercase;color:var(--mute)}
.tol{margin:0 0 12px;padding:0;list-style:none;counter-reset:t}
.tol li{counter-increment:t;display:grid;grid-template-columns:22px minmax(0,1fr);gap:8px;margin:0 0 6px}
.tol li::before{content:counter(t);font:600 13px var(--bill);color:var(--acc)}
.tlink{color:var(--acc);text-decoration:none;font-weight:600;white-space:nowrap}
.tlink:hover{text-decoration:underline}
.ta-hdr .pick,.ta-hdr .avatar{display:flex;align-items:center;gap:6px;height:36px;padding:0 12px;animation:rise .4s var(--ease) both}
.ta-hdr .avatar{width:36px;justify-content:center;padding:0;border-radius:50%}
.ta-hdr>*:nth-child(2){animation-delay:.06s}.ta-hdr>*:nth-child(3){animation-delay:.12s}.ta-hdr>*:nth-child(4){animation-delay:.18s}.ta-hdr>*:nth-child(5){animation-delay:.24s}
@media (max-width:720px){.tv{grid-template-columns:minmax(0,1fr)}.tv-art{min-height:240px;border-right:0;border-bottom:1px solid #1c1b19}.tv-copy{padding:22px 20px 6px}}
@media (prefers-reduced-motion:reduce){#ident{display:none}}
@media (max-width:980px){.cols{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media (max-width:720px){
  .focus{grid-template-columns:110px minmax(0,1fr);gap:16px}
  .focus .syn,.focus .why,.focus .links{display:none}
  .focus .cpwrap{grid-column:1/-1}
  .ghostbtn .lbl,.pick small{display:none}
  .sheet{grid-template-columns:repeat(auto-fill,minmax(110px,1fr));gap:20px 12px}
  .hud{grid-template-columns:repeat(5,minmax(0,1fr))}.hud .rate{display:none}
  .help .g2{grid-template-columns:minmax(0,1fr)}
}
@media (max-width:480px){.hrow{gap:6px;flex-wrap:wrap}#b-cmd{display:none}#b-pool{max-width:170px;overflow:hidden}.tabs{overflow-x:auto}.tabs button{flex:none}.mark span{display:none}.recut .lbl{display:none}.cols{grid-template-columns:minmax(0,1fr)}}
@media (prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important;transition:none!important}}
</style>
</head>
<body>
<div id="ident" hidden><div class="beam"></div><div class="word"><b>CINESCOPE</b><span id="ident-sub">Now showing</span></div><div class="bar t"></div><div class="bar b"></div></div>
<header id="hdr">
  <div class="hrow">
    <div class="mark"><i></i><span>cinescope</span></div>
    <button class="pick" id="b-pool"></button>
    <a class="ghostbtn plink" id="b-pools" hidden>Pools</a>
    <button class="pick" id="b-genre"></button>
    <span class="sp"></span>
    <button class="ghostbtn" id="b-cmd" title="Jump to (⌘K)"><span class="lbl">Jump to</span><span class="kbd">⌘K</span></button>
    <button class="ghostbtn" id="b-help" title="Keys (?)"><span class="kbd">?</span></button>
    <button class="recut" id="b-recut" hidden></button>
    <button class="avatar" id="b-prof" aria-label="Switch profile"></button>
  </div>
  <div class="tabrow"><nav class="tabs" id="tabs"></nav><div class="vsw" id="views" role="group" aria-label="View" hidden></div></div>
  <div class="rc" id="rc"><div><div class="in" id="rc-in"></div></div></div>
  <div class="chips" id="chips"></div>
</header>

<main id="main"></main>

<div class="scrim" id="scrim"></div>
<div class="pop" id="pop"></div>
<div class="pop pal" id="pal"><input id="pal-q" placeholder="Pool, genre, profile, film…" autocomplete="off"><div class="list" id="pal-l"></div></div>
<div class="pop help" id="help"></div>
<div class="toast" id="toast"></div>
<div id="tour" hidden><div class="tv" role="dialog" aria-modal="true" aria-labelledby="tv-h">
  <div class="tv-art" id="tv-art"></div>
  <div class="tv-copy"><p class="tv-step" id="tv-step"></p><h2 id="tv-h"></h2><div id="tv-b"></div></div>
  <div class="tv-nav"><button class="tv-skip" data-a="tend">Skip tour</button><span class="dots" id="tv-dots"></span>
    <button class="pill" id="tv-prev" data-a="tprev">Back</button><button class="pill pos" id="tv-next" data-a="tnext">Next</button></div>
</div></div>

<script>
{
const DATA = __DATA_JSON__;
const SC = DATA.scale, HIT = SC.hit_min, MISS = SC.miss_max, DIS = SC.dislike_max;
const LOCAL = DATA.mode === 'local';
const IS_MIX = DATA.pool === 'mix';
const POOLS_URL = '/p/' + encodeURIComponent(DATA.profile) + '/pools';
// A pool can be renamed after this page was built; the server's list wins.
const titleOf = n => n === 'mix' ? 'Mix' : (((typeof S !== 'undefined' && S.profiles && livePools(true)) || DATA.pools).find(p => p.name === n) || {}).title || n;
const HERE = () => titleOf(DATA.pool);
const API = '/api/p/' + encodeURIComponent(DATA.profile);
const FILMS = DATA.films;
const BY = Object.fromEntries(FILMS.map(f => [f.slug, f]));
const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const rt = m => m ? (m >= 60 ? `${Math.floor(m/60)}h ${m%60}m` : `${m}m`) : '';

// ---- the grammar -----------------------------------------------------------
// key 1:  <- haven't seen   -> seen it
// key 2:  <- against   -> for   ^ strongly for   v strongly against
// after:  ^ v nudge the last verdict one rung (the next film is waiting on
//         <- or ->, so up/down are free). Landing rungs come from the
//         profile's scale, so "for" always lands on a hit.
const tip = t => { const [a, b] = String(t || '').split(' -- '); return [a.charAt(0).toUpperCase() + a.slice(1), b || '']; };
// Unseen "for" splits in two: at hit_min it's a likely fit you'd get to
// (like); above it you mean to watch it (watchlist). Both are hits.
const unseenLabel = i => i < HIT ? tip(SC.interest_tips[i])
  : i === HIT ? ['Like', 'looks like a fit, no commitment']
  : i === HIT + 1 ? ['Watchlist', 'I mean to watch this'] : ['Must see', 'top of the watchlist'];
const LADDER = {
  unseen: [['nv', ['Never', "don't show me things like this"]], ...[1,2,3,4,5].map(i => [i, unseenLabel(i)])],
  seen:   [1,2,3,4,5].map(i => [i, tip(SC.rating_tips[i])]),
};
const UP = Math.min(5, HIT + 1);
// Space: "maybe later" -- unseen, one rung under a hit. Not a yes, not a no;
// it trains lightly and keeps the film out of both lists.
const PASS = Math.max(MISS + 1, HIT - 1);
const LAND = {
  unseen: {ArrowLeft: MISS, ArrowRight: HIT, ArrowUp: UP, ArrowDown: 'nv'},
  seen:   {ArrowLeft: DIS,  ArrowRight: HIT, ArrowUp: UP, ArrowDown: 1},
};
const BUCKETS = [
  {k:'liked', t:'Seen & liked', side:'seen', keys:'→ →', pos:1, land:HIT, test:g => g.status==='seen' && g.rating >= HIT},
  {k:'watch', t:'Watchlist', side:'unseen', keys:'← ↑', pos:1, land:UP, test:g => g.status==='unseen' && g.interest > HIT},
  {k:'short', t:'Like', side:'unseen', keys:'← →', pos:1, land:HIT, test:g => g.status==='unseen' && g.interest === HIT},
  {k:'disliked', t:"Didn't like", side:'seen', keys:'→ ←', pos:0, land:DIS, test:g => g.status==='seen' && g.rating && g.rating < HIT},
  {k:'pass', t:'Not for me', side:'unseen', keys:'← ←', pos:0, land:MISS, test:g => g.status==='unseen' && (g.never || (g.interest && g.interest < HIT))},
];
const label = (side, lv) => { const r = LADDER[side].find(x => x[0] === lv); return r ? r[1][0] : ''; };
const isPos = (side, lv) => lv !== 'nv' && lv >= HIT;
const levelOf = g => g.status === 'seen' ? g.rating : (g.never ? 'nv' : g.interest);
const gradeFor = (side, lv) => side === 'seen' ? {status:'seen', rating:lv, interest:null, never:false}
  : lv === 'nv' ? {status:'unseen', never:true, interest:null, rating:null}
  : {status:'unseen', interest:lv, never:false, rating:null};

// slug -> {status, rating, interest, never, grade, ts}; `grade` is a pre-split star.
let grades = {};
function normalize(v){
  return {grade: v.grade ?? null, status: v.status ?? null, rating: v.rating ?? null,
          interest: v.interest ?? null, never: !!v.never, ts: v.ts ?? null,
          src: v.src ?? null, ms: v.ms ?? null, explore: !!v.explore};
}
const st = slug => grades[slug] || normalize({});
const done = g => (g.status === 'seen' && !!g.rating) || (g.status === 'unseen' && !!(g.interest || g.never));
const bucketOf = g => BUCKETS.find(b => b.test(g));

const DECADES = [[1940, 'Pre-1950'], ...[1950, 1960, 1970, 1980, 1990, 2000, 2010, 2020].map(y => [y, y + 's'])];
const S = {
  tab: 'grade', gems: false, decs: new Set(), fopen: false, love: false, skipped: new Set(), genres: new Set(), order: FILMS.map(f => f.slug),
  pending: null, pendingFor: null, last: null, echo: '', moved: new Set(), sel: null, wl: null,
  recut: null, history: [], times: [], lastWrite: 0, inflight: 0, profiles: null,
  shownFor: null, shownAt: 0, rerank: true, tour: null,
};
try{ S.rerank = localStorage.getItem('cinescope-rerank') !== '0'; }catch(e){}
try{ const c = JSON.parse(localStorage.getItem('cinescope-cuts:' + DATA.profile)) || {}; S.gems = !!DATA.gem_max && !!c.gems; S.decs = new Set((c.decs || []).filter(d => DECADES.some(x => x[0] === d))); }catch(e){}
try{ S.love = localStorage.getItem('cinescope-love') === '1'; }catch(e){}
const inGenre = f => !S.genres.size || f.genres.some(g => S.genres.has(g));
// Rare gems: only films few people have rated. Decades: only films from the
// ones picked. The reserve is extra stock for both.
const isGem = f => f.count > 0 && f.count < DATA.gem_max;
const decOf = f => +f.year > 0 ? Math.max(1940, Math.floor(f.year / 10) * 10) : null;
const inCut = f => (!S.gems || isGem(f)) && (!S.decs.size || S.decs.has(decOf(f))) && (S.gems || S.decs.size || !f.reserve);
const queue = () => S.order.map(s => BY[s]).filter(f => inGenre(f) && inCut(f) && !done(st(f.slug)));
const graded = () => FILMS.filter(f => done(st(f.slug)));
// Watchlist: unseen films you mean to watch, most wanted first.
// Like: unseen films you flagged as a likely fit, best model match first.
const byFit = (a, b) => (st(b.slug).interest - st(a.slug).interest) || ((b.score ?? -1) - (a.score ?? -1));
const watch = () => FILMS.filter(f => { const g = st(f.slug); return g.status === 'unseen' && g.interest > HIT; }).sort(byFit);
const shortlist = () => FILMS.filter(f => { const g = st(f.slug); return g.status === 'unseen' && g.interest === HIT; }).sort(byFit);
// Model picks: the model's own best guesses you haven't graded -- shown under
// the watchlist so discovery doesn't wait on the grading queue. Not yours
// until you press something.
const picks = () => FILMS.filter(f => inGenre(f) && inCut(f) && !f.triage && !f.explore && f.score != null && !done(st(f.slug)))
  .sort((a, b) => b.score - a.score).slice(0, 12);
const since = () => Object.values(grades).filter(g => g.ts && g.ts > DATA.built_at).length;

// ---- small renderers --------------------------------------------------------
function poster(f, extra){
  const img = f.poster ? `<img src="${esc(f.poster)}" alt="" decoding="async" ${extra || 'loading="lazy"'} onload="this.classList.add('ok')" onerror="this.remove()">` : '';
  return `<div class="ps" data-i="${esc(f.title.charAt(0))}">${img}</div>`;
}
function metaLine(f){
  const bits = [`<b>${esc(f.year)}</b>`];
  if(f.dirs.length) bits.push(esc(f.dirs.join(', ')));
  if(f.runtime) bits.push(rt(f.runtime));
  if(f.genres.length) bits.push(esc(f.genres.join(', ')));
  if(f.rating && !f.explore) bits.push(`★${esc(f.rating)}`);
  return bits.join(' · ');
}
function whyBlock(f){
  if(f.score == null) return `<p class="why">A seed now, promoted from an earlier reel.</p>`;
  if(f.explore) return `<p class="why"><b>Wildcard.</b> A film from just past the reel's cut, in a genre the reel is short on. Its score and crowd rating are hidden so your verdict is your own; wildcards test whether the model's cut is too narrow.</p>`;
  const lines = [];
  if(f.viaSeeds && f.viaSeeds.length) lines.push(`Reached from <b>${esc(f.viaSeeds.map(s => s[0]).join(', '))}</b>`);
  if(f.viaPeople && f.viaPeople.length) lines.push(`People: ${esc(f.viaPeople.slice(0,3).join(', '))}`);
  if(f.shared && f.shared.length) lines.push(`Shares ${esc(f.shared.slice(0,2).join('; ').replace(/-/g,' '))}`);
  const ch = [['Graph', f.g], ['Theme', f.t], ['People', f.p], ['Quality', f.q]].map(([l, v]) => {
    const pct = Math.round(Math.max(0, Math.min(1, (v || 0) / 1.25)) * 100);
    return `<div class="chan"><span>${l}</span><i style="--w:${pct}%"></i><span>${pct}</span></div>`;
  }).join('');
  return `<details class="why"><summary>Why this film</summary><div class="body">
    <div>Match <b>${f.score.toFixed(1)}</b>. ${lines.join('. ') || 'Theme match only'}.</div>${ch}</div></details>`;
}
function links(f){
  const a = [`<a href="https://letterboxd.com/film/${encodeURIComponent(f.slug)}/" target="_blank" rel="noopener">letterboxd</a>`];
  if(f.imdb) a.push(`<a href="https://www.imdb.com/title/${encodeURIComponent(f.imdb)}/" target="_blank" rel="noopener">imdb</a>`);
  return `<div class="links">${a.join('')}${poolsBtn(f.slug)}</div>`;
}
function compass(P = S.pending, attr = 'data-k'){
  const k = (cls, key, t, sub, pos) => `<button class="${cls}${pos ? ' pos' : ''}" ${attr}="${key}"><b>${esc(t)}</b><small>${esc(sub)}</small></button>`;
  if(!P) return `<div class="cp" id="cp">
    ${k('u off', '', '↑ then: strongly for', '')}
    ${k('l', 'ArrowLeft', "Haven't seen", '←')}
    <div class="c">Seen it?<small>Space: maybe later</small></div>
    ${k('r', 'ArrowRight', 'Seen it', '→')}
    ${k('d off', '', '↓ then: strongly against', '')}</div>`;
  const side = P === 'L' ? 'unseen' : 'seen', L = LAND[side];
  return `<div class="cp armed" id="cp">
    ${k('u', 'ArrowUp', label(side, L.ArrowUp), '↑', 1)}
    ${k('l', 'ArrowLeft', label(side, L.ArrowLeft), '←', 0)}
    <div class="c">${P === 'L' ? "Haven't seen" : 'Seen it'}<small>Esc to cancel</small></div>
    ${k('r', 'ArrowRight', label(side, L.ArrowRight), '→', 1)}
    ${k('d', 'ArrowDown', label(side, L.ArrowDown), '↓', 0)}</div>`;
}
// Undo names the film it will change, so it's never a guess.
const UNDO_ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/></svg>';
function undoBtn(){
  const h = S.history[S.history.length - 1], t = h ? `Undo ${esc(BY[h.slug].title)} (Z)` : 'Nothing to undo';
  return `<button class="undoi" id="b-undo" data-a="undo" title="${t}" aria-label="${t}" ${h ? '' : 'disabled'}>${UNDO_ICON}</button>`;
}
function paintUndo(){ const b = $('#b-undo'); if(b) b.outerHTML = undoBtn(); }
function lastVerdict(){
  const L = S.last;
  if(!L || !BY[L.slug]) return `<p class="echo" id="last" style="margin-top:12px">Your last verdict shows here. ↑ ↓ nudge it a rung without lifting your fingers.</p>`;
  const f = BY[L.slug], g = st(L.slug), lv = levelOf(g), side = L.side, rungs = LADDER[side];
  const idx = rungs.findIndex(r => r[0] === lv), pos = isPos(side, lv);
  const lad = rungs.map((r, i) => {
    const on = lv === 'nv' ? i === 0 : (r[0] !== 'nv' && i <= idx);
    return `<i class="${r[0] === 'nv' ? 'nv ' : ''}${on ? 'on' : ''}${i === idx ? ' cur' : ''}${pos ? ' pos' : ''}" title="${esc(r[1][0])}"></i>`;
  }).join('');
  return `<div class="last" id="last">${poster(f)}
    <span class="tt"><b>${esc(f.title)}</b><span>${side === 'seen' ? 'Seen' : 'Not seen'} · <em class="${pos ? 'pos' : ''}">${esc(label(side, lv))}</em> ${poolsBtn(f.slug) && '· ' + poolsBtn(f.slug)}</span></span>
    <span class="ladder">${lad}<span class="adj"><button data-k="nudge-down" aria-label="Lower">↓</button><button data-k="nudge-up" aria-label="Raise">↑</button></span></span></div>`;
}
function hud(){
  const c = Object.fromEntries(BUCKETS.map(b => [b.k, 0]));
  for(const f of FILMS){ const g = st(f.slug); if(done(g)){ const b = bucketOf(g); if(b) c[b.k]++; } }
  const t = S.times, mins = t.length > 1 ? (t[t.length-1] - t[0]) / 60000 : 0;
  const rate = mins > 0.2 ? Math.round((t.length - 1) / mins) : null;
  return `<div class="hud" id="hud">${BUCKETS.map(b => `<div class="${b.pos ? 'pos' : ''}"><b>${c[b.k]}</b><small>${b.t}</small></div>`).join('')}
    <button class="rate rr ${S.rerank ? 'on' : ''}" data-a="rerank" title="R toggles live re-rank: a strong verdict pulls look-alikes forward"><b>${rate ?? '–'}</b><small>per min · re-rank ${S.rerank ? 'on' : 'off'}</small></button></div>`;
}

// ---- header -----------------------------------------------------------------
const chev = `<svg viewBox="0 0 10 10"><path d="M1 3l4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.6"/></svg>`;
function renderHeader(){
  paintUndo();
  const switchable = LOCAL;
  const bp = $('#b-pool');
  $('#b-pools').hidden = !LOCAL; $('#b-pools').href = POOLS_URL;
  bp.innerHTML = `${esc(HERE())} <small>${queue().length} to grade</small>${switchable ? chev : ''}`;
  bp.classList.toggle('static', !switchable);
  $('#b-genre').innerHTML = `${S.genres.size ? (S.genres.size === 1 ? esc([...S.genres][0]) : S.genres.size + ' genres') : 'All genres'}${chev}`;
  $('#b-prof').textContent = DATA.profile.charAt(0).toUpperCase();
  $('#b-prof').title = DATA.profile;
  const rc = $('#b-recut');
  rc.hidden = !LOCAL;
  const fresh = S.recut && S.recut.done;
  rc.classList.toggle('ready', !!fresh);
  if(fresh) rc.innerHTML = '<span class="lbl">Open new reel</span><span class="ct">→</span>';
  else if(S.recut && S.recut.running){
    const p = Math.min(1, (S.recut.seg + .5) / 6);
    rc.innerHTML = `<svg class="ring" viewBox="0 0 16 16"><circle cx="8" cy="8" r="6" fill="none" stroke="currentColor" stroke-opacity=".25" stroke-width="2"/><circle cx="8" cy="8" r="6" fill="none" stroke="var(--acc)" stroke-width="2" stroke-dasharray="${(p*37.7).toFixed(1)} 40" transform="rotate(-90 8 8)"/></svg><span class="lbl">Recutting</span>`;
  } else {
    rc.innerHTML = `<span class="lbl">Recut</span><span class="ct">${since()}</span>`;
  }
  rc.title = fresh ? 'Your new reel is ready. Your verdicts are saved.' : S.recut && S.recut.running ? S.recut.step || 'Starting' : `${since()} new verdicts since this reel was cut. Recut retunes the weights, promotes seeds, re-crawls and rebuilds.`;
  const tabs = [['grade', 'Grade', queue().length], ['list', 'Watchlist', watch().length + shortlist().length],
    ['sort', 'Sort', graded().length], ['reel', 'Reel', FILMS.filter(f => inGenre(f) && inCut(f) && !f.triage).length]];
  $('#tabs').innerHTML = tabs.map(([k, l, c]) => `<button data-tab="${k}" class="${S.tab === k ? 'on' : ''}">${l}<span>${c}</span></button>`).join('') + `<span class="bar" id="tabbar"></span>`;
  requestAnimationFrame(placeBar);
  const vs = $('#views'); vs.hidden = !LOCAL;
  vs.innerHTML = [['card', 'Card', 'One film at a time'], ['web', 'Web', 'Find films through what this pool feels like'], ['wall', 'Wall', 'The same matches as a grid']].map(([v, l, t]) => `<button data-a="view" data-v="${v}" class="${v === 'card' && S.tab === 'grade' ? 'on' : ''}" aria-pressed="${v === 'card' && S.tab === 'grade'}" title="${t}">${l}</button>`).join('');
  $('#chips').innerHTML = [...S.genres].map(g => `<button class="chip" data-a="ungenre" data-g="${esc(g)}">${esc(g)}</button>`).join('');
  $('#chips').style.display = S.genres.size ? '' : 'none';
  document.title = `${HERE()} · cinescope`;
}
function placeBar(){ const on = document.querySelector('#tabs button.on'), b = $('#tabbar'); if(on && b){ b.style.left = on.offsetLeft + 'px'; b.style.width = on.offsetWidth + 'px'; } }

// ---- views ------------------------------------------------------------------
function renderMain(anim = true){
  const m = $('#main');
  m.innerHTML = (S.tab === 'sort' ? viewSort() : S.tab === 'list' ? viewList() : S.tab === 'reel' ? viewReel() : viewGrade());
  m.className = anim ? 'enter' : '';
  if(S.tab === 'grade') preload();
}
function preload(){ queue().slice(1, 4).forEach(f => { if(f.poster){ const i = new Image(); i.decoding = 'async'; i.src = f.poster; } }); }
function armFor(f){
  // A film marked seen/unseen but never scored comes up half-answered.
  if(S.pendingFor === f.slug) return;
  S.pendingFor = f.slug;
  const g = st(f.slug);
  S.pending = g.status === 'seen' ? 'R' : g.status === 'unseen' ? 'L' : null;
}
function filterBox(){
  const n = +S.gems + S.decs.size;
  const left = d => FILMS.filter(f => inGenre(f) && decOf(f) === d && (!S.gems || isGem(f)) && !done(st(f.slug))).length;
  const gems = DATA.gem_max ? `<h6>How well known</h6><span class="cut" role="group" aria-label="How well known">${[[1, 'Rare gems', `Only films rated by fewer than ${DATA.gem_max.toLocaleString()} people (G)`], [0, 'Any / all', 'Big films and small ones (G)']].map(([v, l, t]) => `<button data-a="gems" data-v="${v}" class="${+S.gems === v ? 'on' : ''}" aria-pressed="${+S.gems === v}" title="${t}">${l}</button>`).join('')}</span>` : '';
  const decs = `<h6>Decade <small>pick any number</small></h6><div class="decs">${DECADES.map(([d, l]) => { const c = left(d), on = S.decs.has(d); return `<button data-a="dec" data-v="${d}" class="${on ? 'on' : ''}" aria-pressed="${on}" ${c || on ? '' : 'disabled'}>${l}<small>${c}</small></button>`; }).join('')}</div>`;
  return `<div class="flt"><button class="fbtn ${n ? 'on' : ''}" data-a="filters" aria-expanded="${S.fopen}">Filters${n ? ` <b>${n}</b>` : ''}${chev}</button>${S.fopen ? `<div class="fbody">${gems}${decs}${n ? '<button class="linkbtn" data-a="nofilter">Clear filters</button>' : ''}</div>` : ''}</div>`;
}
function keepCuts(){ try{ localStorage.setItem('cinescope-cuts:' + DATA.profile, JSON.stringify({gems: S.gems, decs: [...S.decs]})); }catch(e){} }
// A filter deals again from the best match down. Skipped films wait at the end.
function redeal(){
  keepCuts();
  S.order = FILMS.map(f => f.slug).filter(s => !S.skipped.has(s)).concat([...S.skipped]);
  S.pending = null; S.pendingFor = null; S.echo = ''; S.moved = new Set(); renderHeader(); renderMain(false);
}
function setGems(on){ if(on !== S.gems && DATA.gem_max){ S.gems = on; redeal(); } }
// Going to one film by name, or getting it back, moves any filter hiding it.
function showIn(f){
  if(inCut(f)) return;
  if(!isGem(f)) S.gems = false;
  if(!S.decs.has(decOf(f))) S.decs.clear();
  if(!inCut(f)){ if(isGem(f)) S.gems = true; else S.decs = new Set([decOf(f)]); }
  keepCuts();
}
function focusCard(f, q){
  armFor(f);
  if(S.shownFor !== f.slug){ S.shownFor = f.slug; S.shownAt = Date.now(); }
  const g = st(f.slug), notes = [];
  if(f.explore) notes.push(`<span class="tag wild">Wildcard</span>`);
  if(IS_MIX) notes.push(`<span class="tag">${esc(titleOf(f.pool))}</span>`);
  if(f.triage) notes.push('from an earlier reel');
  if(g.grade && !g.status) notes.push(`earlier ${'★'.repeat(g.grade)}, before seen / unseen`);
  return `<section class="focus" id="focus">
    <div style="position:relative">${poster(f, 'fetchpriority="high"')}</div>
    <div class="side">
      <div class="fhd">
        <div class="tools">${filterBox()}${undoBtn()}</div>
        <p class="kick"><b>${q.length} to grade</b>${f.score != null && !f.explore ? `<span>match ${f.score.toFixed(1)}</span>` : ''}${notes.map(n => `<span>${n}</span>`).join('')}</p>
        <h1 class="t">${esc(f.title)}</h1>
        <p class="meta">${metaLine(f)}</p>
        ${f.cast.length ? `<p class="cast">With ${esc(f.cast.slice(0, 3).join(', '))}</p>` : ''}
        ${f.synopsis ? `<p class="syn">${esc(f.synopsis)}</p>` : ''}
        ${whyBlock(f)}
      </div>
      <div class="cpwrap"><div id="cpslot">${compass()}</div><div id="lastslot">${lastVerdict()}</div><p class="echo" id="echo">${S.echo}</p>${links(f)}</div>
    </div></section>`;
}
function viewGrade(){
  const q = queue();
  if(!FILMS.length) return `<div class="empty"><b>No films in this reel.</b>Run the pipeline for this pool first.</div>`;
  if(!q.length && (S.gems || S.decs.size)) return `<div class="empty"><b>None of these left.</b>You’ve graded every ${S.gems ? 'little-seen ' : ''}film${S.decs.size ? ' from ' + DECADES.filter(([d]) => S.decs.has(d)).map(x => x[1].toLowerCase()).join(', ') : ''}${S.genres.size ? ' in these genres' : ' in this reel'}. Recut for more, or change your filters.
    <div class="row">${filterBox()}<button class="pill" data-a="nofilter">Clear filters</button>${LOCAL ? '<button class="pill" data-a="recut">Recut now</button>' : ''}${undoBtn()}</div></div>`;
  if(!q.length) return `<div class="empty"><b>Reel graded.</b>Every film${S.genres.size ? ' in these genres' : ''} has a verdict. Sort the groups if you like, then recut for a fresh reel.
    <div class="row">${filterBox()}<button class="pill" data-tab="sort">Sort verdicts</button>${LOCAL ? '<button class="pill" data-a="recut">Recut now</button>' : ''}${undoBtn()}</div></div>`;
  return `${hud()}<div class="stage" id="stage">${focusCard(q[0], q)}</div>`;
}
function verdictTag(f){
  const g = st(f.slug);
  if(!done(g)) return '';
  const side = g.status, lv = levelOf(g);
  return `<span class="vb ${isPos(side, lv) ? 'pos' : ''}">${esc(label(side, lv))}</span>`;
}
function viewReel(){
  // The reel itself; graded films trailing from earlier reels live in Sort.
  const q = S.order.map(s => BY[s]).filter(f => inGenre(f) && inCut(f) && !f.triage);
  return `<div class="sheet">${q.map((f, i) => {
    const g = st(f.slug), dim = done(g) && !isPos(g.status, levelOf(g));
    return `<button class="tile ${dim ? 'dim' : ''}" data-a="tile" data-s="${esc(f.slug)}" style="animation-delay:${Math.min(i, 16) * 16}ms">
      <div style="position:relative">${poster(f)}${verdictTag(f)}</div>
      <span class="cap"><b>${esc(f.title)}</b><span>${esc(f.year)}</span></span></button>`;
  }).join('')}</div>`;
}
function viewSort(){
  const gr = graded();
  if(!gr.length) return `<div class="empty"><b>Nothing to sort yet.</b>Grade a few films with the arrow keys and they fall into four groups here.</div>`;
  const tiers = Object.keys(SC.seed_tiers).map(Number);
  const cols = BUCKETS.map(b => {
    const items = gr.filter(f => b.test(st(f.slug)));
    const rungs = [...LADDER[b.side]].reverse().filter(([lv]) => items.length && b.test(gradeFor(b.side, lv)));
    const body = rungs.map(([lv, [lab]]) => {
      const its = items.filter(f => levelOf(st(f.slug)) === lv);
      const seedRung = b.k === 'liked' && tiers.includes(lv);
      if(!its.length && !seedRung) return '';
      return `<div class="lv"><b>${esc(lab)}</b><span>${seedRung ? 'seed' : ''}</span></div>` + (its.length
        ? its.map(f => `<button class="it ${S.sel === f.slug ? 'sel' : ''} ${S.moved.has(f.slug) ? 'moved' : ''}" data-a="sel" data-s="${esc(f.slug)}">${poster(f)}<b>${esc(f.title)}</b></button>`).join('')
        : `<div class="nothing">Nothing yet. ↑ a liked film to seed it.</div>`);
    }).join('');
    return `<div class="col ${b.pos ? 'pos' : ''}"><h3>${b.t}<small>${items.length}</small></h3><span class="keys">${b.keys}</span>${body || '<div class="nothing">Empty</div>'}</div>`;
  }).join('');
  return `<p class="intro">Pick a film, then <span class="kbd">↑</span> <span class="kbd">↓</span> move it a rung and <span class="kbd">←</span> <span class="kbd">→</span> move it to the next group.${S.sel && poolsBtn(S.sel) ? ` ${poolsBtn(S.sel)} for the selected film.` : ''} Seen films on the seed rungs become seeds on the next recut.</p><div class="cols">${cols}</div>`;
}
function viewList(){
  const loved = watch(), items = S.love ? loved : [...loved, ...shortlist()], pk = S.love ? '' : pickSection();
  const sw = `<span class="cut" role="group" aria-label="Show">${[[0, 'Everything'], [1, 'Only ones I love']].map(([v, l]) => `<button data-a="love" data-v="${v}" class="${+S.love === v ? 'on' : ''}" aria-pressed="${+S.love === v}">${l}</button>`).join('')}</span>`;
  if(!items.length) return `<div class="lhead">${sw}</div><div class="list"><div class="empty">${S.love
    ? `<b>None you love yet.</b><span class="kbd">←</span> <span class="kbd">↑</span> on a film you haven't seen and mean to watch puts it here. So does <span class="kbd">↑</span> on anything you like in this list.`
    : `<b>Nothing here yet.</b><span class="kbd">←</span> <span class="kbd">→</span> on a film you haven't seen says you like the look of it. <span class="kbd">←</span> <span class="kbd">↑</span> puts it on your watchlist.`}</div></div>${pk}`;
  return `<div class="lhead"><p class="intro">${S.love ? 'Films you mean to watch, most wanted first.' : 'Films you haven’t seen: the ones you mean to watch first, then the ones you like the look of.'} Select one and press ↑ or ↓ to move it.</p>${sw}</div><div class="list">${items.map(f => {
    const g = st(f.slug), sel = S.sel === f.slug;
    const act = S.wl === f.slug
      ? `<span class="mini">${[1,2,3,4,5].map(i => `<button data-a="watched" data-i="${i}" data-s="${esc(f.slug)}" title="${esc(label('seen', i))}">${i}</button>`).join('')}</span>`
      : `${g.interest > HIT ? `<button class="pill" data-a="demote" data-s="${esc(f.slug)}">↓ Like</button>` : `<button class="pill" data-a="promote" data-s="${esc(f.slug)}">↑ Watchlist</button>`}<button class="pill" data-a="wopen" data-s="${esc(f.slug)}">Watched it</button>${LOCAL && livePools().length > 1 ? `<button class="pill" data-a="inpools" data-s="${esc(f.slug)}">Pools</button>` : ''}`;
    return `<div class="li ${sel ? 'sel' : ''} ${S.moved.has(f.slug) ? 'moved' : ''}" data-a="lsel" data-s="${esc(f.slug)}">${poster(f)}<span class="tt"><b>${esc(f.title)}</b><em><span class="lvl ${g.interest > HIT ? 'pos' : ''}">${esc(label('unseen', g.interest))}</span> · ${liMeta(f)}</em></span><span class="act">${act}</span></div>`;
  }).join('')}</div>${pk}`;
}
const liMeta = f => `${esc(f.year)} · ${esc(f.dirs.join(', '))}${f.runtime ? ' · ' + rt(f.runtime) : ''}${f.score != null && !f.explore ? ' · match ' + f.score.toFixed(0) : ''}${IS_MIX ? ' · ' + esc(titleOf(f.pool)) : ''}`;
function pickSection(){
  const ps = picks();
  if(!ps.length) return '';
  return `<section class="picks" id="picks"><h2>Model picks <small>${ps.length}</small></h2>
    <p class="intro">The model's best-scored films you haven't graded. Not on your list until you say so: select one and press <span class="kbd">→</span> to like, <span class="kbd">↑</span> for the watchlist, <span class="kbd">←</span> not for me.</p>
    <div class="list">${ps.map(f => {
      const sel = S.sel === f.slug;
      const act = S.wl === f.slug
        ? `<span class="mini">${[1,2,3,4,5].map(i => `<button data-a="watched" data-i="${i}" data-s="${esc(f.slug)}" title="${esc(label('seen', i))}">${i}</button>`).join('')}</span>`
        : `<button class="pill pos" data-a="pick" data-v="short" data-s="${esc(f.slug)}">→ Like</button><button class="pill pos" data-a="pick" data-v="watch" data-s="${esc(f.slug)}">↑ Watchlist</button><button class="pill" data-a="pick" data-v="no" data-s="${esc(f.slug)}">← No</button><button class="pill" data-a="wopen" data-s="${esc(f.slug)}">Seen it</button>`;
      return `<div class="li pk ${sel ? 'sel' : ''}" data-a="psel" data-s="${esc(f.slug)}">${poster(f)}<span class="tt"><b>${esc(f.title)}</b><em>${liMeta(f)}</em></span><span class="act">${act}</span></div>`;
    }).join('')}</div></section>`;
}
function pickVerdict(slug, v, src){
  const lv = v === 'watch' ? UP : v === 'short' ? HIT : MISS;
  setGrade(slug, gradeFor('unseen', lv), {src: src || 'pick'});
  S.last = {slug, side: 'unseen'}; S.sel = null; S.moved = new Set([slug]);
  renderHeader(); renderMain(false);
  toast(`${BY[slug].title} · ${label('unseen', lv)}`, true);
}
// Up/down on a selected list film: one rung along the unseen ladder, so the
// likes and the watchlist trade films without a trip back to Grade.
function listNudge(d){
  const slug = S.sel; if(!slug) return;
  S.last = {slug, side: 'unseen'};
  nudge(d, 'list');
  S.moved = new Set([slug]);
  const g = st(slug);
  if(!(g.interest >= HIT)) toast(`${BY[slug].title} · ${label('unseen', levelOf(g))}`, true);
  renderHeader(); renderMain(false);
}

// ---- writes -----------------------------------------------------------------
// Writes queue per film rather than dropping while one is in flight -- two
// quick verdicts on one film must both land, the last one winning.
const queues = {};
function writeDoc(slug, undone){
  const f = BY[slug], g = st(slug);
  S.lastWrite = Date.now(); S.inflight++;
  queues[slug] = (queues[slug] || Promise.resolve()).then(() => saveDoc(slug, {
    slug, title: f ? f.title : slug, grade: g.grade, status: g.status, rating: g.rating,
    interest: g.interest, never: g.never, pool: f ? f.pool : null, ts: Date.now(),
    src: g.src, ms: g.ms, explore: !!(f && f.explore), undo: !!undone}))
  .catch(e => { console.warn('grade write failed', e); toast('Could not save, is the server running?'); })
  .finally(() => { S.inflight--; });
}
// extra.src records how the verdict was given (see common.GRADE_DB_COLUMNS);
// extra.ms how long the card was up. tune.py reports on both.
function setGrade(slug, patch, extra){
  extra = extra || {};
  S.history.push(Object.assign({slug, prev: grades[slug] ? {...grades[slug]} : null, order: [...S.order], last: S.last,
    after: verdictKey(Object.assign({}, st(slug), patch))}, extra));
  grades[slug] = Object.assign({}, st(slug), patch, {ts: Date.now(), src: extra.src || (extra.nudge ? 'nudge' : 'list'), ms: extra.ms ?? null});
  writeDoc(slug); keepHistory();
}
// Undo survives a reload of the same reel in this tab. Each entry remembers
// what it left behind, so a verdict changed elsewhere since isn't clobbered.
const HKEY = 'cinescope-undo:' + DATA.profile + ':' + DATA.pool + ':' + DATA.built_at;
const verdictKey = g => [g.status, g.rating, g.interest, !!g.never].join();
function keepHistory(){
  paintUndo();
  try{ sessionStorage.setItem(HKEY, JSON.stringify(S.history.slice(-30).map(({slug, prev, last, nudge, after}) => ({slug, prev, last, nudge, after: after || verdictKey(st(slug))})))); }catch(e){}
}
function loadHistory(){
  try{
    const h = JSON.parse(sessionStorage.getItem(HKEY) || '[]').filter(x => BY[x.slug]), latest = {};
    h.forEach(x => latest[x.slug] = x.after);
    S.history = h.filter(x => latest[x.slug] === verdictKey(st(x.slug)));
    const top = S.history[S.history.length - 1];
    if(top && done(st(top.slug))) S.last = {slug: top.slug, side: st(top.slug).status};
  }catch(e){}
}

// ---- the grammar engine -----------------------------------------------------
function current(){ return S.tab === 'grade' ? queue()[0] || null : null; }
function key(k){
  const f = current();
  if(k === 'ArrowLeft' || k === 'ArrowRight'){
    if(!f) return;
    if(!S.pending){ S.pending = k === 'ArrowLeft' ? 'L' : 'R'; paintCompass(); return; }
    return verdict(f, k);
  }
  if(f && S.pending) return verdict(f, k);
  nudge(k === 'ArrowUp' ? 1 : -1);
}
function paintCompass(){ const s = $('#cpslot'); if(s) s.innerHTML = compass(); }
function verdict(f, k){
  const side = S.pending === 'L' ? 'unseen' : 'seen', lv = LAND[side][k];
  setGrade(f.slug, gradeFor(side, lv), {src: k === 'ArrowUp' || k === 'ArrowDown' ? 'strong' : 'fast', ms: Date.now() - S.shownAt});
  S.pending = null; S.pendingFor = null; S.last = {slug: f.slug, side}; S.times.push(Date.now());
  S.echo = rerank(f, side, lv);
  advance();
}
function nudge(d, src){
  if(!S.last) return;
  const {slug, side} = S.last, rungs = LADDER[side].map(r => r[0]);
  const i = rungs.indexOf(levelOf(st(slug))), j = Math.max(0, Math.min(rungs.length - 1, i + d));
  if(i === j || i < 0) return;
  setGrade(slug, gradeFor(side, rungs[j]), {nudge: true, src: src || 'nudge'});
  const s = $('#lastslot'); if(s){ s.innerHTML = lastVerdict(); s.firstElementChild.classList.add('bump'); }
  if(S.tab === 'sort'){ S.moved = new Set([slug]); renderMain(false); }
  const h = $('#hud'); if(h) h.outerHTML = hud();
  renderHeader();
}
// Live re-rank: a strong verdict pulls up to three look-alikes to the front
// (or sends them to the back) so a lean gets confirmed or broken while it's
// fresh. Order lives only in this page; the next recut replaces it.
function sim(a, b){
  let s = 0;
  if(a.dirs.some(x => b.dirs.includes(x))) s += 3;
  const va = (a.viaSeeds || []).map(v => v[0]);
  s += (b.viaSeeds || []).filter(v => va.includes(v[0])).length;
  s += 0.5 * a.genres.filter(x => b.genres.includes(x)).length;
  return s;
}
function rerank(f, side, lv){
  const pos = isPos(side, lv), neg = lv === 'nv' || (side === 'seen' && lv === 1);
  S.moved = new Set();
  if(!S.rerank || (!pos && !neg)) return '';
  const like = queue().filter(x => x.slug !== f.slug).map(x => [x, sim(f, x)]).filter(([, s]) => s >= 3)
    .sort((a, b) => b[1] - a[1]).slice(0, 3).map(([x]) => x);
  if(!like.length) return '';
  const ids = like.map(x => x.slug), rest = S.order.filter(s => !ids.includes(s));
  const names = esc(like.map(x => x.title).join(', '));
  if(pos){
    const at = rest.findIndex(s => !done(st(s)) && s !== f.slug);
    rest.splice(at < 0 ? rest.length : at, 0, ...ids);
    S.order = rest; ids.forEach(s => S.moved.add(s));
    return `<b>Pulled forward</b> ${names}, to test the lean while it's fresh.`;
  }
  S.order = rest.concat(ids);
  return `<b class="neg">Pushed back</b> ${names}.`;
}
function advance(){
  renderHeader();
  const old = $('#focus'), stage = $('#stage'), q = queue();
  if(!old || !stage || !q.length){ renderMain(); return; }
  old.outerHTML = focusCard(q[0], q);
  const h = $('#hud'); if(h) h.outerHTML = hud();
  preload();
}
function undo(button){
  if(!button && S.pending && S.tab === 'grade'){ S.pending = null; paintCompass(); return; }
  const h = S.history.pop(); if(!h) return;
  grades[h.slug] = h.prev ? {...h.prev} : normalize({});
  writeDoc(h.slug, true);
  keepHistory(); S.pending = null;
  if(!done(st(h.slug))) showIn(BY[h.slug]);
  S.order = h.order || S.order; S.last = h.last; S.echo = ''; S.moved = new Set(); S.pendingFor = null;
  if(!h.nudge){ S.times.pop(); S.order = [h.slug, ...S.order.filter(s => s !== h.slug)]; }
  renderHeader(); renderMain(false);
  const g = st(h.slug);
  toast(done(g) ? `${BY[h.slug].title} is back to ${label(g.status, levelOf(g))}` : `${BY[h.slug].title} is ungraded again`);
}
function pass(){
  const f = current(); if(!f) return;
  setGrade(f.slug, gradeFor('unseen', PASS), {src: 'pass', ms: Date.now() - S.shownAt});
  S.pending = null; S.pendingFor = null; S.last = {slug: f.slug, side: 'unseen'}; S.times.push(Date.now());
  S.echo = ''; S.moved = new Set();
  advance();
}
function toggleRerank(){
  S.rerank = !S.rerank;
  try{ localStorage.setItem('cinescope-rerank', S.rerank ? '1' : '0'); }catch(e){}
  const h = $('#hud'); if(h) h.outerHTML = hud();
  toast(`Live re-rank ${S.rerank ? 'on' : 'off'}`);
}
function skip(){
  const f = current(); if(!f) return;
  S.pending = null; S.pendingFor = null;
  S.skipped.delete(f.slug); S.skipped.add(f.slug);
  S.order = S.order.filter(s => s !== f.slug).concat(f.slug);
  renderMain(false);
}
function sortKey(k){
  if(!S.sel) return;
  const g = st(S.sel);
  if(k === 'ArrowUp' || k === 'ArrowDown'){ S.last = {slug: S.sel, side: g.status}; nudge(k === 'ArrowUp' ? 1 : -1, 'sort'); return; }
  const n = BUCKETS.length, i = BUCKETS.indexOf(bucketOf(g)), nb = BUCKETS[(i + (k === 'ArrowRight' ? 1 : -1) + n) % n];
  setGrade(S.sel, gradeFor(nb.side, nb.land), {nudge: true, src: 'sort'});
  S.moved = new Set([S.sel]); renderHeader(); renderMain(false);
}

// ---- navigation: pools and profiles are separate pages; cross-document view
// transitions (where supported) make the switch a crossfade. ------------------
const poolUrl = (profile, pool) => '/p/' + encodeURIComponent(profile) + '/' + (pool && pool !== 'mix' ? encodeURIComponent(pool) + '/' : '');
function go(url){ document.body.style.transition = 'opacity .15s'; document.body.style.opacity = '.4'; location.href = url; }

let popKind = null;
async function openPop(kind){
  const btn = {pool: '#b-pool', web: '#views', genre: '#b-genre', prof: '#b-prof'}[kind], r = $(btn).getBoundingClientRect(), pop = $('#pop');
  let h = '';
  if(kind === 'pool'){
    await profiles();
    const ps = livePools();
    const opts = (ps.length > 1 ? [{name: 'mix', description: 'Every pool, interleaved'}] : []).concat(ps);
    h = `<h6>Pools for ${esc(DATA.profile)}</h6>` + opts.map(p => `<button class="opt ${p.name === DATA.pool ? 'on' : ''}" data-a="pool" data-p="${esc(p.name)}"><span class="dot"></span><span class="l"><b>${p.name === 'mix' ? 'Mix' : esc(p.title || p.name)}</b><em>${esc(p.description || '')}</em></span></button>`).join('')
      + `<a class="opt new" href="/p/${encodeURIComponent(DATA.profile)}/new"><span class="dot plus">+</span><span class="l"><b>New pool</b><em>Pick three films, see matches right away</em></span></a>`
      + `<a class="opt new" href="${POOLS_URL}"><span class="dot"></span><span class="l"><b>Manage pools</b><em>Rename, reorder, archive</em></span></a>`;
  } else if(kind === 'web'){
    await profiles();
    h = `<h6>Open the ${S.want} for</h6>` + livePools().map(p => `<button class="opt" data-a="view" data-v="${S.want}" data-p="${esc(p.name)}"><span class="dot"></span><span class="l"><b>${esc(p.title || p.name)}</b><em>${esc(p.description || '')}</em></span></button>`).join('');
  } else if(kind === 'genre'){
    const gc = {}; FILMS.filter(f => inCut(f) || done(st(f.slug))).forEach(f => f.genres.forEach(g => gc[g] = (gc[g] || 0) + 1));
    h = `<h6>Filter this reel</h6><button class="opt ${S.genres.size ? '' : 'on'}" data-a="allgenre"><span class="tick"></span><span class="l"><b>All genres</b></span></button>`
      + Object.entries(gc).sort((a, b) => b[1] - a[1]).map(([g, c]) => `<button class="opt ${S.genres.has(g) ? 'on' : ''}" data-a="genre" data-g="${esc(g)}"><span class="tick"></span><span class="l"><b>${esc(g)}</b></span><span class="c">${c}</span></button>`).join('');
  } else {
    const list = await profiles();
    h = `<h6>Profile</h6>` + list.map(p => `<button class="opt ${p.name === DATA.profile ? 'on' : ''}" data-a="prof" data-p="${esc(p.name)}"><span class="dot"></span><span class="l"><b>${esc(p.name)}</b><em>${(p.pools || []).length} pool${(p.pools || []).length === 1 ? '' : 's'}</em></span></button>`).join('')
      + (LOCAL ? `<a class="opt new" href="/new"><span class="dot plus">+</span><span class="l"><b>New profile</b><em>Someone else grading on this machine</em></span></a>` : '');
  }
  pop.innerHTML = h;
  const w = Math.min(380, innerWidth - 32);
  pop.style.left = Math.max(16, Math.min(r.left, innerWidth - w - 16)) + 'px';
  pop.style.top = (r.bottom + 8) + 'px';
  pop.classList.add('open'); $('#scrim').classList.add('open'); popKind = kind;
}
// Pools as the server knows them now: a page built before a pool was added
// (from the intake form, say) would otherwise never offer it.
function livePools(all){
  const me = (S.profiles || []).find(p => p.name === DATA.profile);
  return me && me.pool_info ? me.pool_info.filter(p => all || !p.archived) : DATA.pools;
}
// Which pools a film is in. One verdict per film; it counts in every pool ticked.
async function openFilmPools(slug, el, d){
  const f = BY[slug], pop = $('#pop'), r = el ? el.getBoundingClientRect() : null;
  if(!d){ try{ d = await (await fetch(API + '/films/' + encodeURIComponent(slug), {cache: 'no-store'})).json(); }catch(e){ return toast('The server didn’t answer'); } }
  pop.innerHTML = `<h6>${esc(f.title)} is in</h6>` + d.pools.filter(p => !p.archived || p.in).map(p => `<button class="opt ${p.in ? 'on' : ''}" data-a="topool" data-s="${esc(slug)}" data-p="${esc(p.name)}" data-in="${p.in ? 1 : ''}" aria-pressed="${p.in}"><span class="tick"></span><span class="l"><b>${esc(p.title)}</b></span></button>`).join('')
    + `<p class="hint">${d.graded ? 'Your verdict counts in every pool ticked, from its next recut.' : `Not rated yet. Once it is, the verdict counts in every pool ticked${IS_MIX ? '' : ', and in ' + esc(HERE())}.`}</p>`;
  if(r){
    const w = Math.min(320, innerWidth - 32);
    pop.style.width = w + 'px'; pop.style.left = Math.max(16, Math.min(r.left, innerWidth - w - 16)) + 'px';
    pop.style.top = Math.max(16, Math.min(r.bottom + 8, innerHeight - pop.offsetHeight - 16)) + 'px';
  }
  pop.classList.add('open'); $('#scrim').classList.add('open'); popKind = 'film';
}
async function toggleFilmPool(el){
  const slug = el.dataset.s;
  await queues[slug];  // a verdict still being saved has to land first
  try{
    const d = await (await fetch(API + '/films/' + encodeURIComponent(slug), {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({pool: el.dataset.p, in: !el.dataset.in})})).json();
    if(d.error) return toast(d.error);
    openFilmPools(slug, null, d);
  }catch(e){ toast('Could not save, is the server running?'); }
}
const poolsBtn = slug => LOCAL && livePools().length > 1 ? `<button class="inpools" data-a="inpools" data-s="${esc(slug)}">Pools</button>` : '';
async function profiles(){
  if(S.profiles) return S.profiles;
  if(!LOCAL) return [{name: DATA.profile, pools: DATA.pools.map(p => p.name)}];
  try{ S.profiles = await (await fetch('/api/profiles', {cache: 'no-store'})).json(); }
  catch(e){ S.profiles = [{name: DATA.profile, pools: DATA.pools.map(p => p.name)}]; }
  return S.profiles;
}
function closePop(){ ['#pop', '#pal', '#help'].forEach(s => $(s).classList.remove('open')); $('#scrim').classList.remove('open', 'dim'); popKind = null; }

let palItems = [], palHl = 0;
function palAll(){
  const gs = new Set(); FILMS.forEach(f => f.genres.forEach(g => gs.add(g)));
  const items = [];
  if(LOCAL) (livePools().length > 1 ? [{name: 'mix'}] : []).concat(livePools()).forEach(p => items.push({k: 'Pool', l: p.title || p.name, run: () => go(poolUrl(DATA.profile, p.name))}));
  [...gs].forEach(g => items.push({k: 'Genre', l: g, run: () => { S.genres = new Set([g]); renderHeader(); renderMain(); }}));
  (S.profiles || []).forEach(p => items.push({k: 'Profile', l: p.name, run: () => go(poolUrl(p.name))}));
  [['grade', 'Grade'], ['list', 'Watchlist'], ['sort', 'Sort'], ['reel', 'Reel']].forEach(([t, l]) => items.push({k: 'Go', l, run: () => setTab(t)}));
  if(LOCAL) items.push({k: 'Do', l: 'Recut', run: startRecut}, {k: 'Go', l: 'Pools', run: () => go(POOLS_URL)}, {k: 'Do', l: 'New pool', run: () => go('/p/' + encodeURIComponent(DATA.profile) + '/new')}, {k: 'Do', l: 'New profile', run: () => go('/new')});
  items.push({k: 'Do', l: 'Undo', run: undo});
  items.push({k: 'Do', l: `Live re-rank ${S.rerank ? 'off' : 'on'}`, run: toggleRerank});
  items.push({k: 'Do', l: 'Take the tour', run: () => tour(0)});
  FILMS.forEach(f => items.push({k: 'Film', l: `${f.title} (${f.year})`, run: () => openFilm(f.slug)}));
  return items;
}
function openPal(){ profiles().then(() => { palDraw(); }); $('#pal').classList.add('open'); $('#scrim').classList.add('open', 'dim'); $('#pal-q').value = ''; palHl = 0; palDraw(); setTimeout(() => $('#pal-q').focus(), 30); }
function palDraw(){
  const q = $('#pal-q').value.trim().toLowerCase();
  palItems = palAll().filter(it => !q || (it.l + ' ' + it.k).toLowerCase().includes(q)).slice(0, 40);
  palHl = Math.min(palHl, Math.max(0, palItems.length - 1));
  $('#pal-l').innerHTML = palItems.map((it, i) => `<button class="opt ${i === palHl ? 'hl' : ''}" data-pi="${i}"><span class="l"><b>${esc(it.l)}</b></span><span class="c">${it.k}</span></button>`).join('') || `<div class="opt"><span class="l"><em>No match</em></span></div>`;
}
function openFilm(slug){
  if(done(st(slug))){ S.sel = slug; setTab('sort', true); return; }
  showIn(BY[slug]);
  S.genres.clear(); S.order = [slug, ...S.order.filter(s => s !== slug)];
  setTab('grade');
}
function openHelp(){
  const row = (keys, side, lv) => `<div class="k"><span>${keys.split(' ').map(x => `<span class="kbd">${x}</span>`).join(' ')}</span><span><b class="${isPos(side, lv) ? 'pos' : ''}">${esc(label(side, lv))}</b></span></div>`;
  const tiers = Object.keys(SC.seed_tiers).sort().reverse().join(' and ');
  $('#help').innerHTML = `<h2>Two keys per film</h2><div class="g2">
    <div><h3><span class="kbd">←</span> Haven't seen</h3>${row('← ←', 'unseen', LAND.unseen.ArrowLeft)}${row('← →', 'unseen', LAND.unseen.ArrowRight)}${row('← ↑', 'unseen', LAND.unseen.ArrowUp)}${row('← ↓', 'unseen', 'nv')}</div>
    <div><h3><span class="kbd">→</span> Seen it</h3>${row('→ ←', 'seen', LAND.seen.ArrowLeft)}${row('→ →', 'seen', LAND.seen.ArrowRight)}${row('→ ↑', 'seen', LAND.seen.ArrowUp)}${row('→ ↓', 'seen', LAND.seen.ArrowDown)}</div></div>
    <p><b>Like or watchlist.</b> <span class="kbd">←</span><span class="kbd">→</span> means you like the look of it. <span class="kbd">←</span><span class="kbd">↑</span> means you mean to watch it. Both are under <b>Watchlist</b>, where <b>Only ones I love</b> hides the likes. Select a film there and press <span class="kbd">↑</span> <span class="kbd">↓</span> to move it.</p>
    <p><b>After a verdict</b>, <span class="kbd">↑</span> <span class="kbd">↓</span> move it one rung while the next film waits. <b>Space</b> is "${esc(label('unseen', PASS).toLowerCase())}" (unseen, not a yes or a no), <b>Tab</b> skips, <b>Z</b> or <b>Backspace</b> undoes, <b>Esc</b> cancels a half-made verdict, <b>G</b> switches between rare gems and everything, <b>R</b> turns live re-rank ${S.rerank ? 'off' : 'on'}, <b>⌘K</b> jumps anywhere.</p>
    <p><b>Model picks</b> sit under the watchlist: the model's best guesses you haven't graded. <b>Wildcards</b> (about one film in ten) come from just past the reel's cut with their score hidden, to check the cut isn't too narrow.</p>
    <p><b>What it does.</b> ${esc(SC.description)} Seen films at ${tiers}★ become this pool's seeds on the next recut. Hits widen the search; dislikes and nevers push away, nevers in every pool. Want-to-see never seeds; that takes a real watch.</p>
    <p><b>Recut</b> pulls your verdicts, retunes the four channel weights (graph, theme, people, quality), promotes seeds, re-crawls letterboxd and rebuilds the reel. New weights only apply if they beat the current ones on your newest verdicts.</p>
    <div class="row"><button class="pill" data-a="tour">Replay the tour</button></div>`;
  $('#help').classList.add('open'); $('#scrim').classList.add('open', 'dim');
}

// ---- recut: the full pipeline as a background job on the local server ------
const SEGS = ['Pull grades', 'Tune weights', 'Promote seeds', 'Crawl', 'Score', 'Build'];
const SEG_OF = [['pull grades', 0], ['tune', 1], ['promote', 2], ['crawl', 3], ['score', 4], ['report', 5], ['poster', 5], ['build', 5], ['keepers', 5]];
let recutTimer = null;
// Only a recut that failed takes up room on the page; the button shows the rest.
function paintRecut(){
  const R = S.recut, box = $('#rc-in');
  if(!R || !R.error){ box.innerHTML = ''; return; }
  box.innerHTML = `<div class="top"><b>Recut stopped</b><span class="ln"></span><button data-a="rclog">${R.showLog ? 'Hide log' : 'Log'}</button><button data-a="rchide">Close</button></div>
    <div class="err">${esc(R.error)}</div>${R.showLog ? `<pre>${esc((R.log || []).join('\n'))}</pre>` : ''}`;
  const pre = box.querySelector('pre'); if(pre) pre.scrollTop = pre.scrollHeight;
}
async function startRecut(){
  if(!LOCAL) return;
  if(S.recut && S.recut.done){ location.reload(); return; }
  if(S.recut && S.recut.running){ toast('Still recutting. Keep grading.'); return; }
  S.recut = {running: true, seg: 0, step: null, log: [], showLog: false, from: S.history.length};
  $('#rc').classList.remove('open'); renderHeader(); toast('Recutting. You can keep grading.');
  try{
    const r = await fetch(API + '/reweigh?pool=' + encodeURIComponent(DATA.pool), {method: 'POST'});
    const d = await r.json().catch(() => ({}));
    if(!r.ok && d.error !== 'already running') throw new Error(d.error || ('HTTP ' + r.status));
  }catch(e){ S.recut = Object.assign(S.recut, {running: false, error: 'Could not start: ' + e.message}); $('#rc').classList.add('open'); paintRecut(); renderHeader(); return; }
  watchRecut();
}
function watchRecut(){ pollRecut(); clearInterval(recutTimer); recutTimer = setInterval(pollRecut, 1200); }
async function pollRecut(){
  let d; try{ d = await (await fetch(API + '/reweigh')).json(); }catch(e){ return; }
  const R = S.recut; if(!R) return;
  R.log = d.log || [];
  const mine = !d.pool || IS_MIX || d.pool === DATA.pool || d.pool === 'mix';
  if(d.running && mine) R.ran = true;
  if(!R.ran && ((d.running && !mine) || (d.queued || []).includes(DATA.pool))){ R.waiting = true; R.step = `Waiting for ${titleOf(d.pool)} to finish`; }
  else if(d.running && mine){
    const s = (d.step || '').toLowerCase(), hit = SEG_OF.find(([k]) => s.includes(k));
    if(hit) R.seg = hit[1];
    R.step = d.step;
  } else {
    clearInterval(recutTimer); R.running = false;
    if(d.error && mine){ R.error = d.error; R.showLog = true; $('#rc').classList.add('open'); }
    // A search that was already running when you opened the page finishes
    // behind your grading: offer the new reel, never yank the page away.
    else { R.done = true; R.seg = 6; if(!R.quiet && R.from === S.history.length && !S.pending) location.reload(); else toast('Your new reel is ready. Open it from the top right.'); }
  }
  paintRecut(); renderHeader();
}

// ---- misc -------------------------------------------------------------------
let toastT;
function toast(msg, undoable){
  const t = $('#toast');
  t.innerHTML = `<span>${esc(msg)}</span>${undoable ? '<button data-a="undo">Undo</button>' : ''}`;
  t.classList.add('open'); clearTimeout(toastT); toastT = setTimeout(() => t.classList.remove('open'), 3000);
}
function setTab(k, keepSel){
  const changed = S.tab !== k;
  S.tab = k; S.wl = null; S.moved = new Set(); if(!keepSel) S.sel = null;
  closePop(); renderHeader(); renderMain();
  if(changed && !keepSel) scrollTo(0, 0);
  try{ localStorage.setItem('cinescope-tab', k); }catch(e){}
}
function act(a, el){
  const s = el.dataset.s, f = BY[s];
  switch(a){
    case 'tile': openFilm(s); break;
    case 'sel': S.sel = S.sel === s ? null : s; S.moved = new Set(); renderMain(false); break;
    case 'wopen': S.wl = s; renderMain(false); break;
    case 'lsel': S.sel = S.sel === s ? null : s; S.wl = null; renderMain(false); break;
    case 'promote': case 'demote': pickVerdict(s, a === 'promote' ? 'watch' : 'short', 'list'); S.sel = s; renderMain(false); break;
    case 'watched': { const i = +el.dataset.i; setGrade(s, gradeFor('seen', i), {src: S.tab === 'list' && !shortlist().includes(f) && !watch().includes(f) ? 'pick' : 'list'}); S.wl = null; renderHeader(); renderMain(false); toast(`${f.title} · ${label('seen', i)}`, true); break; }
    case 'view': { const v = el.dataset.v, p = el.dataset.p || (IS_MIX ? null : DATA.pool); if(v === 'card'){ setTab('grade'); break; } S.want = v; if(!p){ openPop('web'); break; } try{ sessionStorage.setItem('cinescope-view', v); }catch(e){} closePop(); go(poolUrl(DATA.profile, p) + 'web'); break; }
    case 'pool': closePop(); if(el.dataset.p !== DATA.pool) go(poolUrl(DATA.profile, el.dataset.p)); break;
    case 'prof': closePop(); if(el.dataset.p !== DATA.profile) go(poolUrl(el.dataset.p)); break;
    case 'genre': { const g = el.dataset.g; S.genres.has(g) ? S.genres.delete(g) : S.genres.add(g); renderHeader(); renderMain(); openPop('genre'); break; }
    case 'allgenre': S.genres.clear(); renderHeader(); renderMain(); closePop(); break;
    case 'ungenre': S.genres.delete(el.dataset.g); renderHeader(); renderMain(); break;
    case 'recut': startRecut(); break;
    case 'rclog': S.recut.showLog = !S.recut.showLog; paintRecut(); break;
    case 'inpools': openFilmPools(s, el); break;
    case 'topool': toggleFilmPool(el); break;
    case 'rchide': $('#rc').classList.remove('open'); if(S.recut && !S.recut.running && !S.recut.done){ S.recut = null; renderHeader(); } break;
    case 'filters': S.fopen = !S.fopen; renderMain(false); break;
    case 'gems': setGems(el.dataset.v === '1'); break;
    case 'dec': { const d = +el.dataset.v; S.decs.has(d) ? S.decs.delete(d) : S.decs.add(d); redeal(); break; }
    case 'nofilter': S.gems = false; S.decs.clear(); redeal(); break;
    case 'love': S.love = el.dataset.v === '1'; S.sel = null; try{ localStorage.setItem('cinescope-love', +S.love); }catch(e){} renderMain(false); break;
    case 'undo': undo(true); break;
    case 'psel': S.sel = S.sel === s ? null : s; S.wl = null; renderMain(false); break;
    case 'pick': pickVerdict(s, el.dataset.v); break;
    case 'rerank': toggleRerank(); break;
    case 'tour': closePop(); tour(0); break;
    case 'tnext': tour(S.tour + 1); break;
    case 'tprev': tour(S.tour - 1); break;
    case 'tgo': tour(+el.dataset.i); break;
    case 'tend': tourEnd(); break;
    case 'tleave': try{ localStorage.setItem('cinescope-onboarded', '1'); }catch(e){} break;
  }
}

document.addEventListener('click', e => {
  if(S.fopen && !e.target.closest('.flt')){ S.fopen = false; document.querySelectorAll('.flt').forEach(x => x.outerHTML = filterBox()); }
  const tk = e.target.closest('[data-tk]'); if(tk){ tourTry(tk.dataset.tk); return; }
  const pi = e.target.closest('[data-pi]'); if(pi){ const it = palItems[+pi.dataset.pi]; closePop(); it && it.run(); return; }
  const kb = e.target.closest('[data-k]');
  if(kb){ const k = kb.dataset.k; if(k === 'nudge-up') nudge(1); else if(k === 'nudge-down') nudge(-1); else if(k) key(k); return; }
  const tab = e.target.closest('[data-tab]'); if(tab){ setTab(tab.dataset.tab); return; }
  if(e.target.closest('#b-pool')){ if(LOCAL) popKind === 'pool' ? closePop() : openPop('pool'); return; }
  if(e.target.closest('#b-genre')){ popKind === 'genre' ? closePop() : openPop('genre'); return; }
  if(e.target.closest('#b-prof')){ popKind === 'prof' ? closePop() : openPop('prof'); return; }
  if(e.target.closest('#b-cmd')){ openPal(); return; }
  if(e.target.closest('#b-help')){ openHelp(); return; }
  if(e.target.closest('#b-recut')){ startRecut(); return; }
  if(e.target.id === 'scrim'){ closePop(); return; }
  const a = e.target.closest('[data-a]'); if(a) act(a.dataset.a, a);
});
$('#pal-q').addEventListener('input', () => { palHl = 0; palDraw(); });
let lastKey = '', lastAt = 0;
function bounced(e){
  const b = e.repeat || (e.key === lastKey && e.timeStamp - lastAt < 60);
  lastKey = e.key; lastAt = e.timeStamp; return b;
}
document.addEventListener('keydown', e => {
  if(S.tour !== null){ tourKey(e); return; }
  if((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k'){ e.preventDefault(); $('#pal').classList.contains('open') ? closePop() : openPal(); return; }
  if($('#pal').classList.contains('open')){
    if(e.key === 'ArrowDown'){ e.preventDefault(); palHl = Math.min(palHl + 1, palItems.length - 1); palDraw(); }
    else if(e.key === 'ArrowUp'){ e.preventDefault(); palHl = Math.max(palHl - 1, 0); palDraw(); }
    else if(e.key === 'Enter'){ e.preventDefault(); const it = palItems[palHl]; closePop(); it && it.run(); }
    else if(e.key === 'Escape') closePop();
    return;
  }
  if(e.metaKey || e.ctrlKey || e.altKey || e.target.matches?.('input,textarea,select')) return;
  if(e.key === 'Escape'){ if(S.fopen){ S.fopen = false; renderMain(false); return; } if(S.pending && S.tab === 'grade'){ S.pending = null; paintCompass(); } else if(S.sel){ S.sel = null; renderMain(false); } closePop(); return; }
  if(e.key === '?'){ e.preventDefault(); $('#help').classList.contains('open') ? closePop() : openHelp(); return; }
  if(document.querySelector('.pop.open')) return;
  const arrow = ['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown'].includes(e.key);
  if(S.tab === 'sort'){ if(arrow && S.sel){ e.preventDefault(); sortKey(e.key); } return; }
  if(S.tab === 'list' && S.sel && arrow && picks().some(f => f.slug === S.sel)){
    e.preventDefault();
    const v = {ArrowRight: 'short', ArrowUp: 'watch', ArrowLeft: 'no'}[e.key];
    if(v) pickVerdict(S.sel, v);
    return;
  }
  if(S.tab === 'list' && S.sel && (e.key === 'ArrowUp' || e.key === 'ArrowDown')){ e.preventDefault(); listNudge(e.key === 'ArrowUp' ? 1 : -1); return; }
  if(e.key === 'z' || e.key === 'Z' || e.key === 'Backspace'){ e.preventDefault(); undo(); return; }
  if(S.tab !== 'grade') return;
  // One press, one step: a key held a moment too long repeats, and would
  // answer both questions and start on the next film.
  if((arrow || e.key === ' ' || e.key === 'Tab') && bounced(e)){ e.preventDefault(); return; }
  if(arrow){ e.preventDefault(); key(e.key); return; }
  if(e.key === ' '){ e.preventDefault(); pass(); return; }
  if(e.key === 'Tab' && !e.shiftKey){ e.preventDefault(); skip(); return; }
  if((e.key === 'g' || e.key === 'G') && S.tab === 'grade'){ setGems(!S.gems); return; }
  if(e.key === 'r' || e.key === 'R'){ toggleRerank(); return; }
});
addEventListener('resize', placeBar);

// Called by the backend whenever a fresh set of grades arrives (another tab,
// a phone on the same wifi). Skipped while this page's own writes settle.
function applyRemote(next){
  if(S.inflight || Date.now() - S.lastWrite < 2500) return;
  const a = JSON.stringify(next), b = JSON.stringify(grades);
  if(a === b) return;
  const before = current();
  grades = next;
  renderHeader();
  if(S.tab === 'grade'){
    if(current() !== before) renderMain(false);
    else { const h = $('#hud'); if(h) h.outerHTML = hud(); }
  } else renderMain(false);
}
function ident(){
  // A one-second studio ident on the first visit of a session. Any key or
  // click skips it; reduced-motion users never see it.
  let seen = true;
  try{ seen = sessionStorage.getItem('cinescope-ident') === '1'; sessionStorage.setItem('cinescope-ident', '1'); }catch(e){}
  const el = $('#ident');
  if(seen || matchMedia('(prefers-reduced-motion: reduce)').matches){ el.remove(); return; }
  el.hidden = false;
  $('#ident-sub').textContent = 'Now showing · ' + (IS_MIX ? 'every pool' : HERE());
  // The key that skips the ident is swallowed so it can't grade a film or
  // advance the tour underneath.
  const kill = e => {
    if(el.isConnected){ el.remove(); if(e && e.type === 'keydown'){ e.preventDefault(); e.stopPropagation(); } }
    removeEventListener('keydown', kill, true);
  };
  el.classList.add('gone'); el.addEventListener('animationend', e => { if(e.animationName === 'fadeout') kill(); });
  el.addEventListener('click', kill); addEventListener('keydown', kill, true);
  setTimeout(kill, 2600); // never let it outstay its welcome, even if animations stall
}

// ---- first-run tour ------------------------------------------------------------
// Opens on the first visit in a browser (or with ?tour in the URL, or from
// the help sheet / palette). Every step illustrates one idea; step 4 is a
// practice card that records nothing.
const kc = (k, lab, cls = '') => `<span class="kc ${cls}"><span class="cap">${k}</span>${lab ? `<small>${esc(lab)}</small>` : ''}</span>`;
const demoFilm = () => queue().find(f => f.poster) || FILMS.find(f => f.poster) || FILMS[0];
const T = {pending: null, tries: 0, landed: null};
const TOUR = [
  {h: 'Welcome to the screening room', art: () => {
      const ps = FILMS.filter(f => f.poster).slice(0, 7);
      return `<div class="ta-reel">${ps.map((f, i) => `<div style="--i:${i}">${poster(f)}</div>`).join('')}</div><div class="ta-word">CINESCOPE</div>`;
    },
    b: () => `<p>This is a reel of films picked for you: letterboxd's film graph, walked out from the films you seeded${IS_MIX ? '' : ` in <b>${esc(HERE())}</b>`}. You give each one a verdict in two keystrokes, and every recut learns from them.</p><p>The tour takes about a minute. Arrow keys or the buttons move through it.</p>`},
  {h: 'Key one: have you seen it?', art: () => `<div class="ta-keys">${kc('←', "Haven't seen", 'a1')}${kc('→', 'Seen it', 'a2')}</div>`,
    b: () => `<p>The first key splits every film in two. <b>←</b> you haven't seen it, so the question becomes "do you want to?". <b>→</b> you have, so the question becomes "did you like it?".</p><p>Nothing is saved yet. <b>Esc</b> takes the first key back.</p>`},
  {h: 'Key two: for or against', art: () => `<div class="ta-two"><div><h4>← Haven't seen</h4>${compass('L', 'data-x')}</div><div><h4>→ Seen it</h4>${compass('R', 'data-x')}</div></div>`,
    b: () => `<p>The second key is the verdict. <b>→</b> for, <b>←</b> against, <b>↑</b> strongly for, <b>↓</b> strongly against. Green means it counts as a hit and steers the next reel toward films like it.</p><p>So <span class="kbd">←</span><span class="kbd">←</span> is "haven't seen it, don't want to", and <span class="kbd">→</span><span class="kbd">↑</span> is "seen it, loved it".</p>`},
  {h: 'Try it', try: true, art: () => {
      const f = demoFilm(); if(!f) return '';
      return `<div class="ta-try"><div style="position:relative">${poster(f)}${T.landed ? `<span class="stamp ${T.landed.pos ? 'pos' : ''}">${esc(T.landed.l)}</span>` : ''}</div>
        <div><b class="ta-t">${esc(f.title)}</b><div id="tcp">${compass(T.pending, 'data-tk')}</div>
        <p class="ta-n">${T.tries >= 3 ? 'You have it. Enter to continue.' : `Two keys. ${3 - T.tries} more to go. Nothing here is saved.`}</p></div></div>`;
    },
    b: () => `<p>Grade this film a few ways with the arrow keys, or click the compass. Your fingers never need to leave the arrows: that's the point.</p><p><b>Enter</b> moves on when you're ready.</p>`},
  {h: 'Refine without lifting a finger', art: () => `<div class="ta-keys wrap">${kc('↑', 'nudge last verdict up')}${kc('↓', 'nudge it down')}${kc('Space', label('unseen', PASS), 'wide')}${kc('Tab', 'skip for now', 'wide')}${kc('Z', 'undo')}${kc('R', 'live re-rank')}</div>`,
    b: () => `<p>Commit fast, then refine. After a verdict the next film waits on <b>←</b> or <b>→</b>, so <b>↑ ↓</b> move the verdict you just gave one rung, from "liked it" up to a seed, say.</p><p><b>Space</b> marks a film you haven't seen as "${esc(label('unseen', PASS).toLowerCase())}". It isn't a yes or a no. A strong verdict pulls look-alikes to the front so you can confirm a hunch while it's fresh (<b>R</b> turns that off).</p>`},
  {h: 'Your watchlist and model picks', art: () => {
      const col = (t, sub, fs, pos) => `<div class="ta-col ${pos ? 'pos' : ''}"><h4>${t}</h4><small>${sub}</small>${fs.map(f => `<div class="ta-li">${poster(f)}<span>${esc(f.title)}</span></div>`).join('')}</div>`;
      const pool = FILMS.filter(f => f.poster);
      const w = watch().slice(0, 3), sh = shortlist().slice(0, 3), pk = picks().slice(0, 3);
      return `<div class="ta-cols">${col('Watchlist', '← ↑ · you mean to watch it', w.length ? w : pool.slice(0, 2), 1)}${col('Like', '← → · looks like a fit', sh.length ? sh : pool.slice(2, 5), 1)}${col('Model picks', "the model's guesses", pk.length ? pk : pool.slice(5, 8), 0)}</div>`;
    },
    b: () => `<p><b>← →</b> means you <b>like</b> the look of a film, no promises. <b>← ↑</b> puts it on the <b>watchlist</b>: you mean to watch it. The Watchlist tab shows both, or only the ones you love. Select a film there and press <b>↑ ↓</b> to move it.</p><p>Under them, <b>model picks</b> are the best-scored films you haven't graded. About one film in ten is a <b>wildcard</b>, with its score hidden so your verdict is your own.</p>`},
  {h: 'Sort, reel, recut', art: () => `<div class="ta-recut">${SEGS.map((x, i) => `<div style="--i:${i}"><i></i><span>${x}</span></div>`).join('')}</div>`,
    b: () => `<p><b>Sort</b> lays every verdict out in five groups; select one and use the arrows to move it. Seen films you rated ${Object.keys(SC.seed_tiers).sort().reverse().join(' or ')} become seeds. <b>Reel</b> is the whole reel as a poster sheet.</p><p>${LOCAL ? '<b>Recut</b> (top right) counts the verdicts since this reel was cut. Press it to retune the weights, promote seeds, re-crawl and rebuild. New weights only apply if they beat the current ones on your newest verdicts.' : 'Your verdicts sync back to the pipeline; the next run of <code>run.sh</code> retunes the weights, promotes seeds and rebuilds the reel.'}</p>`},
  {h: 'Start a new pool', art: () => {
      const ps = FILMS.filter(f => f.poster).slice(8, 11);
      return `<div class="ta-flow">
        <div class="fr" style="--i:0"><em>1</em><div class="mm"><h6>Pools</h6><div class="r on"><span class="d"></span>${esc(HERE())}</div><div class="r new glow"><span class="d p">+</span>New pool</div></div></div>
        <div class="fr" style="--i:1"><em>2</em><div class="mm"><h6>Films you'd watch again</h6><div class="ta-seeds">${ps.map(f => `<div>${poster(f)}</div>`).join('')}</div></div></div>
        <div class="fr" style="--i:2"><em>3</em><div class="mm"><span class="ta-cta">Keep this pool →</span><div class="ta-bar"><i></i></div></div></div>
      </div>`;
    },
    b: () => LOCAL
      ? `<p>A <b>pool</b> is one mood: its own seeds, its own weights, its own reel. Open <b>Pools</b> at the top and choose <b>New pool</b>.</p><ol class="tol"><li>Pick three films you'd happily watch again.</li><li>Grade a dozen matches right away.</li><li>Like it? Keep it. A deeper search runs while you grade.</li></ol><p>The same page renames, reorders and archives pools.</p><p><a class="tlink" href="/p/${encodeURIComponent(DATA.profile)}/new" data-a="tleave">Open the form →</a></p>`
      : `<p>A <b>pool</b> is one mood: its own seeds, weights and reel. On the self-hosted version (<code>./serve.sh</code>), the Pools page has <b>New pool</b>: pick a few films, grade a dozen matches, and keep it. From the command line: <code>profiles.py pool add</code>, then <code>profiles.py seed</code>.</p>`},
  {h: 'Add another person', art: () => `<div class="ta-flow">
        <div class="fr" style="--i:0"><em>1</em><div class="mm"><h6>Profile</h6><div class="r on"><span class="av">${esc(DATA.profile.charAt(0).toUpperCase())}</span>${esc(DATA.profile)}</div><div class="r new glow"><span class="d p">+</span>New profile</div></div></div>
        <div class="fr" style="--i:1"><em>2</em><div class="mm"><div class="ta-type short"><span>alex</span></div><div class="ta-opts"><b class="on">standard<small>4★ and up is a hit</small></b><b>top-heavy<small>3★ is already a yes</small></b></div></div></div>
        <div class="fr" style="--i:2"><em>3</em><div class="mm ta-swap"><span class="av">${esc(DATA.profile.charAt(0).toUpperCase())}</span><span class="arr">⇄</span><span class="av on">A</span><small>own verdicts · own pools</small></div></div>
      </div>`,
    b: () => LOCAL
      ? `<p>Someone else grading on this machine gets their own <b>profile</b>: their own verdicts, pools and star scale, so their taste never bleeds into yours. There are no logins.</p><ol class="tol"><li>Click the circle at top right and choose <b>New profile</b>.</li><li>Pick a name and how they use stars.</li><li>They pick three films for their first pool.</li></ol><p>Switch between people from the same circle. <a class="tlink" href="/new" data-a="tleave">Open the form →</a></p>`
      : `<p>Each person gets their own <b>profile</b>: verdicts, pools and star scale. On the self-hosted version the circle at top right has <b>New profile</b>; from the command line, <code>profiles.py new &lt;name&gt;</code>.</p>`},
  {h: 'Getting around', art: () => `<div class="ta-hdr"><span class="pick">${esc(HERE())} ${chev}</span><span class="pick">All genres ${chev}</span><span class="pick"><span class="kbd">⌘K</span></span><span class="pick"><span class="kbd">?</span></span><span class="avatar">${esc(DATA.profile.charAt(0).toUpperCase())}</span></div>`,
    b: () => `<p>The pill at top left switches <b>pools</b> (separate moods, each with its own seeds and weights), or mixes them. <b>Pools</b> beside it is where you start, rename and arrange them. The next one <b>filters by genre</b>. The circle at the right switches <b>profiles</b> or adds one.</p><p><b>⌘K</b> jumps to any pool, genre, tab or film. <b>?</b> shows every key and can replay this tour.</p>`},
];
function tour(i){
  i = Math.max(0, Math.min(TOUR.length - 1, i));
  if(S.tour === null){ T.pending = null; T.tries = 0; T.landed = null; }
  const first = S.tour === null;
  S.tour = i; closePop();
  const el = $('#tour'), st = TOUR[i];
  el.hidden = false;
  $('#tv-step').textContent = `${i + 1} / ${TOUR.length}`;
  $('#tv-h').textContent = st.h;
  $('#tv-b').innerHTML = st.b();
  $('#tv-art').innerHTML = st.art();
  $('#tv-art').className = 'tv-art s' + i;
  $('#tv-dots').innerHTML = TOUR.map((_, j) => `<button class="${j === i ? 'on' : ''}" data-a="tgo" data-i="${j}" aria-label="Step ${j + 1}"></button>`).join('');
  $('#tv-prev').disabled = i === 0;
  $('#tv-next').textContent = i === TOUR.length - 1 ? 'Start grading' : 'Next';
  $('#tv-next').dataset.a = i === TOUR.length - 1 ? 'tend' : 'tnext';
  const box = $('#tour .tv'); box.classList.remove('turn'); void box.offsetWidth; box.classList.add(first ? 'in' : 'turn');
}
function tourEnd(){
  S.tour = null; $('#tour').hidden = true; S.shownAt = Date.now();
  try{ localStorage.setItem('cinescope-onboarded', '1'); }catch(e){}
  renderMain();
}
function tourTry(k){
  if(k === 'Escape'){ T.pending = null; }
  else if(!T.pending){ if(k === 'ArrowLeft' || k === 'ArrowRight') T.pending = k === 'ArrowLeft' ? 'L' : 'R'; }
  else {
    const side = T.pending === 'L' ? 'unseen' : 'seen', lv = LAND[side][k];
    T.landed = {l: label(side, lv), pos: isPos(side, lv)}; T.pending = null; T.tries++;
  }
  $('#tv-art').innerHTML = TOUR[S.tour].art();
}
function tourKey(e){
  if(e.metaKey || e.ctrlKey || e.altKey) return;
  const st = TOUR[S.tour], arrow = ['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown'].includes(e.key);
  if(e.key === 'Escape' && !(st.try && T.pending)){ e.preventDefault(); return tourEnd(); }
  if(st.try && (arrow || e.key === 'Escape')){ e.preventDefault(); if(bounced(e)) return; return tourTry(e.key); }
  if(e.key === 'Enter' || e.key === 'ArrowRight' || e.key === ' '){ e.preventDefault(); return S.tour === TOUR.length - 1 ? tourEnd() : tour(S.tour + 1); }
  if(e.key === 'ArrowLeft'){ e.preventDefault(); return tour(S.tour - 1); }
}
function start(){
  ident();
  try{ const t = localStorage.getItem('cinescope-tab'); if(['grade', 'list', 'sort', 'reel'].includes(t)) S.tab = t; else if(t === 'short' || t === 'watch') S.tab = 'list'; }catch(e){}
  renderHeader(); renderMain();
  let onboarded = true;
  try{ onboarded = localStorage.getItem('cinescope-onboarded') === '1'; }catch(e){}
  if(!onboarded || /[?&]tour\b/.test(location.search)) tour(0);
}

__BACKEND_JS__
}
</script>
</body>
</html>
"""

ARTIFACT_BACKEND_JS = r"""let db = null;
async function saveDoc(slug, body){
  if(!db) return;
  await db.collection('grades').doc(slug).set(body);
}
async function boot(){
  start();
  try{
    db = await claude.use('db');
    if(db){
      db.collection('grades').onSnapshot(snap => {
        const next = {};
        snap.docs.forEach(d => { const v = d.data(); if(v && v.slug) next[v.slug] = normalize(v); });
        applyRemote(next);
      }, err => console.warn('grades snapshot error', err));
    }
  }catch(e){ console.warn('db unavailable', e); }
}
boot();"""

LOCAL_BACKEND_JS = r"""async function fetchGrades(){
  const res = await fetch(API + '/grades');
  if(!res.ok) throw new Error('fetch grades: ' + res.status);
  const next = {};
  (await res.json()).forEach(v => { if(v && v.slug) next[v.slug] = normalize(v); });
  return next;
}
async function saveDoc(slug, body){
  const res = await fetch(API + '/grades/' + encodeURIComponent(slug), {
    method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
  if(!res.ok) throw new Error('POST grade: ' + res.status);
}
async function boot(){
  try{ grades = await fetchGrades(); }catch(e){ console.warn('grades fetch failed', e); }
  loadHistory();
  start();
  profiles().then(() => { renderHeader(); if(S.tour === null) renderMain(false); });
  // Light polling picks up a verdict from another tab or a phone on the same
  // wifi within a few seconds; applyRemote only repaints what changed.
  setInterval(async () => { try{ applyRemote(await fetchGrades()); }catch(e){} }, 4000);
  // A recut started before a reload (or from another tab) keeps running on
  // the server -- resume watching it.
  try{
    const d = await (await fetch(API + '/reweigh')).json();
    const here = d.running && (IS_MIX || d.pool === DATA.pool || d.pool === 'mix');
    if(here || (d.queued || []).includes(DATA.pool)){ S.recut = {running: true, quiet: true, seg: 0, log: [], showLog: false}; renderHeader(); watchRecut(); }
  }catch(e){}
}
boot();"""


if __name__ == "__main__":
    main()
