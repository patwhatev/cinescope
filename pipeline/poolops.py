"""Looking after pools: what the Pools page shows and the changes it makes.

  overview()     one card per pool, plus unfinished drafts
  update()       title, description, default, archive / bring back
  reorder()      the order pools appear in, everywhere
  delete()       remove a pool; its verdicts stay and find a new home
  film_pools() / set_film_pool()   which pools a film is in

A pool's folder and URL name never changes; renaming sets its title. Deleting
moves the folder to profiles/<profile>/trash/, so it can be put back by hand.
"""
import json
import os
import re
import shutil
import time

import common
import intake
import pools

_reel_memo = {}


def reel(profile, name):
    """[card] of the pool's built reel, read back out of its page: the page
    is what you'd be grading, so it's the right thing to count."""
    path = common.paths(profile, name).dailies
    if not os.path.exists(path):
        return []
    m = os.path.getmtime(path)
    if _reel_memo.get(path, (None,))[0] != m:
        cards = []
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("const DATA = "):
                    data = json.loads(line[len("const DATA = "):].rstrip().rstrip(";"))
                    cards = [{k: f.get(k) for k in ("slug", "poster", "triage", "reserve")} for f in data["films"]]
                    break
        _reel_memo[path] = (m, cards)
    return _reel_memo[path][1]


def overview(profile, films):
    prof = common.load_profile(profile)
    rows = common.read_db_grades(profile)
    asg = pools.assign(profile, rows, films)
    sc = common.scale(common.config(profile=profile))
    judged = {s: common.verdict(r, sc) for s, r in rows.items()}
    out = []
    for name, e in (prof.get("pools") or {}).items():
        P = common.paths(profile, name)
        # Scoring dates a cut; the page alone can be rebuilt at any time.
        cut = int(os.path.getmtime(P.scores) * 1000) if os.path.exists(P.scores) else 0
        cards = [c for c in reel(profile, name) if not c["triage"] and not c["reserve"]]
        todo = [c for c in cards if not judged.get(c["slug"])]
        mine = [v for s, v in judged.items() if v and pools.in_pool(asg, s, name)]
        seen = [v for v in mine if v[0] == "rating"]
        hits = sum(1 for v in seen if common.is_hit(v, sc))
        seeds = [s for s, _ in common.read_seeds(P.seeds)]
        art = [c["poster"] for c in todo if c["poster"]][:4]
        if len(art) < 4:
            art += ["/posters/%s.jpg" % s for s in seeds if (films.get(s) or {}).get("poster")][:4 - len(art)]
        out.append({
            "name": name, "title": common.pool_title(e, name),
            "description": (e or {}).get("description") or "",
            "archived": bool((e or {}).get("archived")),
            "default": name == prof.get("default_pool"),
            "seeds": len(seeds), "verdicts": len(mine), "to_grade": len(todo),
            # Verdicts in this pool that its last recut hasn't learned from.
            "new": sum(1 for s, v in judged.items() if v and pools.in_pool(asg, s, name) and (rows[s].get("ts") or 0) > cut),
            # Too few seen films and the rate is noise, so don't show one.
            "hit_rate": round(100.0 * hits / len(seen)) if len(seen) >= 5 else None,
            "cut_at": cut or None,
            "posters": art,
        })
    dr = [{"id": d["id"], "title": d.get("title") or "Untitled", "ts": d.get("ts"),
           "view": d.get("view"), "films": len(d.get("seeds") or []), "graded": len(d.get("verdicts") or {}),
           "posters": [s.get("poster") for s in d.get("seeds") or [] if s.get("poster")][:4]}
          for d in intake.drafts(profile)]
    return {"pools": out, "drafts": dr}


def _pick_default(prof):
    live = [n for n, e in prof["pools"].items() if not (e or {}).get("archived")]
    if prof.get("default_pool") not in live:
        prof["default_pool"] = live[0] if live else next(iter(prof["pools"]), None)


@common.edits
def update(profile, name, body):
    """Apply title / description / archived / default. Returns an error or None."""
    prof = common.load_profile(profile)
    e = prof["pools"][name]
    if "title" in body:
        t = " ".join(str(body["title"] or "").split())[:48]
        if not t:
            return "a pool needs a name"
        if any(common.pool_title(o, n).lower() == t.lower() for n, o in prof["pools"].items() if n != name):
            return "there's already a pool called %s" % t
        if t == name:
            e.pop("title", None)
        else:
            e["title"] = t
    if "description" in body:
        e["description"] = " ".join(str(body["description"] or "").split())[:200]
    if "archived" in body:
        if body["archived"]:
            e["archived"] = True
        else:
            e.pop("archived", None)
    if body.get("default") and not e.get("archived"):
        prof["default_pool"] = name
    _pick_default(prof)
    common.save_profile(prof, profile)
    return None


@common.edits
def reorder(profile, order):
    prof = common.load_profile(profile)
    old = prof["pools"]
    names = [n for n in order if n in old]
    names += [n for n in old if n not in names]   # anything the page didn't know about
    prof["pools"] = {n: old[n] for n in dict.fromkeys(names)}
    common.save_profile(prof, profile)


@common.edits
def delete(profile, name):
    """Remove a pool. Verdicts are about you, not the pool, so they stay: a
    film in another pool settles there, the rest go back to auto-assignment."""
    conn = common.grades_db(profile)
    conn.execute("DELETE FROM memberships WHERE pool=?", (name,))
    for (slug,) in conn.execute("SELECT slug FROM grades WHERE pool=?", (name,)).fetchall():
        nxt = conn.execute("SELECT pool FROM memberships WHERE slug=? ORDER BY pool", (slug,)).fetchone()
        conn.execute("UPDATE grades SET pool=? WHERE slug=?", (nxt[0] if nxt else None, slug))
        if nxt:
            conn.execute("DELETE FROM memberships WHERE slug=? AND pool=?", (slug, nxt[0]))
    conn.commit()
    conn.close()
    prof = common.load_profile(profile)
    entry = prof["pools"].pop(name)
    _pick_default(prof)
    common.save_profile(prof, profile)
    src = common.paths(profile, name).pool_dir
    if os.path.isdir(src):
        dst = os.path.join(common.profile_dir(profile), "trash", "%s-%d" % (name, int(time.time())))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.move(src, dst)
        with open(os.path.join(dst, "pool.json"), "w", encoding="utf-8") as fh:
            json.dump({"name": name, "entry": entry}, fh, indent=2, ensure_ascii=False)


# ---- which pools a film is in ----------------------------------------------------

def film_pools(profile, slug, films):
    prof = common.load_profile(profile)
    rows = common.read_db_grades(profile)
    asg = pools.assign(profile, rows, films)
    mine = pools.pools_of(asg, slug)
    return {"graded": slug in rows and bool(common.verdict(rows[slug])),
            "pools": [{"name": n, "title": common.pool_title(e, n), "in": n in mine,
                       "archived": bool((e or {}).get("archived"))}
                      for n, e in prof["pools"].items()]}


def _drop_hand_seed(path, slug):
    text = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
    head, mark, tail = text.partition(common.SEED_MARKER)
    keep = [ln for ln in head.splitlines(True) if ln.split("|")[0].strip() != slug or ln.lstrip().startswith("#")]
    if len(keep) != len(head.splitlines(True)):
        common.write_text(path, "".join(keep) + mark + tail)


@common.edits
def set_film_pool(profile, slug, title, pool, on, films):
    """Put a film in a pool or take it out. Returns an error or None."""
    if not re.match(r"^[a-z0-9-]+$", slug or ""):
        return "bad film"
    rows = common.read_db_grades(profile)
    asg = pools.assign(profile, rows, films)
    mine = pools.pools_of(asg, slug)
    if on == (pool in mine):
        return None
    if not on and slug in rows and len(mine) == 1:
        return "a rated film stays in at least one pool"
    left = mine + [pool] if on else [p for p in mine if p != pool]
    if not on:
        _drop_hand_seed(common.paths(profile, pool).seeds, slug)
    conn = common.grades_db(profile)
    if on:
        conn.execute("INSERT OR REPLACE INTO memberships VALUES (?,?,'added')", (slug, pool))
    else:
        conn.execute("DELETE FROM memberships WHERE slug=? AND pool=?", (slug, pool))
    if slug in rows and left:
        # Someone sorting by hand means it: pin the home so it stops drifting.
        conn.execute("UPDATE grades SET pool=? WHERE slug=?", (left[0], slug))
        conn.execute("DELETE FROM memberships WHERE slug=? AND pool=?", (slug, left[0]))
        for p in left[1:]:
            conn.execute("INSERT OR IGNORE INTO memberships VALUES (?,?,'added')", (slug, p))
    conn.commit()
    conn.close()
    return None


# ---- a kept pool's related web ----------------------------------------------------

def _web_path(profile, name):
    return os.path.join(common.paths(profile, name).pool_dir, "web.json")


def _read_json(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def web(profile, name, films):
    """What /p/<profile>/<pool>/web opens on: the pool's films with their
    verdicts, oldest first, and what was said there last time."""
    prof, rows = common.load_profile(profile), common.read_db_grades(profile)
    entry = prof["pools"].get(name) or {}
    asg = pools.assign(profile, rows, films)
    hand = {}
    for s, _ in common.read_seeds(common.paths(profile, name).seeds, hand_only=True):
        hand.setdefault(s, len(hand) + 1)   # in the order they were picked
    out = []
    for s in set(asg) | set(asg.also) | set(hand):
        v = common.verdict(rows[s]) if s in rows else None
        if name not in pools.pools_of(asg, s) and s not in hand:
            continue
        if not v and s not in hand and name not in asg.also.get(s, ()):
            continue
        kind, val = v[:2] if v else (None, None)
        out.append({"slug": s, "title": (films.get(s) or {}).get("title") or (rows.get(s) or {}).get("title") or s,
                    "ts": (rows.get(s) or {}).get("ts") or 0, "hand": hand.get(s, 0),
                    "year": (films.get(s) or {}).get("year"),
                    "v": None if not v else {"side": "L", "lv": "nv"} if kind == "never"
                    else {"side": "L" if kind == "interest" else "R", "lv": int(val)}})
    out.sort(key=lambda f: (f["ts"], f["slug"]))
    return {"name": name, "title": common.pool_title(entry, name), "url": "/p/%s/%s/" % (profile, name),
            "picks": (entry.get("settings") or {}).get("criteria") or {}, "films": out,
            "state": (_read_json(_web_path(profile, name)) or {}).get("state") or {}}


@common.edits
def save_web(profile, name, state, **kw):
    """Keep what was said in a pool's web. `feelings` steer its next recut;
    None puts back whatever the pool had before the web was used."""
    import intake
    old = _read_json(_web_path(profile, name)) or {}
    prof = common.load_profile(profile)
    settings = prof["pools"][name].setdefault("settings", {}) if prof["pools"].get(name) else {}
    crit = settings.get("criteria") or {}
    base = old["base"] if "base" in old else crit.get("feelings")
    lst = lambda k: [x for x in state.get(k) or [] if isinstance(x, str)][:600] if isinstance(state.get(k), list) else []
    reacts = [r for r in state.get("reacts") or [] if isinstance(r, dict)][:300] if isinstance(state.get("reacts"), list) else []
    data = {"base": base, "state": {"text": str(state.get("text") or "")[:500], "exclude": lst("exclude"), "skip": lst("skip"),
                                    "pulls": state.get("pulls") if isinstance(state.get("pulls"), dict) else {}, "reacts": reacts}}
    path = _web_path(profile, name)
    common.write_text(path, json.dumps(data, ensure_ascii=False))
    if "feelings" not in kw:
        return
    intake.save_notes(profile, name, [r for r in reacts if r.get("note")])
    f = kw["feelings"]
    new = intake.clean_criteria({"feelings": f if isinstance(f, dict) else base or {}}).get("feelings")
    if new != crit.get("feelings"):
        crit = {k: v for k, v in crit.items() if k != "feelings"}
        if new:
            crit["feelings"] = new
        if crit:
            settings["criteria"] = crit
        else:
            settings.pop("criteria", None)
        common.save_profile(prof, profile)
