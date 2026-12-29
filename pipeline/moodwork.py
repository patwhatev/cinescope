"""Working out what somebody is after when they can't say it themselves.

The related web (web_page.py) talks to `think`. The page sends everything the
person has done so far; back come the threads (what we believe they're after,
and which films carry each one), more films, and a plain-words read-back. Nothing is stored here,
so undo is just sending less.
"""
import collections
import math
import re

import common
import feelings as fe
import intake
from vectors import dot, unit

NAMES = {
 "adrift": "Adrift", "lonely": "Lonely Hearts", "talk": "Long Talks", "night": "After Dark", "dream": "Dream Logic",
 "off": "Slightly Wrong", "bleak": "No Way Out", "ache": "The Quiet Ache", "yearning": "Longing", "romance": "Falling",
 "tender": "Tender", "silly": "Gloriously Stupid", "deadpan": "Straight Faces", "satire": "Sharp Tongues", "dread": "Slow Dread",
 "scare": "Lights On", "shock": "Too Far", "violence": "Blood", "rush": "Full Speed", "cool": "Cool", "beauty": "Beautiful",
 "slow": "No Hurry", "big": "Big Questions", "memory": "Remembering", "young": "That Age", "family": "Blood Relatives",
 "couple": "Coming Apart", "friends": "Good Company", "road": "On the Move", "crime": "Bad Plans", "puzzle": "Puzzles",
 "undone": "Coming Undone", "misfits": "Misfits", "raw": "Raw", "power": "Angry", "wonder": "Wonder", "future": "Strange Futures",
 "whimsy": "Whimsy", "camp": "Trash", "music": "Loud Music", "hope": "Lighter", "past": "Long Ago"}

STOP = set("""a an and the i im me my of to in on for with it its is are be was that this like something someone some want
wants wanted looking look feel feels feeling film films movie movies about but not no so just really very kind sort of
where who what when how up at by from or as if have has had im id ill you your they them their there more less than too
can cant dont do does make makes made would could tonight watch watching thing things people one mood nothing city
thats film's kinda maybe always never""".split())
# Feelings that take a film over. One you didn't ask for spoils the match,
# however well the rest fits: a horror film set over one long, lonely night is
# still a horror film.
LOUD = ("scare", "violence", "shock", "rush", "silly", "camp")


def believe(state, V):
    """{feeling: weight}. What you say outright counts most, what you say about
    a film next, and what we guess from a bare yes or no least."""
    b = collections.Counter()
    said, _ = fe.from_text(state["text"])
    for k, s in said.items():
        b[k] += 0.9 * s
    for react in state["reacts"]:
        v, w, why = V.get(react["slug"], {}), react["w"], react["say"]
        for k, sign in why.items():
            b[k] += 0.8 * sign
        if w > 0:
            tot = sum(v.values()) or 1.0
            for k, x in v.items():
                if k not in why:
                    b[k] += (0.25 if why else 0.9) * w * x * min(1.0, 3.0 / tot)
        elif w < 0 and not why:
            # A bare no is about something. Blame what this film has that the
            # ones you liked don't, rather than everything in it.
            for k, x in v.items():
                b[k] += 0.35 * w * x * (0.15 if b[k] > 0.3 else 1.0)
    for k, w in state["pulls"].items():      # the last word on that thread
        b[k] = max(b[k], 0.0) + w if w > 0 else min(b[k], 0.0) + w
    return {k: round(max(-1.5, min(2.0, w)), 3) for k, w in b.items() if abs(w) >= 0.06}


def fit(v, b):
    """How well a film's feelings match, 0..1ish. A film has to carry most of
    what you're after, so one strong thread alone doesn't win."""
    # Faint guesses add up to noise, so only the strongest beliefs vote.
    pos = sorted(((w, k) for k, w in b.items() if w > 0), reverse=True)[:6]
    neg = [(w, k) for k, w in b.items() if w < 0]
    tot = sum(w for w, _ in pos)
    s = sum(w * v.get(k, 0.0) for w, k in pos) / tot if tot else 0.0
    if tot:
        s -= 0.3 * max(v.get(k, 0.0) for k in LOUD if b.get(k, 0) < 0.15) if any(b.get(k, 0) < 0.15 for k in LOUD) else 0
    return s + 0.5 * sum(max(w, -1.0) * v.get(k, 0.0) for w, k in neg) / max(1.0, 0.5 * len(neg))


def likeness(a, b):
    na, nb = math.sqrt(sum(x * x for x in a.values())), math.sqrt(sum(x * x for x in b.values()))
    return sum(x * b.get(k, 0.0) for k, x in a.items()) / (na * nb) if na and nb else 0.0


def chips(slug, v, b, n=5):
    """The guesses to offer for "what was it?": what this film is known for,
    the ones reviewers put into words first."""
    top = sorted((k for k, x in v.items() if x >= 0.4),
                 key=lambda k: -(v[k] + (0.35 if fe.said(slug, k) else 0) + 0.2 * (b.get(k, 0) > 0)))
    return [{"id": k, "label": fe.LABEL[k], "said": fe.said(slug, k)[:2]} for k in top[:n]]


def because(slug, v, b, linked):
    """One honest line: the words people used, or the film it sits next to."""
    hits = sorted((k for k, x in v.items() if b.get(k, 0) > 0.15 and x >= 0.4), key=lambda k: -b[k] * v[k])
    out, seen = [], set()
    for k in hits:
        for w in fe.said(slug, k)[:1]:
            if w not in seen and len(out) < 3:
                seen.add(w)
                out.append("\u201c%s\u201d" % w)
    if out:
        s = "People describe it with " + (", ".join(out[:-1]) + " and " + out[-1] if len(out) > 1 else out[0])
        return s + (", and it\u2019s similar to %s" % linked if linked else "")
    if linked:
        return "Similar to %s" % linked
    if hits:
        return "Its closest films share " + " and ".join(fe.LABEL[k][0].lower() + fe.LABEL[k][1:] for k in hits[:2])
    return ""


def readback(b):
    pos = sorted((k for k, w in b.items() if w >= 0.45), key=lambda k: -b[k])[:3]
    neg = sorted((k for k, w in b.items() if w <= -0.45), key=lambda k: b[k])[:1]
    cap = lambda s: s[0].upper() + s[1:] + "."
    return {"lines": [cap(fe.FEELINGS[k][1]) for k in pos] + ["Not %s." % fe.FEELINGS[k][2] for k in neg],
            "ids": pos, "name": ", ".join(NAMES[k] for k in pos[:2])}


def say(r):
    """{feeling: 1 or -1}: the reasons given for one reaction, tapped or
    written. The note wins where they disagree; readings taken back are out."""
    out = {k: 1 if r["w"] > 0 else -1 for k in r["why"]}
    out.update((k, s) for k, s in fe.from_note(r["note"], r["w"] > 0).items() if k not in r["drop"])
    return out


def clean(body):
    """The page's state, checked."""
    ok = lambda s: isinstance(s, str) and re.match(r"^[a-z0-9-]{1,120}$", s)
    num = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool)
    lst = lambda k: body.get(k) if isinstance(body.get(k), list) else []
    pulls = body.get("pulls") if isinstance(body.get("pulls"), dict) else {}
    ids = lambda x: [k for k in x if isinstance(k, str) and k in fe.FEELINGS] if isinstance(x, list) else []
    st = {
        "text": str(body.get("text") or "")[:500],
        "pulls": {k: max(-1.5, min(1.5, float(w))) for k, w in pulls.items() if k in fe.FEELINGS and num(w)},
        "reacts": [{"slug": r["slug"], "w": max(-1.0, min(1.0, float(r["w"]))),
                    "why": ids(r.get("why"))[:8], "note": str(r.get("note") or "")[:240], "drop": ids(r.get("drop"))}
                   for r in lst("reacts")[:200] if isinstance(r, dict) and ok(r.get("slug")) and num(r.get("w"))],
        "exclude": {s for s in lst("exclude")[:600] if ok(s)},
        "wall": body.get("wall") is True, "cut": common.clean_cut(body.get("cut")),
        "skip": list(dict.fromkeys(ids(body.get("skip")))), "shown": {s for s in lst("shown")[:60] if ok(s)}, "hold": ids(body.get("hold"))[:6],
        "picks": intake.clean_criteria(body.get("picks") if isinstance(body.get("picks"), dict) else {}),
    }
    for r in st["reacts"]:
        r["say"] = say(r)
    return st


def think(films, cfg, body, graded=()):
    V, st = fe.load(films), clean(body)
    b = believe(st, V)
    space = _space(films, cfg)
    likes = [r for r in st["reacts"] if r["w"] > 0 and r["slug"] in films]
    seen = {r["slug"] for r in st["reacts"]} | st["exclude"]
    linked, themes = {}, []
    for r in likes:
        for n in films[r["slug"]].get("similar") or ():
            linked.setdefault(n, films[r["slug"]].get("title"))
        themes.append((r["w"], _themes(space, films[r["slug"]])))

    left, by_genre = collections.Counter(), collections.Counter()    # films on offer, for the Filters menu
    rows, opening = [], len(st["reacts"]) < 3
    for s, v in V.items():
        f = films.get(s)
        if not f or common.is_junk(f, cfg) or not common.passes_criteria(f, st["picks"]):
            continue
        if s not in seen and s not in graded and common.in_cut(f, dict(st["cut"], decs=()), cfg):
            left[common.decade(f)] += 1
        if s not in seen and s not in graded and common.in_cut(f, dict(st["cut"], genres=()), cfg):
            by_genre.update(n for _, n in f.get("genres") or [])
        if not common.in_cut(f, st["cut"], cfg):
            continue
        x = fit(v, b) if b else 0.0
        if s in linked:
            x += 0.15
        if themes:
            tv = _themes(space, f)
            x += 0.2 * max(w * dot(tv, t) for w, t in themes)
        x += 0.1 * max(-1.0, min(1.0, (f.get("rating") or 3.0) - 3.2))
        # A documentary about talking isn't "strangers talking until it gets
        # light", and a ten-hour series isn't tonight.
        if any(g == "documentary" for g, _ in f.get("genres") or []):
            x -= 0.25
        if (f.get("runtime") or 0) > 230:
            x -= 0.2
        if opening:   # the first few have to land, so lean on films people know
            x += 0.07 * max(-1.0, min(1.5, math.log10((f.get("rating_count") or 1) / 20000.0)))
        rows.append((x, s))
    rows.sort(reverse=True)

    def card(s):
        v = V.get(s, {})
        return dict(intake.film_card(films[s]), feels=chips(s, v, b), because=because(s, v, b, linked.get(s)))

    fresh = [(x, s) for x, s in rows if s not in seen and s not in graded]
    reel = spread(fresh, V, films, 10, 0.12)
    out = {"beliefs": b, "decades": {d: n for d, n in left.items() if d}, "genres": dict(by_genre), "readback": readback(b), "reel": [card(s) for s in reel],
           "threads": threads(b, rows, V, films, likes, seen, graded, st), "unread": unread(st["text"])}
    out["reacted"] = {r["slug"]: card(r["slug"]) for r in st["reacts"][-60:] if r["slug"] in films}
    if st["wall"]:
        out["wall"] = [card(s) for s in spread(fresh, V, films, 40, 0.12)]
    out["heard"] = {r["slug"]: [{"id": k, "label": fe.LABEL[k], "sign": s}
                                for k, s in fe.from_note(r["note"], r["w"] > 0).items() if k not in r["drop"]]
                    for r in st["reacts"] if r["note"]}
    out["seeds"] = seeds(st, V, films, b, reel)
    return out


_cache = {}


def _space(films, cfg):
    V = fe.load(films)      # rebuilt when the feelings are, not on every crawled film
    if _cache.get("of") is not V:
        _cache.update(of=V, v=intake.Vocab(films, cfg).space, t={})
    return _cache["v"]


def _themes(space, f):
    t = _cache["t"].get(f["slug"])
    if t is None:
        t = _cache["t"][f["slug"]] = unit({k: x for k, x in space.vec(f).items() if not k.startswith("genres:")})
    return t


def spread(rows, V, films, n, penalty):
    """Best first, each pick paying for resembling the ones before it."""
    pool, got = list(rows[:80]), []
    while pool and len(got) < n:
        def worth(row):
            x, s = row
            same = max((likeness(V[s], V[g]) for g in got), default=0.0)
            d = {d for d, _ in films[s].get("directors") or []}
            twin = any(d & {e for e, _ in films[g].get("directors") or []} for g in got)
            return x - penalty * same - (0.15 if twin else 0.0)
        best = max(pool, key=worth)
        pool.remove(best)
        got.append(best[1])
    return got


def threads(b, rows, V, films, likes, seen, graded, st):
    """Six branches with films to show: what we think you're after, strongest
    first, then hunches, then whatever else good matches have in them. Themes
    in `skip` have had their turn, so they only come back when little is left."""
    top = sorted((k for k, w in b.items() if w > 0.05), key=lambda k: -b[k])
    top += [k for k in maybe(b, rows, V, st) if k not in top]
    common_ = collections.Counter()
    for _, s in rows[:300]:
        common_.update(V[s])
    top += [k for k, _ in common_.most_common() if k not in top]
    top = [k for k in top if st["pulls"].get(k, 0) >= 0]
    turn = {k: i for i, k in enumerate(st["skip"])}      # longest ago first
    top = [k for k in top if k not in turn] + sorted((k for k in top if k in turn), key=turn.get)
    # Branches already on screen come first, so each can refill its own gaps.
    hold = [k for k in st["hold"] if st["pulls"].get(k, 0) >= 0]
    top = hold + [k for k in top if k not in hold]
    out, used = [], set(st["shown"])
    for k in top:
        if sum(1 for t in out if t["films"]) == 6:
            break
        mine = [r["slug"] for r in likes if V.get(r["slug"], {}).get(k, 0) >= 0.4]
        new = sorted(((0.6 * V[s].get(k, 0) + x, s) for x, s in (rows if k in hold else rows[:400])
                      if V[s].get(k, 0) >= 0.5 and s not in seen and s not in graded and s not in used), reverse=True)[:3]
        # A branch already on screen may only need its place kept; the page
        # never starts a new one without films.
        if not new and not st["shown"] and st["pulls"].get(k, 0) <= 0:
            continue
        used |= {s for _, s in new}
        out.append({"id": k, "label": fe.LABEL[k], "w": round(b.get(k, 0.05), 2), "sure": st["pulls"].get(k, 0) > 0
                    or any(r["say"].get(k, 0) > 0 for r in st["reacts"]), "liked": mine,
                    "films": [dict(intake.film_card(films[s]), feels=chips(s, V[s], b),
                                   because=because(s, V[s], b, None)) for _, s in new]})
    return {"on": out}


def maybe(b, rows, V, st):
    """Feelings the current matches share that nobody has mentioned yet: the
    thing you might mean and haven't said."""
    near, all_ = collections.Counter(), collections.Counter()
    for x, s in rows[:40]:
        near.update(V[s])
    for v in V.values():
        all_.update(v)
    n = len(V) / 40.0
    lift = {k: near[k] - all_[k] / n for k in near if abs(b.get(k, 0)) < 0.2 and k not in st["pulls"]}
    return [k for k in sorted(lift, key=lambda k: -lift[k]) if lift[k] > 2][:4]


def seeds(st, V, films, b, reel):
    """Films to start the full search from: what you said yes to, best fit
    first, then our own top matches if you've given us fewer than three."""
    yes = {r["slug"]: r["w"] for r in st["reacts"] if r["w"] > 0}
    mine = sorted((s for s in yes if s in films), key=lambda s: -(yes[s] + fit(V.get(s, {}), b)))
    out = mine[:24]
    out += [s for s in reel if s not in out][:max(0, 3 - len(out))]
    return [{"slug": s, "title": films[s].get("title"), "year": films[s].get("year"), "yours": s in yes} for s in out]


def unread(text):
    _, known = fe.from_text(text)
    return [w for w in dict.fromkeys(re.findall(r"[a-z][a-z'\u2019-]+", text.lower()))
            if w.replace("'", "").replace("\u2019", "") not in STOP and w not in known and len(w) > 3
            and not any(p in known for p in re.split(r"[-'\u2019]", w))][:5]
