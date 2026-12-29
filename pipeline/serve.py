"""Self-hosted server for Dailies: localhost only, stdlib-only, no deps.

    python3 pipeline/serve.py                 # http://localhost:8420
    python3 pipeline/serve.py --port 9000
    python3 pipeline/serve.py --lan           # also reachable from your phone on the same wifi

Routes:
  /                              -> the active (or only) profile
  /p/<profile>/                  -> that profile's mix reel (or its only pool)
  /p/<profile>/<pool>/           -> one pool's reel
  /posters/<slug>.jpg            -> shared poster cache
  /new                           -> intake form: a new profile (then its first pool)
  /p/<profile>/new               -> start a pool: pick films, grade a mini-reel, keep it
  /p/<profile>/new[?view=web]    -> start a pool: seed & grade, or the related web
  /p/<profile>/<pool>/web        -> a kept pool's related web
  /p/<profile>/profile           -> your name and picture · /avatar serves the picture
  /p/<profile>/pools             -> every pool: rename, order, archive, delete
  /api/films?q=                  local title search (intake form)
  /api/resolve                   POST {q: "Title 1999"} -> look it up on letterboxd
  /api/p/<profile>/intake        POST {text, seeds, keep} -> suggested themes, films, criteria
  /api/p/<profile>/pools         GET cards · POST {title, description, seeds, criteria, lean, verdicts, draft}
                                 -> create, instant first reel, full crawl in the background
  /api/p/<profile>/pools/<pool>  POST {title, description, archived, default} · POST .../delete
  /api/p/<profile>/pool-order    POST {order: [pool, ...]}
  /api/p/<profile>/drafts/<id>   POST to save an unfinished pool · POST .../delete
  /api/p/<profile>/films/<slug>  GET which pools it's in · POST {pool, in}
  /api/p/<profile>/profile       POST {title} · POST /avatar (a jpeg) · POST /avatar/delete
  /api/profiles                  -> [{name, title, avatar, pools}]
  /api/p/<profile>/grades        GET all verdicts · POST /grades/<slug> to set one
  /api/p/<profile>/reweigh       GET status · POST ?pool=<pool|mix> to run the pipeline

Grades land in profiles/<profile>/grades.db: one row per film with the full
seen/unseen verdict the page sends ({slug, title, grade, status, rating,
interest, never, pool, ts} -- see common.verdict; `pool` is the reel it was
graded in).
"""
import argparse
import errno
import json
import mimetypes
import os
import re
import subprocess
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

POSTERS = os.path.join(common.DATA, "posters")
PIPELINE_DIR = os.path.dirname(os.path.abspath(__file__))
PYTHON = sys.executable


_films, _films_mtime, _films_lock = None, None, threading.Lock()
# Films looked up on letterboxd from the intake form this session; the crawl
# writes them to films.jsonl once the pool is created.
_resolved = {}


def films():
    """films.jsonl, reloaded only when a crawl has rewritten it."""
    global _films, _films_mtime
    path = os.path.join(common.DATA, "films.jsonl")
    m = os.path.getmtime(path) if os.path.exists(path) else None
    with _films_lock:
        if _films is None or m != _films_mtime:
            _films, _films_mtime = common.load_films(), m
        return _films


def poster_fallback(slug):
    """Last resort for a poster the build didn't cache: look up its image
    URL and fetch it now."""
    import fetch_posters
    rec = films().get(slug) or _resolved.get(slug) or {}
    fetch_posters.fetch(slug, rec.get("poster"), timeout=10)


_expanded, _expanding, _expand_failed, _expand_lock = set(), {}, {}, threading.Lock()
NEIGHBOURS = 10


def catalogue():
    """The local catalogue plus anything looked up this session."""
    out = dict(films())
    for s, r in list(_resolved.items()):
        out.setdefault(s, r)
    return out


def expand(slugs):
    """Make sure picked films, and the films letterboxd calls similar to them,
    are in the catalogue. Fetches what's missing in the background, about one
    a second; returns how many picks are still being worked on. This is what
    makes a mini-reel possible on a machine that has never crawled."""
    slugs = [s for s in slugs if re.match(r"^[a-z0-9-]+$", s)]
    with _expand_lock:
        have = catalogue()
        for s in slugs:
            if s in _expanded or s in _expanding or time.time() - _expand_failed.get(s, 0) < 60:
                continue
            rec = have.get(s)
            if rec and rec.get("similar") and all(n in have for n in rec["similar"][:NEIGHBOURS]):
                _expanded.add(s)
                continue
            _expanding[s] = True
            threading.Thread(target=_expand_one, args=(s,), daemon=True).start()
        return sum(1 for s in slugs if s in _expanding)


def _expand_one(slug):
    import fetch
    import parse

    def grab(s):
        rec = films().get(s) or _resolved.get(s)
        if not rec:
            page = fetch.film_page(s)
            rec = parse.film(s, page) if page else None
            if rec:
                _resolved[s] = rec
                new[s] = rec
        return rec
    new = {}
    if slug in _resolved:
        new[slug] = _resolved[slug]
    try:
        rec = grab(slug)
        for n in ((rec or {}).get("similar") or [])[:NEIGHBOURS]:
            grab(n)
        if rec and not rec.get("similar"):
            # Letterboxd links this one to nothing; its director is the lead.
            for d, _ in (rec.get("directors") or [])[:1]:
                html = fetch.person_page("director", d) or ""
                for n in list(dict.fromkeys(re.findall(r'data-item-slug="([a-z0-9\-]+)"', html)))[:NEIGHBOURS]:
                    grab(n)
        _expanded.add(slug)
    except Exception as e:  # offline, or letterboxd said no: retry on the next ask
        _expand_failed[slug] = time.time()
        print("  ! couldn't expand %s: %s" % (slug, e))
    finally:
        if new:
            common.save_films(new)
        with _expand_lock:
            _expanding.pop(slug, None)


_prefetching = set()


def prefetch_posters(slugs):
    """Fetch suggested films' posters in the background, so they're cached
    by the time the page asks for them."""
    import fetch_posters
    todo = [s for s in slugs if not fetch_posters.have(s) and s not in _prefetching]
    if not todo:
        return
    _prefetching.update(todo)

    def run():
        try:
            for s in todo:
                rec = films().get(s) or _resolved.get(s) or {}
                fetch_posters.fetch(s, rec.get("poster"), timeout=10)
        finally:
            _prefetching.difference_update(todo)
    threading.Thread(target=run, daemon=True).start()


def _int(v, lo, hi):
    try:
        return max(lo, min(hi, int(v)))
    except (TypeError, ValueError):
        return None


def grade_row(profile, slug, body):
    """A verdict as the page sends it -> a grades.db row."""
    pool = body.get("pool")
    return {
        "slug": slug, "title": body.get("title") or slug,
        "grade": body.get("grade"), "status": body.get("status"),
        "rating": body.get("rating"), "interest": body.get("interest"),
        "never": 1 if body.get("never") else 0,
        "pool": pool if valid_pool(profile, pool) else None,
        "ts": int(time.time() * 1000),
        "src": str(body.get("src") or "")[:16] or None,
        "ms": _int(body.get("ms"), 0, 3600000),
        "explore": 1 if body.get("explore") else 0,
    }


def valid_profile(name):
    return bool(common.NAME_RE.match(name or "")) and name in common.list_profiles()


def valid_pool(profile, name):
    return bool(common.NAME_RE.match(name or "")) and name in common.pools(profile)


# label, script, extra env, soft (a nonzero exit is logged and skipped rather
# than aborting -- grading-feedback steps are refinements, not required to
# produce a new reel), extra args.
def _pool_steps(profile, pool):
    P = common.paths(profile, pool)
    iter_n = common.next_iteration(P.reports)
    env = {"CINESCOPE_PROFILE": profile, "CINESCOPE_POOL": pool}
    e = lambda **kw: dict(env, **kw)
    return [
        ("%s: pull grades" % pool,    "pull_grades.py",   e(),            True),
        ("%s: tune weights" % pool,   "tune.py",          e(),            True, ["--apply"]),
        ("%s: promote seeds" % pool,  "promote_seeds.py", e(),            True),
        ("%s: crawl" % pool,          "crawl.py",         e(),            False),
        ("%s: score" % pool,          "score.py",         e(),            False),
        ("%s: report" % pool,         "report.py",        e(ITER=iter_n), True),
        ("%s: fetch posters" % pool,  "fetch_posters.py", e(),            True),
        ("%s: build ui" % pool,       "build_ui.py",      e(ITER=iter_n, MODE="local"), False),
    ]


def _pipeline_steps(profile, pool):
    names = common.active_pools(profile) if pool == common.MIX else [pool]
    steps = []
    for name in names:
        steps += _pool_steps(profile, name)
    env = {"CINESCOPE_PROFILE": profile}
    steps.append(("update keepers", "update_keepers.py",
                  dict(env, CINESCOPE_POOL=names[0]), True))
    if len(common.active_pools(profile)) > 1:
        steps.append(("build mix", "build_ui.py",
                      dict(env, CINESCOPE_POOL=common.MIX, MODE="local"), True))
    return steps


pipeline_lock = threading.Lock()
pipeline_queue = []   # (profile, pool) waiting for the running one to finish
pipeline_state = {"running": False, "log": [], "error": None, "step": None,
                  "profile": None, "pool": None, "started_at": None, "done_at": None}


def _log(line):
    with pipeline_lock:
        pipeline_state["log"].append(line)
        pipeline_state["log"] = pipeline_state["log"][-500:]  # a status feed, not an archive


def _run_step(label, script, env_extra, args=None):
    _log("== %s ==" % label)
    with pipeline_lock:
        pipeline_state["step"] = label
    env = dict(os.environ)
    env.update(env_extra)
    cmd = [PYTHON, os.path.join(PIPELINE_DIR, script)] + (args or [])
    proc = subprocess.Popen(cmd, cwd=PIPELINE_DIR, env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, bufsize=1)
    for line in proc.stdout:
        _log(line.rstrip())
    proc.wait()
    return proc.returncode


def _run_pipeline(profile, pool):
    try:
        for step in _pipeline_steps(profile, pool):
            label, script, env_extra, soft = step[:4]
            args = step[4] if len(step) > 4 else None
            rc = _run_step(label, script, env_extra, args)
            if rc != 0:
                _log("-- %s exited %d%s --" % (label, rc, " (continuing, non-essential)" if soft else ""))
                if not soft:
                    with pipeline_lock:
                        pipeline_state["error"] = "%s failed (exit %d) -- see log above" % (label, rc)
                    return
        _log("== done ==")
    except Exception as e:
        _log("!! crashed: %s" % e)
        with pipeline_lock:
            pipeline_state["error"] = str(e)
    finally:
        with pipeline_lock:
            pipeline_state["running"] = False
            pipeline_state["step"] = None
            pipeline_state["done_at"] = time.time()
            nxt = pipeline_queue.pop(0) if pipeline_queue else None
        if nxt and valid_profile(nxt[0]) and (nxt[1] == common.MIX or valid_pool(*nxt)):
            start_pipeline(*nxt, queue=True)


def start_pipeline(profile, pool, queue=False):
    """Run the whole loop for a pool. With queue=True it waits its turn when
    something else is running, instead of being refused."""
    with pipeline_lock:
        if pipeline_state["running"]:
            if queue and (profile, pool) not in pipeline_queue:
                pipeline_queue.append((profile, pool))
            return queue
        pipeline_state.update(running=True, log=[], error=None, step=None, profile=profile,
                              pool=pool, started_at=time.time(), done_at=None)
    threading.Thread(target=_run_pipeline, args=(profile, pool), daemon=True).start()
    return True


# A pool searches again by itself once it has this many new verdicts to learn
# from, or a few once its reel has nearly run out. CINESCOPE_AUTO=0 stops it.
AUTO_AFTER = int(os.environ.get("CINESCOPE_AUTO", "25"))
_auto_lock, _auto_at = threading.Lock(), {}


def auto_search(profile, slug):
    """After a verdict on `slug`: start a search for any pool that's due one."""
    if not AUTO_AFTER or not _auto_lock.acquire(blocking=False):
        return
    try:
        import poolops
        import pools
        asg = pools.assign(profile, common.read_db_grades(profile), films())
        mine = pools.pools_of(asg, slug)
        for p in poolops.overview(profile, films())["pools"]:
            key = (profile, p["name"])
            due = p["new"] >= AUTO_AFTER or (p["to_grade"] <= 5 and p["new"] >= 3)
            # The wait keeps a search that fails from starting over on every verdict.
            if p["name"] in mine and not p["archived"] and p["cut_at"] and due \
                    and not touching(*key) and time.time() - _auto_at.get(key, 0) > 300:
                _auto_at[key] = time.time()
                start_pipeline(profile, p["name"], queue=True)
    except Exception as e:
        print("  ! automatic search: %r" % e)
    finally:
        _auto_lock.release()


def touching(profile, pool):
    """Is a run using this pool's files right now, or about to?"""
    with pipeline_lock:
        busy = pipeline_state["running"] and pipeline_state["profile"] == profile \
            and pipeline_state["pool"] in (pool, common.MIX)
        return busy or (profile, pool) in pipeline_queue


def quick_cut(profile, pool):
    """A first reel from films already on disk: score and build, no network.
    Takes a second or two, so there's something to grade while the crawl runs."""
    env = dict(os.environ, CINESCOPE_PROFILE=profile, CINESCOPE_POOL=pool, MODE="local",
               ITER="00", POSTERS="0")
    for script in ("score.py", "build_ui.py"):
        p = subprocess.run([PYTHON, os.path.join(PIPELINE_DIR, script)], cwd=PIPELINE_DIR, env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if p.returncode:
            print("  ! quick cut of %s/%s: %s" % (profile, pool, p.stdout[-400:]))
            return False
    return True


_mix_lock = threading.Lock()


def rebuild_mix(profile):
    """The mix page lists every active pool, so it's stale once one is
    archived, deleted or moved. Rebuild it from the scores on disk."""
    def run():
        with _mix_lock:
            if len(common.active_pools(profile)) > 1:
                subprocess.run([PYTHON, os.path.join(PIPELINE_DIR, "build_ui.py")], cwd=PIPELINE_DIR,
                               env=dict(os.environ, CINESCOPE_PROFILE=profile, CINESCOPE_POOL=common.MIX,
                                        MODE="local", POSTERS="0"),
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    threading.Thread(target=run, daemon=True).start()


_fresh_lock, _fresh_failed = threading.Lock(), set()


def freshen(profile, pool, path):
    """Grading pages are files, built at each recut. If this one was built by
    an older version, build it again from the same scores before showing it,
    so an update reaches every profile and pool. No scoring, no network."""
    ui = common.ui_version()
    old = lambda: ('name="cinescope-ui" content="%s"' % ui) not in open(path, encoding="utf-8").read(1000)
    if (path, ui) in _fresh_failed or not old() or touching(profile, pool):
        return
    with _fresh_lock:
        if not old():
            return
        data = {}
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("const DATA = "):
                    data = json.loads(line[13:].rstrip().rstrip(";"))
                    break
        # Still the same cut: keep its date, which "since the last recut" and
        # the page's undo history go by.
        names = common.active_pools(profile) if pool == common.MIX else [pool]
        cuts = [os.path.getmtime(p) * 1000 for p in (common.paths(profile, n).scores for n in names) if os.path.exists(p)]
        built = min([data.get("built_at") or time.time() * 1000] + ([max(cuts)] if cuts else []))
        env = dict(os.environ, CINESCOPE_PROFILE=profile, CINESCOPE_POOL=pool, MODE="local", POSTERS="0",
                   ITER=str(data.get("iteration") or ""), BUILT_AT=str(int(built)))
        p = subprocess.run([PYTHON, os.path.join(PIPELINE_DIR, "build_ui.py")], cwd=PIPELINE_DIR, env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if p.returncode:   # the old page still works; don't try again on every visit
            _fresh_failed.add((path, ui))
            print("  ! couldn't update %s: %s" % (path, p.stdout[-400:]))


def intake_html(profile=None, draft=None):
    import intake_page
    if profile is None:
        return intake_page.new_profile([
            {"name": k, "description": v.get("description", "")} for k, v in common.SCALES.items()])
    names = common.pools(profile)
    built = [n for n in names if os.path.exists(common.paths(profile, n).dailies)]
    import intake
    sc = common.scale(common.config(profile=profile))
    return intake_page.start(
        profile,
        titles=[common.pool_title(e, n) for n, e in common.load_profile(profile)["pools"].items()],
        back=("/p/%s/%s/" % (profile, built[0])) if built else "/",
        scale={k: sc[k] for k in ("hit_min", "miss_max", "dislike_max", "rating_tips", "interest_tips")},
        starters=intake.starters(), gem_max=common.config(profile=profile).get("gem_max_rating_count") or 0, draft=intake.load_draft(profile, draft) if draft else None)


def web_html(profile, draft=None, pool=None):
    import intake
    import poolops
    import web_page
    sc = common.scale(common.config(profile=profile))
    have, names = films(), common.pools(profile)
    built = [n for n in names if os.path.exists(common.paths(profile, n).dailies)]
    known = [intake.film_card(have[s["slug"]]) for s in intake.starters() if s["slug"] in have]
    return web_page.page(profile, [common.pool_title(e, n) for n, e in common.load_profile(profile)["pools"].items()],
                         {k: sc[k] for k in ("hit_min", "miss_max", "dislike_max", "rating_tips", "interest_tips")}, known[:12],
                         gem_max=common.config(profile=profile).get("gem_max_rating_count") or 0, draft=intake.load_draft(profile, draft) if draft else None,
                         back=("/p/%s/%s/" % (profile, pool or built[0])) if pool or built else "/",
                         pool=poolops.web(profile, pool, have) if pool else None)


def pools_html(profile):
    import pools_page
    return pools_page.page(profile)


def building_html(profile, pool):
    import intake_page
    seeds = bool(common.read_seeds(common.paths(profile, pool).seeds))
    others = [n for n in common.pools(profile)
              if n != pool and os.path.exists(common.paths(profile, n).dailies)]
    back = ("/p/%s/%s/" % (profile, others[0]), "\u2190 Back to %s" % others[0]) if others \
        else ("/p/%s/new" % profile, "New pool")
    return intake_page.building(profile, pool, seeds, *back)


class Handler(BaseHTTPRequestHandler):
    server_version = "DailiesLocal/3"

    def log_message(self, fmt, *args):
        sys.stderr.write("  %s - %s\n" % (self.address_string(), fmt % args))

    def _json(self, code, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _redirect(self, where):
        self.send_response(302)
        self.send_header("Location", where)
        self.end_headers()

    def _html(self, text, code=200):
        body = text.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _file(self, path, content_type=None):
        if not os.path.isfile(path):
            self.send_error(404, "not found")
            return
        ctype = content_type or mimetypes.guess_type(path)[0] or "application/octet-stream"
        data = open(path, "rb").read()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache" if ctype.startswith("text/html") else "max-age=86400")
        self.end_headers()
        self.wfile.write(data)

    def _page(self, profile, pool=None):
        names = common.pools(profile)
        if pool is None:
            if len(common.active_pools(profile)) > 1:
                path = os.path.join(common.profile_dir(profile), "dailies.html")
                if os.path.exists(path):
                    freshen(profile, common.MIX, path)
                    return self._file(path, "text/html; charset=utf-8")
            pool = common.pool_name(profile) if names else None
            if pool is None:
                return self._redirect("/p/%s/new" % profile)
            return self._redirect("/p/%s/%s/" % (profile, pool))
        path = common.paths(profile, pool).dailies
        if not os.path.exists(path):
            return self._html(building_html(profile, pool))
        freshen(profile, pool, path)
        return self._file(path, "text/html; charset=utf-8")

    def do_GET(self):
        parsed = urllib.parse.urlsplit(self.path)
        parts = [urllib.parse.unquote(p) for p in parsed.path.split("/") if p]

        if not parts:
            if not common.list_profiles():
                return self._redirect("/new")
            try:
                return self._redirect("/p/%s/" % common.profile_name())
            except SystemExit as e:
                return self._html("<pre>%s</pre>" % e, 404)

        if parts[0] == "posters" and len(parts) == 2:
            safe = os.path.basename(parts[1])  # no path traversal
            if safe.endswith(".jpg") and not os.path.isfile(os.path.join(POSTERS, safe)):
                poster_fallback(safe[:-4])
            return self._file(os.path.join(POSTERS, safe), "image/jpeg")

        if parts == ["new"]:
            return self._html(intake_html())

        if parts == ["api", "films"]:
            import intake
            q = (urllib.parse.parse_qs(parsed.query).get("q") or [""])[0]
            have = catalogue()
            return self._json(200, (intake.search(have, q) + intake.search_starters(q, have))[:8])

        if len(parts) in (3, 4) and parts[0] == "p" and parts[2] == "try" and valid_profile(parts[1]):
            return self._redirect("/p/%s/new?view=web" % parts[1])   # where the web used to live

        if len(parts) == 4 and parts[0] == "p" and parts[3] == "web" and valid_profile(parts[1]) \
                and valid_pool(parts[1], parts[2]):
            return self._html(web_html(parts[1], pool=parts[2]))

        if parts[0] == "p" and len(parts) in (2, 3):
            if not valid_profile(parts[1]):
                return self.send_error(404, "no such profile")
            if len(parts) == 3 and parts[2] == "new":
                qs = urllib.parse.parse_qs(parsed.query)
                did, view = (qs.get("draft") or [None])[0], (qs.get("view") or [None])[0]
                return self._html((web_html if view == "web" else intake_html)(parts[1], did))
            if len(parts) == 3 and parts[2] == "pools":
                return self._html(pools_html(parts[1]))
            if len(parts) == 3 and parts[2] == "profile":
                import profile_page
                return self._html(profile_page.page(parts[1]))
            if len(parts) == 3 and parts[2] == "avatar":
                return self._file(common.avatar_path(parts[1]), "image/jpeg")
            if len(parts) == 3:
                if not valid_pool(parts[1], parts[2]):
                    return self.send_error(404, "no such pool")
                return self._page(parts[1], parts[2])
            return self._page(parts[1])

        if parts == ["api", "profiles"]:
            out = []
            for n in common.list_profiles():
                pools_ = common.load_profile(n).get("pools") or {}
                out.append({"name": n, "title": common.profile_title(n), "avatar": common.avatar_url(n),
                            "pools": list(pools_),
                            "pool_info": [{"name": k, "title": common.pool_title(v, k),
                                           "archived": bool((v or {}).get("archived")),
                                           "description": (v or {}).get("description", "")}
                                          for k, v in pools_.items()]})
            return self._json(200, out)

        if len(parts) == 4 and parts[:2] == ["api", "p"] and valid_profile(parts[2]):
            profile = parts[2]
            if parts[3] == "grades":
                rows = common.read_db_grades(profile)
                return self._json(200, [dict(r, never=bool(r.get("never"))) for r in rows.values()])
            if parts[3] == "reweigh":
                with pipeline_lock:
                    st = dict(pipeline_state)
                mine = st["profile"] == profile
                return self._json(200, {
                    "running": st["running"] and mine, "busy_elsewhere": st["running"] and not mine,
                    "step": st["step"] if mine else None, "error": st["error"] if mine else None,
                    "log": st["log"][-120:] if mine else [], "pool": st["pool"] if mine else None,
                    "started_at": st["started_at"], "done_at": st["done_at"],
                    "queued": [p for who, p in list(pipeline_queue) if who == profile],
                })
            if parts[3] == "pools":
                import poolops
                return self._json(200, poolops.overview(profile, films()))

        if len(parts) == 5 and parts[:2] == ["api", "p"] and valid_profile(parts[2]) and parts[3] == "films":
            import poolops
            return self._json(200, poolops.film_pools(parts[2], parts[4], films()))

        self.send_error(404, "not found")

    @common.edits
    def _edit_profile(self, profile, what):
        import profile_page
        path = common.avatar_path(profile)
        if what == ["profile"]:
            body = self._body()
            if body is None or not isinstance(body.get("title"), str):
                return self._json(400, {"error": "bad json"})
            title = " ".join(body["title"].split())[:40]
            for n in common.list_profiles():
                if n != profile and title.lower() in (n.lower(), common.profile_title(n).lower()):
                    return self._json(400, {"error": "Someone else here already goes by %s." % title})
            prof = common.load_profile(profile)
            prof.pop("title", None)
            if title and title != profile:
                prof["title"] = title
            common.save_profile(prof, profile)
        elif what == ["avatar"]:
            # The page crops to a small jpeg first, which also drops anything
            # the camera recorded, such as where a photo was taken.
            length = int(self.headers.get("Content-Length", 0) or 0)
            if not 0 < length <= 1 << 20:
                self.close_connection = True
                return self._json(413, {"error": "That picture is too big."})
            data = self.rfile.read(length)
            if len(data) != length or not data.startswith(b"\xff\xd8\xff"):
                return self._json(400, {"error": "That isn't a JPEG picture."})
            tmp = "%s.%d.tmp" % (path, threading.get_ident())
            with open(tmp, "wb") as fh:
                fh.write(data)
            os.replace(tmp, path)
        elif os.path.exists(path):
            os.remove(path)
        return self._json(200, dict(profile_page.info(profile), ok=True))

    def _body(self):
        length = int(self.headers.get("Content-Length", 0) or 0)
        if length > 1 << 20:
            return None
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            return None
        return body if isinstance(body, dict) else None

    def do_POST(self):
        parsed = urllib.parse.urlsplit(self.path)
        parts = [urllib.parse.unquote(p) for p in parsed.path.split("/") if p]
        query = urllib.parse.parse_qs(parsed.query)

        # There are no logins, so don't let some other website you have open
        # post to this server through your browser.
        origin = self.headers.get("Origin")
        if origin and urllib.parse.urlsplit(origin).netloc != self.headers.get("Host"):
            return self._json(403, {"error": "cross-site request refused"})

        if parts == ["api", "profiles"]:
            import intake
            body = self._body()
            if body is None:
                return self._json(400, {"error": "bad json"})
            err = intake.create_profile(str(body.get("name") or ""), str(body.get("scale") or "standard"))
            if err:
                return self._json(400, {"error": err})
            return self._json(200, {"ok": True, "url": "/p/%s/new" % body["name"]})

        if parts == ["api", "resolve"]:
            import intake
            import resolve
            body = self._body()
            if body is None:
                return self._json(400, {"error": "bad json"})
            title, year = intake.parse_title(str(body.get("q") or "")[:200])
            if len(title) < 2:
                return self._json(400, {"error": "type a title first"})
            try:
                recs = resolve.lookup(title, year)
            except Exception as e:
                return self._json(502, {"error": "letterboxd didn't answer (%s)" % e.__class__.__name__})
            if not recs:
                return self._json(404, {"error": "letterboxd has nothing at \u201c%s\u201d. Check the "
                                                  "spelling, or use the exact title%s." % (
                                                      title, "" if year else " and add the year")})
            for rec in recs:
                _resolved[rec["slug"]] = rec
            return self._json(200, {"ok": True, "films": [
                dict(intake.film_card(rec), exact=bool(year) and rec.get("year") == year,
                     count=rec.get("rating_count") or 0) for rec in recs]})

        if len(parts) < 4 or parts[:2] != ["api", "p"] or not valid_profile(parts[2]):
            return self.send_error(404, "not found")
        profile = parts[2]

        if parts[3:] in (["profile"], ["avatar"], ["avatar", "delete"]):
            return self._edit_profile(profile, parts[3:])

        if len(parts) == 4 and parts[3] == "intake":
            import intake
            body = self._body()
            if body is None:
                return self._json(400, {"error": "bad json"})
            strs = lambda k, n: [str(x) for x in (body.get(k) or []) if isinstance(x, (str, int))][:n]
            picks = body.get("picks") if isinstance(body.get("picks"), dict) else None
            if picks:
                picks = {k: (v if isinstance(v, (int, float)) and not isinstance(v, bool) else None)
                         for k, v in picks.items()}
            seeds = strs("seeds", 40)
            fetching = expand(seeds)
            exclude = strs("exclude", 400)
            if body.get("reel"):  # don't deal films this person has already judged
                exclude += [s for s, r in common.read_db_grades(profile).items() if common.verdict(r)]
            signals = [(str(x[0]), float(x[1])) for x in (body.get("signals") or [])[-200:]
                       if isinstance(x, list) and len(x) == 2 and isinstance(x[1], (int, float))]
            out = intake.suggest(films(), common.config(profile=profile),
                                 str(body.get("text") or "")[:2000], seeds,
                                 extra=dict(_resolved), removed=strs("removed", 80),
                                 picks=picks, exclude=exclude,
                                 signals=signals, cut=common.clean_cut(body.get("cut")),
                                 feelings=intake.clean_criteria({"feelings": body.get("feelings")}).get("feelings"))
            out["fetching"] = fetching
            out["offline"] = any(time.time() - _expand_failed.get(s, 0) < 60 for s in seeds)
            prefetch_posters([f["slug"] for f in out["films"]])
            return self._json(200, out)

        if len(parts) == 4 and parts[3] == "feel":
            import moodwork
            body = self._body()
            if not isinstance(body, dict):
                return self._json(400, {"error": "bad json"})
            judged = {s for s, r in common.read_db_grades(profile).items() if common.verdict(r)}
            out = moodwork.think(films(), common.config(profile=profile), body, judged)
            prefetch_posters([f["slug"] for f in out.get("wall") or out.get("pair") or out.get("deal", [])[:3]])
            return self._json(200, out)

        if len(parts) == 4 and parts[3] == "pools":
            import intake
            body = self._body()
            if body is None:
                return self._json(400, {"error": "bad json"})
            title = " ".join(str(body.get("title") or body.get("name") or "").split())[:48]
            if not title:
                return self._json(400, {"error": "give the pool a name"})
            entries = common.load_profile(profile).get("pools") or {}
            if any(common.pool_title(e, n).lower() == title.lower() for n, e in entries.items()):
                return self._json(400, {"error": "there's already a pool called %s" % title})
            name = intake.slug_name(title, entries)
            seeds = [x for x in (body.get("seeds") or []) if isinstance(x, dict)]
            lean = body.get("lean")
            err = intake.create_pool(profile, name, str(body.get("description") or ""), seeds,
                                     body.get("criteria") if isinstance(body.get("criteria"), dict) else {},
                                     lean if isinstance(lean, (int, float)) else None, title=title)
            if err:
                return self._json(400, {"error": err})
            intake.save_notes(profile, name, body.get("notes"))
            if isinstance(body.get("web"), dict):   # so its web reopens where you left it
                import poolops
                poolops.save_web(profile, name, body["web"])
            judged = {s: r for s, r in common.read_db_grades(profile).items() if common.verdict(r)}
            for v in (body.get("verdicts") or [])[:200]:
                if isinstance(v, dict) and re.match(r"^[a-z0-9-]+$", str(v.get("slug") or "")):
                    # A tap while finding a pool never replaces a verdict you
                    # already gave; the film just joins this pool with it.
                    old = judged.get(v["slug"])
                    common.save_grade(profile, dict(old, pool=name) if old
                                      else grade_row(profile, v["slug"], dict(v, pool=name)))
            looked_up = {s["slug"]: _resolved[s["slug"]] for s in seeds
                         if s.get("slug") in _resolved and s["slug"] not in films()}
            if looked_up:
                common.save_films(looked_up)
            intake.drop_draft(profile, str(body.get("draft") or ""))
            if quick_cut(profile, name):
                rebuild_mix(profile)
            started = start_pipeline(profile, name, queue=True)
            return self._json(200, {"ok": True, "started": started, "url": "/p/%s/%s/" % (profile, name)})

        if len(parts) in (5, 6) and parts[3] == "pools" and valid_pool(profile, parts[4]):
            import poolops
            if len(parts) == 6 and parts[5] == "web":
                body = self._body()
                if not isinstance(body, dict) or not isinstance(body.get("state"), dict):
                    return self._json(400, {"error": "bad json"})
                poolops.save_web(profile, parts[4], body["state"],
                                 **({"feelings": body["feelings"]} if "feelings" in body else {}))
                return self._json(200, {"ok": True})
            if len(parts) == 6:
                if parts[5] != "delete":
                    return self.send_error(404, "not found")
                if touching(profile, parts[4]):
                    return self._json(409, {"error": "this pool is being recut. Try again when it finishes."})
                poolops.delete(profile, parts[4])
                rebuild_mix(profile)
                return self._json(200, {"ok": True})
            body = self._body()
            if body is None:
                return self._json(400, {"error": "bad json"})
            err = poolops.update(profile, parts[4], body)
            if err:
                return self._json(400, {"error": err})
            if "archived" in body or "title" in body:
                rebuild_mix(profile)
            return self._json(200, {"ok": True})

        if len(parts) == 4 and parts[3] == "pool-order":
            import poolops
            body = self._body()
            if body is None or not isinstance(body.get("order"), list):
                return self._json(400, {"error": "bad json"})
            poolops.reorder(profile, [str(x) for x in body["order"]])
            rebuild_mix(profile)
            return self._json(200, {"ok": True})

        if len(parts) in (5, 6) and parts[3] == "drafts" and re.match(r"^[a-z0-9]{6,24}$", parts[4]):
            import intake
            if len(parts) == 6:
                if parts[5] != "delete":
                    return self.send_error(404, "not found")
                intake.drop_draft(profile, parts[4])
                return self._json(200, {"ok": True})
            body = self._body()
            if body is None:
                return self._json(400, {"error": "bad json"})
            intake.save_draft(profile, parts[4], {k: body.get(k) for k in (
                "title", "named", "text", "seeds", "picks", "removed", "passed", "verdicts", "stage", "view", "web")})
            return self._json(200, {"ok": True})

        if len(parts) == 5 and parts[3] == "films":
            import poolops
            body = self._body()
            if body is None or not valid_pool(profile, body.get("pool")):
                return self._json(400, {"error": "no such pool"})
            err = poolops.set_film_pool(profile, parts[4], body.get("title"), body["pool"],
                                        bool(body.get("in")), films())
            if err:
                return self._json(400, {"error": err})
            return self._json(200, dict(poolops.film_pools(profile, parts[4], films()), ok=True))

        if len(parts) == 5 and parts[3] == "grades":
            slug = parts[4]
            length = int(self.headers.get("Content-Length", 0))
            try:
                body = json.loads(self.rfile.read(length) or b"{}")
            except ValueError:
                return self._json(400, {"error": "bad json"})
            row = common.save_grade(profile, grade_row(profile, slug, body), undo=bool(body.get("undo")))
            if not body.get("undo") and common.verdict(row):
                threading.Thread(target=auto_search, args=(profile, slug), daemon=True).start()
            return self._json(200, dict(row, ok=True))

        if len(parts) == 4 and parts[3] == "reweigh":
            pool = (query.get("pool") or [common.MIX])[0]
            if pool != common.MIX and not valid_pool(profile, pool):
                return self._json(400, {"error": "no such pool"})
            start_pipeline(profile, pool, queue=True)   # waits its turn if another is going
            return self._json(200, {"ok": True, "started": True})

        self.send_error(404, "not found")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8420)
    ap.add_argument("--lan", action="store_true", help="listen on all interfaces, not just localhost")
    args = ap.parse_args()
    addr = ("0.0.0.0" if args.lan else "127.0.0.1", args.port)
    import reparse
    n = reparse.add_countries()
    if n:
        print("added the country to %d films" % n)
    try:
        httpd = ThreadingHTTPServer(addr, Handler)
    except OSError as e:
        if e.errno != errno.EADDRINUSE:
            raise
        sys.exit("Port %d is taken. Cinescope may be running already: http://localhost:%d\n"
                 "To use another port:  ./serve.sh --port %d" % (args.port, args.port, args.port + 1))
    print("Cinescope is running. Open http://localhost:%d  (ctrl-C to stop)" % args.port)
    print("Your data is in %s" % common.PROFILES)
    print("profiles: %s" % (", ".join(common.list_profiles()) or "none yet, the page will ask who you are"), flush=True)
    # Reading how every film feels takes about 20 seconds the first time only.
    import feelings
    threading.Thread(target=lambda: feelings.load(films()), daemon=True).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")


if __name__ == "__main__":
    main()
