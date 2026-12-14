"""Grade one pool's recommender against your verdicts, and propose better weights.

Reads every verdict in the pool's grades.csv (see common.verdict): a seen
film's enjoyment rating and a `never` count at full weight, an unseen film's
want-to-see interest at the weight the profile's scale gives it, an
untriaged old grade at full weight. Then:  python3 pipeline/tune.py [--apply]

Reports precision@k, per-channel discrimination (overall and split by
verdict kind), score calibration, and a proposed reweighting from two
fitters: the original correlation nudge ("pearson") and a weighted logistic
regression on hit / not-hit ("logistic").

Backtest gate: verdicts are split by time -- the newest `tune.holdout_share`
are hidden, each fitter is trained on the rest, and every weight set
(current, pearson, logistic) is scored by AUC on the hidden verdicts (seen
ratings only when there are enough: they're the clean labels). `tune.method`
"auto" applies whichever fitter wins; --apply refuses weights that do worse
than the current ones by more than `tune.gate_tolerance`. It also refuses
below `tune.min_rows` graded films with channel snapshots.

Each --apply run appends a line to the pool's history.jsonl, and the report
ends with the trend across recuts. Diagnostics for the grading page's
provenance (how fast each verdict was, whether it was nudged afterwards,
wildcard slots) print when the verdicts carry it.
"""
import collections
import csv
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

P = common.paths()
SC = common.scale(common.config(P.pool))
CH = ("g", "t", "p", "q")
NAMES = {"g": "graph", "t": "theme", "p": "people", "q": "quality"}


def pearson(xs, ys, ws=None):
    n = len(xs)
    if n < 3:
        return 0.0
    ws = ws or [1.0] * n
    tw = sum(ws)
    mx = sum(w * x for w, x in zip(ws, xs)) / tw
    my = sum(w * y for w, y in zip(ws, ys)) / tw
    num = sum(w * (x - mx) * (y - my) for w, x, y in zip(ws, xs, ys))
    dx = math.sqrt(sum(w * (x - mx) ** 2 for w, x in zip(ws, xs)))
    dy = math.sqrt(sum(w * (y - my) ** 2 for w, y in zip(ws, ys)))
    return num / (dx * dy) if dx and dy else 0.0


def ranks(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    out = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            out[order[k]] = (i + j) / 2.0
        i = j + 1
    return out


def spearman(xs, ys):
    return pearson(ranks(xs), ranks(ys))


CROWD_TIERS = ((0.0, 2.8), (2.8, 3.5), (3.5, 5.01))


def crowd_agreement(all_rows, films):
    """Does letterboxd's average rating track your own taste? Measured on
    films you've watched -- the only clean labels: the cards show the
    letterboxd rating while you triage, so want-to-see/never verdicts are
    partly the crowd's opinion echoed back (the interest row shows how much).
    Re-check before leaning on the quality channel or any crowd-rating gate."""
    print("-- crowd agreement (your ratings vs letterboxd average) " + "-" * 10)
    seen, triage = [], []
    for r in all_rows:
        rec = films.get(r["slug"]) or {}
        lb = rec.get("rating")
        if not lb:
            continue
        if r["kind"] == "rating":
            seen.append((float(lb), r["val"], r))
        elif r["kind"] in ("interest", "never"):
            triage.append((float(lb), r["val"]))
    if len(seen) < 10:
        print("  only %d seen+rated films with a letterboxd rating — too few to judge" % len(seen))
        return
    rho = spearman([x for x, _, _ in seen], [y for _, y, _ in seen])
    print("  seen + rated   n=%-4d spearman %+.3f   <- the real test" % (len(seen), rho))
    if len(triage) >= 10:
        print("  triage labels  n=%-4d spearman %+.3f   (crowd rating was on screen)"
              % (len(triage), spearman([x for x, _ in triage], [y for _, y in triage])))
    for lo, hi in CROWD_TIERS:
        t = [y for x, y, _ in seen if lo <= x < hi]
        if t:
            print("  letterboxd %.1f-%.1f  n=%-3d your mean %.2f  liked(%d+) %3.0f%%"
                  % (lo, min(hi, 5.0), len(t), sum(t) / len(t), SC["hit_min"],
                     100.0 * sum(y >= SC["hit_min"] for y in t) / len(t)))
    below = [(x, y, r) for x, y, r in seen if y >= SC["hit_min"] and x < CROWD_TIERS[2][0]]
    if below:
        themes = collections.Counter()
        for _, _, r in below:
            for _, n in (films.get(r["slug"]) or {}).get("mini_themes") or []:
                themes[n] += 1
        print("  liked despite the crowd (<%.1f): %d — %s"
              % (CROWD_TIERS[2][0], len(below), ", ".join(
                  "%s %.1f" % (r["title"], x) for x, _, r in sorted(below, key=lambda b: b[0])[:8])))
        if themes:
            print("    common themes: %s" % ", ".join("%s x%d" % kv for kv in themes.most_common(3)))
    if rho < 0.15:
        print("  verdict: the crowd does NOT predict what you enjoy — keep quality low, no rating floor")
    else:
        print("  verdict: the crowd tracks your taste (rho %.2f) — a quality boost / floor is worth a holdout test" % rho)


def auc(scores, labels):
    """Probability a random hit outscores a random miss (Mann-Whitney)."""
    pos = [s for s, y in zip(scores, labels) if y]
    neg = [s for s, y in zip(scores, labels) if not y]
    if not pos or not neg:
        return None
    r = ranks(list(scores))
    rp = sum(ri for ri, y in zip(r, labels) if y)
    return (rp - len(pos) * (len(pos) - 1) / 2.0) / (len(pos) * len(neg))


def lin(w, ch):
    return sum(w[NAMES[c]] * ch[c] for c in CH)


def norm(w):
    tot = sum(w.values()) or 1.0
    return {k: round(v / tot, 3) for k, v in w.items()}


def fit_pearson(rows, old, lam):
    """The original nudge: each weight moves by its channel's weighted
    correlation with the 0-5 verdict value."""
    ws = [r["weight"] for r in rows]
    vals = [r["val"] for r in rows]
    out = {}
    for c in CH:
        rc = pearson([r["channels"][c] for r in rows], vals, ws)
        out[NAMES[c]] = max(0.02, old[NAMES[c]] * (1 + lam * rc))
    return norm(out)


def fit_logistic(rows, old, hit_min, iters=600, lr=0.4, l2=0.05):
    """Weighted logistic regression of hit (value >= hit_min) on the four
    channels. Learns how much each channel *separates* hits from misses
    rather than how much it co-moves with a 0-5 number -- so a "never" (0)
    and a "no" (1) count the same, and the strength of a verdict only
    enters through its training weight. Coefficients are clipped at a floor
    and blended halfway with the current weights so one recut can't swing
    the mix wholesale."""
    if not rows:
        return dict(old)
    xs = [[r["channels"][c] for c in CH] for r in rows]
    ys = [1.0 if r["val"] >= hit_min else 0.0 for r in rows]
    ws = [r["weight"] for r in rows]
    tw = sum(ws)
    mu = [sum(w * x[j] for w, x in zip(ws, xs)) / tw for j in range(4)]
    sd = [math.sqrt(sum(w * (x[j] - mu[j]) ** 2 for w, x in zip(ws, xs)) / tw) or 1.0
          for j in range(4)]
    zs = [[(x[j] - mu[j]) / sd[j] for j in range(4)] for x in xs]
    b, b0 = [0.0] * 4, 0.0
    for _ in range(iters):
        g, g0 = [0.0] * 4, 0.0
        for z, y, w in zip(zs, ys, ws):
            t = b0 + sum(bj * zj for bj, zj in zip(b, z))
            p = 1.0 / (1.0 + math.exp(-max(-30, min(30, t))))
            e = w * (p - y)
            g0 += e
            for j in range(4):
                g[j] += e * z[j]
        b0 -= lr * g0 / tw
        b = [bj - lr * (gj / tw + l2 * bj) for bj, gj in zip(b, g)]
    # Back to raw-channel scale: a coefficient on a standardised channel
    # divided by its spread is that channel's weight on the raw value.
    raw = {NAMES[c]: max(0.0, b[j] / sd[j]) for j, c in enumerate(CH)}
    if not any(raw.values()):
        return dict(old)
    raw = norm(raw)
    return norm({k: max(0.02, 0.5 * old[k] + 0.5 * raw[k]) for k in old})


def backtest(rows, old, cfg, hit_min):
    """Time-split holdout: fit on the older verdicts, score the newest."""
    t = cfg.get("tune", {})
    share = t.get("holdout_share", 0.25)
    srt = sorted(rows, key=lambda r: r["ts"] or 0)
    n_test = int(len(srt) * share)
    if n_test < 15 or len(srt) - n_test < 15:
        return None
    train, test = srt[:-n_test], srt[-n_test:]
    seen = [r for r in test if r["kind"] == "rating"]
    ys_seen = [r["val"] >= hit_min for r in seen]
    use_seen = len(seen) >= 12 and 0 < sum(ys_seen) < len(seen)
    evalset = seen if use_seen else test
    labels = [r["val"] >= hit_min for r in evalset]
    cands = {
        "current": dict(old),
        "pearson": fit_pearson(train, old, t.get("learning_rate", 0.6)),
        "logistic": fit_logistic(train, old, hit_min),
    }
    out = {"n_train": len(train), "n_test": len(evalset),
           "labels": "seen ratings" if use_seen else "all verdicts", "auc": {}, "p_top": {}}
    k = max(5, len(evalset) // 5)
    for name, w in cands.items():
        sc = [lin(w, r["channels"]) for r in evalset]
        out["auc"][name] = auc(sc, labels)
        top = sorted(zip(sc, labels), key=lambda x: -x[0])[:k]
        out["p_top"][name] = sum(y for _, y in top) / float(len(top))
    out["k"] = k
    return out


def provenance(all_rows):
    """How verdicts were given, from the page's src/ms/explore columns."""
    rows = [r for r in all_rows if r.get("src") or r.get("ms") or r.get("explore")]
    if not rows:
        return
    print("-- how you graded (page provenance) " + "-" * 29)
    by = collections.Counter(r.get("src") or "?" for r in rows)
    print("  " + " · ".join("%s %d" % kv for kv in by.most_common()))
    timed = sorted(r["ms"] for r in rows if r.get("ms"))
    if timed:
        med = timed[len(timed) // 2]
        print("  median time on card %.1fs  (n=%d)" % (med / 1000.0, len(timed)))
        seen = [r for r in rows if r["kind"] == "rating" and r.get("ms")]
        if len(seen) >= 10:
            fast = [r for r in seen if r["ms"] <= med]
            slow = [r for r in seen if r["ms"] > med]
            hr = lambda xs: 100.0 * sum(r["val"] >= SC["hit_min"] for r in xs) / max(1, len(xs))
            print("  seen hit rate: quick calls %.0f%% (n=%d) · slow calls %.0f%% (n=%d)"
                  % (hr(fast), len(fast), hr(slow), len(slow)))
    nudged = by.get("nudge", 0)
    if nudged:
        print("  %d verdicts were refined a rung after the fact (%.0f%%) — "
              "a high share means the first two keys land in the wrong place"
              % (nudged, 100.0 * nudged / len(rows)))
    wild = [r for r in all_rows if r.get("explore")]
    if wild:
        rest = [r for r in all_rows if not r.get("explore") and r.get("src")]
        hr = lambda xs: 100.0 * sum(r["val"] >= SC["hit_min"] for r in xs) / max(1, len(xs))
        print("  wildcards: %d graded, hit rate %.0f%% vs %.0f%% for the model's own picks"
              % (len(wild), hr(wild), hr(rest)))
        print("    (wildcards near the model's hit rate = the reel's cut is too narrow)")
    print()


def history(entry=None):
    if entry:
        with open(P.history, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry) + "\n")
    if not os.path.exists(P.history):
        return
    with open(P.history, encoding="utf-8") as fh:
        hist = [json.loads(ln) for ln in fh if ln.strip()]
    if len(hist) < 1:
        return
    print("-- trend across recuts " + "-" * 42)
    print("  %-10s %5s %7s %6s %7s %7s  %s" % ("date", "n", "seenhit", "p@20", "auc", "auc'", "applied"))
    import datetime
    for h in hist[-10:]:
        d = datetime.datetime.fromtimestamp(h["ts"] / 1000.0).strftime("%Y-%m-%d")
        f = lambda v, pct=False: "—" if v is None else ("%.0f%%" % (100 * v) if pct else "%.3f" % v)
        print("  %-10s %5d %7s %6s %7s %7s  %s" % (
            d, h["n"], f(h.get("seen_hit"), True), f(h.get("p20"), True),
            f(h.get("auc_current")), f(h.get("auc_chosen")), h.get("applied") or "no"))
    print()


def by_kind(rows):
    """Channel correlation split by verdict kind: what predicts enjoyment of
    films you've seen can differ from what predicts wanting to see one."""
    groups = (("seen ratings", [r for r in rows if r["kind"] in ("rating", "legacy")]),
              ("unseen interest", [r for r in rows if r["kind"] == "interest"]),
              ("unseen incl. never", [r for r in rows if r["kind"] in ("interest", "never")]))
    print("-- discrimination by verdict kind " + "-" * 31)
    print("  %-20s %5s  %s" % ("", "n", "  ".join("%7s" % NAMES[c] for c in CH)))
    for name, sub in groups:
        if len(sub) < 8:
            continue
        vals = [r["val"] for r in sub]
        print("  %-20s %5d  %s" % (name, len(sub), "  ".join(
            "%+7.3f" % pearson([r["channels"][c] for r in sub], vals) for c in CH)))
    print("  (a channel that predicts interest but not seen ratings is echoing what the"
          " card shows, not your taste)")
    print()


def main():
    gpath = P.grades_csv
    if not os.path.exists(gpath) or not os.path.exists(P.scores):
        print("[%s/%s] nothing to tune yet (no grades.csv / scores.json)" % (P.profile, P.pool))
        return
    with open(P.scores, encoding="utf-8") as fh:
        S = json.load(fh)
    byslug = {f["slug"]: f for f in S["films"]}
    dirnames = common.load_films()

    def fnum(v):
        try:
            return float(v) if v not in (None, "") else None
        except ValueError:
            return None

    # Every verdict, regardless of whether its channel snapshot survived --
    # a film promoted to a seed drops out of scores.json entirely, and
    # requiring a live byslug match here used to silently exclude exactly
    # the films you rated highest from "graded", "hit rate", even "seen +
    # rated" below. Those stats only need the verdict itself.
    db = common.read_db_grades(P.profile)
    all_rows = []
    with open(gpath, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            v = common.verdict(r, SC)
            if not v:
                continue
            f = byslug.get(r["slug"])
            dirs = (f or {}).get("directors")
            if not dirs:
                rec = dirnames.get(r["slug"])
                dirs = [n for _, n in (rec.get("directors") or [])] if rec else []
            channels = {c: fnum(r.get(c)) for c in CH}
            if any(channels[c] is None for c in CH) and f:
                channels = f["channels"]
            score = fnum(r.get("score"))
            if score is None and f:
                score = f["score"]
            rank = int(r["rank"] or 0)
            d = db.get(r["slug"]) or {}
            all_rows.append({"ts": d.get("ts"), "src": d.get("src") or r.get("src"),
                             "ms": d.get("ms") or fnum(r.get("ms")),
                             "explore": bool(d.get("explore") or common._flag(r.get("explore"))),"rank": rank, "slug": r["slug"], "title": r["title"],
                             "val": v[1], "score": score, "channels": channels,
                             "kind": v[0], "weight": v[2], "dirs": dirs,
                             "has_channels": not any(channels[c] is None for c in CH)})
    if len(all_rows) < 5:
        print("[%s/%s] only %d graded rows — grade at least ~15 for signal"
              % (P.profile, P.pool, len(all_rows)))
        return

    all_rows.sort(key=lambda x: x["rank"])
    graded = len(all_rows)
    hits = [r for r in all_rows if r["val"] >= SC["hit_min"]]
    print("=" * 66)
    print("CINESCOPE SCORECARD   %s / %s   (%d graded)" % (P.profile, P.pool, graded))
    print("=" * 66)
    print("mean grade        %.2f / 5" % (sum(r["val"] for r in all_rows) / graded))
    print("hit rate (>=%d)    %.0f%%  (%d/%d)" % (SC["hit_min"], 100.0 * len(hits) / graded, len(hits), graded))
    print("miss rate (<=%d or never)   %.0f%%" % (SC["miss_max"], 100.0 * sum(
        1 for r in all_rows if r["val"] <= SC["miss_max"]) / graded))
    kinds = {k: sum(1 for r in all_rows if r["kind"] == k)
             for k in ("rating", "interest", "never", "legacy")}
    print("seen + rated      %d  (%.0f%% — high is good targeting, bad novelty)"
          % (kinds["rating"], 100.0 * kinds["rating"] / graded))
    interest_rows = [r for r in all_rows if r["kind"] == "interest"]
    interest_breakdown = collections.Counter(int(r["val"]) for r in interest_rows)
    print("unseen interest   %d  (never %d, untriaged old grade %d)"
          % (kinds["interest"], kinds["never"], kinds["legacy"]))
    if interest_rows:
        print("  by level (training weight in parens): " + ", ".join(
            "%d\u00d7%d(%.2f)" % (interest_breakdown.get(i, 0), i, SC["interest_weights"].get(str(i), 0))
            for i in (1, 2, 3, 4, 5)))
    seen_rows = [r for r in all_rows if r["kind"] == "rating"]
    if seen_rows:
        sr_hits = sum(1 for r in seen_rows if r["val"] >= SC["hit_min"])
        print("  of those, hit rate on SEEN+RATED alone: %.0f%%  (%d/%d) -- the real truth "
              "signal; the combined figure above dilutes it with never/interest guesses"
              % (100.0 * sr_hits / len(seen_rows), sr_hits, len(seen_rows)))
    print()

    for k in (10, 20, 40):
        sub = [r for r in all_rows if r["rank"] and r["rank"] <= k]
        if sub:
            print("precision@%-3d      %.0f%%  (%d of %d graded in top %d)"
                  % (k, 100.0 * sum(1 for r in sub if r["val"] >= SC["hit_min"]) / len(sub),
                     sum(1 for r in sub if r["val"] >= SC["hit_min"]), len(sub), k))
    print()

    # Everything below needs a valid g/t/p/q snapshot -- a promoted seed
    # whose own channel history was already lost to a now-fixed bug (see
    # pull_grades.py) can't contribute here, only to the stats above.
    rows = [r for r in all_rows if r["has_channels"]]
    skipped = graded - len(rows)
    if skipped:
        print("(%d graded film%s with no channel snapshot available -- excluded from "
              "correlation/calibration/weights below, still counted above)"
              % (skipped, "" if skipped == 1 else "s"))
        print()

    print("-- channel discrimination (corr with your grade) " + "-" * 17)
    grades_ = [r["val"] for r in rows]
    weights = [r["weight"] for r in rows]
    corrs = {}
    for c in CH:
        corrs[c] = pearson([r["channels"][c] for r in rows], grades_, weights)
        bar = "#" * int(abs(corrs[c]) * 30)
        print("  %-8s r=%+.3f  %s" % (NAMES[c], corrs[c], bar))
    print("  %-8s r=%+.3f" % ("SCORE", pearson([r["score"] for r in rows], grades_, weights)))
    print()

    print("-- calibration (does a higher score mean a better film for you?) --")
    srt = sorted(rows, key=lambda r: -r["score"])
    third = max(1, len(srt) // 3)
    for lbl, sub in (("top third   ", srt[:third]), ("middle third", srt[third:2 * third]),
                     ("bottom third", srt[2 * third:])):
        if sub:
            print("  %s  mean grade %.2f   score range %.1f-%.1f"
                  % (lbl, sum(r["val"] for r in sub) / len(sub),
                     min(r["score"] for r in sub), max(r["score"] for r in sub)))
    print()

    by_kind(rows)

    cfg = common.config(P.pool)
    old = cfg["weights"]
    tcfg = cfg.get("tune", {})
    lam = tcfg.get("learning_rate", 0.6)
    method = tcfg.get("method", "auto")
    bt = backtest(rows, old, cfg, SC["hit_min"])
    print("-- backtest (fit on older verdicts, score the newest) " + "-" * 12)
    if bt is None:
        print("  too few verdicts with channels for a holdout yet — the gate is open")
    else:
        print("  trained on %d, tested on the newest %d (%s)" % (bt["n_train"], bt["n_test"], bt["labels"]))
        for name in ("current", "pearson", "logistic"):
            a = bt["auc"][name]
            print("  %-9s AUC %s   hit rate in top %d  %.0f%%" % (
                name, "—" if a is None else "%.3f" % a, bt["k"], 100 * bt["p_top"][name]))
    print()

    if method == "auto" and bt and all(bt["auc"][m] is not None for m in ("pearson", "logistic")):
        method = max(("pearson", "logistic"), key=lambda m: bt["auc"][m])
    elif method == "auto":
        method = "pearson"
    prop = (fit_logistic(rows, old, SC["hit_min"]) if method == "logistic"
            else fit_pearson(rows, old, lam))
    print("-- proposed weights (%s) " % method + "-" * (40 - len(method)))
    for k in old:
        arrow = "->" if abs(prop[k] - old[k]) > 0.005 else "  "
        print("  %-8s %.3f %s %.3f" % (k, old[k], arrow, prop[k]))
    print()
    provenance(all_rows)

    print("-- worst misses (retune targets) " + "-" * 32)
    for r in sorted(rows, key=lambda x: (x["val"], -x["score"]))[:6]:
        if r["val"] <= SC["miss_max"]:
            print("  %-8s %.0f  score %5.1f  %-38s %s" % (
                r["kind"], r["val"], r["score"], r["title"][:38],
                " ".join("%s=%.2f" % (c, r["channels"][c]) for c in CH)))
    print()
    print("-- promote to seeds (seen, rated 5) " + "-" * 29)
    for r in all_rows:
        if r["val"] >= 5 and r["kind"] in ("rating", "legacy"):
            print("  %-34s | 1.0 | from iteration grading" % r["slug"])
    print()

    print("-- director concentration in what you've graded " + "-" * 18)
    dirs_count = collections.Counter()
    for r in all_rows:
        for name in r["dirs"]:
            dirs_count[name] += 1
    top_dirs = dirs_count.most_common(6)
    uniq = len(dirs_count)
    concentrated = sum(n for _, n in top_dirs)
    print("  %d distinct directors across %d graded films" % (uniq, graded))
    if top_dirs:
        print("  top 6 account for %d films (%.0f%% of graded): %s"
              % (concentrated, 100.0 * concentrated / graded,
                 ", ".join("%s x%d" % (n, c) for n, c in top_dirs)))
    print()
    crowd_agreement(all_rows, dirnames)

    gate = None
    if bt and bt["auc"]["current"] is not None and bt["auc"].get(method) is not None:
        tol = tcfg.get("gate_tolerance", 0.01)
        if bt["auc"][method] < bt["auc"]["current"] - tol:
            gate = ("the %s fit scored AUC %.3f on the newest verdicts vs %.3f for the "
                    "current weights" % (method, bt["auc"][method], bt["auc"]["current"]))

    applied = None
    if "--apply" in sys.argv:
        need = tcfg.get("min_rows", 30)
        if len(rows) < need:
            print("\nnot applying: %d graded films with channel snapshots, need %d before "
                  "this pool gets its own weights" % (len(rows), need))
        elif gate:
            print("\nnot applying: backtest gate — %s" % gate)
        else:
            common.set_pool_setting("weights", prop, P.pool, P.profile)
            applied = method
            print("\napplied %s weights to pool %r in %s/profile.json"
                  % (method, P.pool, P.profile_dir))
        seen_rows = [r for r in all_rows if r["kind"] == "rating"]
        top20 = [r for r in all_rows if r["rank"] and r["rank"] <= 20]
        print()
        history({
            "ts": int(__import__("time").time() * 1000), "n": graded,
            "seen_hit": (sum(r["val"] >= SC["hit_min"] for r in seen_rows) / float(len(seen_rows))
                         if seen_rows else None),
            "p20": (sum(r["val"] >= SC["hit_min"] for r in top20) / float(len(top20))
                    if top20 else None),
            "auc_current": bt["auc"]["current"] if bt else None,
            "auc_chosen": bt["auc"].get(method) if bt else None,
            "method": method, "weights": prop if applied else old, "applied": applied,
        })
    else:
        history()


if __name__ == "__main__":
    main()
