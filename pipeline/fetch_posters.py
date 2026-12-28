"""Download poster thumbnails for the films currently in the UI build.

Posters live on a.ltrbxd.com, a plain image CDN with no Cloudflare
interstitial, so a direct request (no special headers needed) works. Saved
once to data/posters/<slug>.jpg; re-run is a no-op for anything already
on disk.

build_ui.py also calls ensure() for every card it emits, so a film that
joins the reel between recuts (a wildcard, a film pulled up by grading)
still gets its poster, and serve.py calls fetch() on a cache miss as a last
resort.
"""
import json
import os
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

OUTDIR = os.path.join(common.DATA, "posters")


def path(slug):
    return os.path.join(OUTDIR, os.path.basename(slug) + ".jpg")


def have(slug):
    p = path(slug)
    return os.path.exists(p) and os.path.getsize(p) > 0


def fetch(slug, url, timeout=20):
    """Download one poster; True if it is on disk afterwards. Writes via a
    temp file so a half-finished download never looks cached."""
    if have(slug):
        return True
    if not url or not url.startswith("https://"):
        return False
    os.makedirs(OUTDIR, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read()
    except Exception as e:
        print("  ! %s failed: %s" % (slug, e))
        return False
    if not data:
        return False
    tmp = path(slug) + ".part"
    with open(tmp, "wb") as fh:
        fh.write(data)
    os.replace(tmp, path(slug))
    print("  + %s (%d KB)" % (slug, len(data) // 1024))
    return True


def ensure(slugs, films=None, pause=0.25):
    """Fetch whatever posters in `slugs` aren't cached yet. Returns
    (downloaded, already cached, missing)."""
    films = films if films is not None else common.load_films()
    got = skip = miss = 0
    for slug in dict.fromkeys(slugs):
        if have(slug):
            skip += 1
            continue
        if fetch(slug, (films.get(slug) or {}).get("poster")):
            got += 1
            time.sleep(pause)
        else:
            miss += 1
    return got, skip, miss


def main():
    P = common.paths()
    cfg = common.reel_config(P.pool, P.profile)
    with open(P.scores, encoding="utf-8") as fh:
        S = json.load(fh)
    top = int(os.environ.get("BUILD_TOP") or cfg.get("reel_size", 80))
    slugs = [f["slug"] for f in common.select_for_reel(S["films"], top, cfg)]
    slugs += common.triage_slugs(slugs, P.pool, P.profile)
    print("posters: %d downloaded, %d already cached, %d missing" % ensure(slugs))


if __name__ == "__main__":
    main()
