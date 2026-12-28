"""Leave-out recall: would the pool find the films you love if it didn't
already know about them?

  python3 pipeline/benchmark.py [--folds 5] [--weights graph=.3,theme=.3,...]

Takes the pool's seeds plus every film you've seen and rated a hit, splits
them into folds, and for each fold re-runs score.py with that fold hidden
(CINESCOPE_HOLDOUT: hidden seeds aren't seeds, hidden verdicts aren't
anchors or "already graded"). Then it asks where each hidden film lands
among the candidates. Scores go to a scratch file; the real reel is never
touched.

  recall@reel   share of hidden films that would have made the reel
  median rank   where a hidden film typically lands (lower is better)
  vs random     recall a shuffled ranking would get, for scale

The film graph only reaches what's been crawled, so a hidden film that was
only ever crawled *because* it was a seed may not be scored at all -- those
count as misses ("unreached") and are listed separately. Run it before and
after changing a setting to see whether the change helps seeding.
"""
import argparse
import json
import os
import random
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

HERE = os.path.dirname(os.path.abspath(__file__))


def targets(P, sc):
    seeds = [s for s, _ in common.read_seeds(P.seeds)]
    rows = common.read_db_grades(P.profile)
    import pools
    assign = pools.assign(P.profile, rows)
    hits = [s for s, r in rows.items()
            if pools.in_pool(assign, s, P.pool) and (common.verdict(r, sc) or ("",))[0] == "rating"
            and common.verdict(r, sc)[1] >= sc["hit_min"]]
    return sorted(set(seeds) | set(hits))


def run_fold(P, hold, tmp, env_extra):
    hpath = os.path.join(tmp, "hold.txt")
    out = os.path.join(tmp, "scores.json")
    with open(hpath, "w", encoding="utf-8") as fh:
        fh.write("\n".join(hold))
    env = dict(os.environ, CINESCOPE_PROFILE=P.profile, CINESCOPE_POOL=P.pool,
               CINESCOPE_HOLDOUT=hpath, CINESCOPE_SCORES_OUT=out, **env_extra)
    subprocess.run([sys.executable, os.path.join(HERE, "score.py")], env=env, check=True,
                   stdout=subprocess.DEVNULL)
    with open(out, encoding="utf-8") as fh:
        S = json.load(fh)
    cands = [f["slug"] for f in S["films"] if not f["already_graded"]]
    pos = {s: i + 1 for i, s in enumerate(cands)}
    return {s: pos.get(s) for s in hold}, len(cands)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--weights", help="override channel weights, e.g. graph=.2,theme=.3,people=.3,quality=.2")
    args = ap.parse_args()

    P = common.paths()
    cfg = common.config(P.pool)
    sc = common.scale(cfg)
    reel = cfg.get("reel_size", 80)
    pool = targets(P, sc)
    if len(pool) < args.folds * 2:
        sys.exit("[%s/%s] only %d seeds + seen hits -- too few to hold any out"
                 % (P.profile, P.pool, len(pool)))
    env_extra = {}
    if args.weights:
        w = dict(cfg["weights"])
        for kv in args.weights.split(","):
            k, v = kv.split("=")
            w[k.strip()] = float(v)
        env_extra["CINESCOPE_WEIGHTS"] = json.dumps(w)

    rnd = random.Random(args.seed)
    order = list(pool)
    rnd.shuffle(order)
    folds = [order[i::args.folds] for i in range(args.folds)]
    ranks, n_cands = {}, []
    with tempfile.TemporaryDirectory() as tmp:
        for i, hold in enumerate(folds, 1):
            got, n = run_fold(P, hold, tmp, env_extra)
            ranks.update(got)
            n_cands.append(n)
            print("  fold %d/%d: %d hidden, %d reached" % (
                i, len(folds), len(hold), sum(1 for v in got.values() if v)), file=sys.stderr)

    reached = sorted(v for v in ranks.values() if v)
    n = len(ranks)
    rec = sum(1 for v in reached if v <= reel) / float(n)
    avg_c = sum(n_cands) / float(len(n_cands))
    print("=" * 60)
    print("LEAVE-OUT RECALL   %s / %s   (%d films, %d folds)" % (P.profile, P.pool, n, len(folds)))
    print("=" * 60)
    print("recall@%d (the reel)   %.0f%%   vs random %.1f%%" % (reel, 100 * rec, 100.0 * reel / avg_c))
    for k in (20, 200):
        print("recall@%-4d            %.0f%%" % (k, 100.0 * sum(1 for v in reached if v <= k) / n))
    if reached:
        print("median rank (reached)  %d of ~%d candidates" % (reached[len(reached) // 2], avg_c))
    miss = sorted(s for s, v in ranks.items() if not v)
    print("unreached              %d  (not scored without being a seed/verdict)" % len(miss))
    best = sorted(((v, s) for s, v in ranks.items() if v), key=lambda x: x[0])
    if best:
        print("found easiest: " + ", ".join("%s #%d" % (s, v) for v, s in best[:5]))
        print("found hardest: " + ", ".join("%s #%d" % (s, v) for v, s in best[-5:]))
    if miss:
        print("unreached:     " + ", ".join(miss[:10]) + (" …" if len(miss) > 10 else ""))


if __name__ == "__main__":
    main()
