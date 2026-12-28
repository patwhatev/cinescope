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
            # Too few seen films and the rate is noise, so don't show one.
            "hit_rate": round(100.0 * hits / len(seen)) if len(seen) >= 5 else None,
            "cut_at": int(os.path.getmtime(P.dailies) * 1000) if os.path.exists(P.dailies) else None,
            "posters": art,
        })
    dr = [{"id": d["id"], "title": d.get("title") or "Untitled", "ts": d.get("ts"),
           "films": len(d.get("seeds") or []), "graded": len(d.get("verdicts") or {}),
           "posters": [s.get("poster") for s in d.get("seeds") or [] if s.get("poster")][:4]}
          for d in intake.drafts(profile)]
    return {"pools": out, "drafts": dr}


def _pick_default(prof):
    live = [n for n, e in prof["pools"].items() if not (e or {}).get("archived")]
    if prof.get("default_pool") not in live:
        prof["default_pool"] = live[0] if live else next(iter(prof["pools"]), None)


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


def reorder(profile, order):
    prof = common.load_profile(profile)
    old = prof["pools"]
    names = [n for n in order if n in old]
    names += [n for n in old if n not in names]   # anything the page didn't know about
    prof["pools"] = {n: old[n] for n in dict.fromkeys(names)}
    common.save_profile(prof, profile)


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
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("".join(keep) + mark + tail)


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
