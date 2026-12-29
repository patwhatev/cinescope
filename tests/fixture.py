"""Builds a throwaway copy of cinescope with invented films, for the browser
tests: python3 tests/fixture.py <empty dir>. Nothing here reads your profiles
or data, and nothing touches the network."""
import gzip
import json
import os
import random
import shutil
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
MOODS = [
    ("lonely", "So lonely. An isolated man, pure solitude and loneliness.", ["drama", "Drama"],
     ["m-surreal", "Dreamlike, quirky, and surreal storytelling"]),
    ("silly", "Stupid and hilarious, I laughed at every dumb joke. Slapstick gags.", ["comedy", "Comedy"],
     ["m-jokes", "Gags, jokes, and slapstick humor"]),
    ("dread", "Unsettling dread, eerie and tense, a paranoid slow-burn.", ["horror", "Horror"],
     ["m-creepy", "Creepy, chilling, and terrifying horror"]),
]


def films(n=360):
    rng = random.Random(7)
    out = []
    for i in range(n):
        mood, review, genre, mini = MOODS[i % 3]
        # Every mix of old/new and little-seen/huge turns up in every mood.
        old, small = (i // 3) % 2 == 0, (i // 6) % 2 == 0
        near = [j for j in range(i % 3, n, 3) if j != i]
        out.append({
            "slug": "film-%03d" % i, "title": "%s Film %03d" % (mood.title(), i),
            "year": str(rng.randint(1960, 2002) if old else rng.randint(2003, 2025)),
            "directors": [["d-%d" % i, "Director %d" % i]], "writers": [], "cast": [["a-%d" % (i % 40), "Actor %d" % (i % 40)]],
            "cast_billed": ["Actor %d" % (i % 40)], "genres": [genre], "themes": [mini], "mini_themes": [mini],
            "rating": round(rng.uniform(3.2, 4.3), 2),
            "countries": ["Japan", "France"],
            "rating_count": rng.randint(3000, 90000) if small else rng.randint(150000, 2000000),
            "similar": ["film-%03d" % j for j in rng.sample(near, 8)],
            "poster": "http://127.0.0.1:9/none.jpg",   # never loads; some pages only pick films that have one
             "synopsis": "An invented film. " + review, "runtime": rng.randint(80, 140), "_review": review})
    return out


def main(dest):
    shutil.copytree(os.path.join(ROOT, "pipeline"), os.path.join(dest, "pipeline"),
                    ignore=shutil.ignore_patterns("__pycache__"))
    for f in ("defaults.json",):
        shutil.copy(os.path.join(ROOT, f), dest)
    os.makedirs(os.path.join(dest, "data", "cache"))
    os.makedirs(os.path.join(dest, "data", "posters"))
    rows = films()
    with open(os.path.join(dest, "starters.json"), "w") as fh:
        json.dump([{"slug": f["slug"], "title": f["title"], "year": f["year"]} for f in rows[:12]], fh)
    with open(os.path.join(dest, "data", "films.jsonl"), "w") as fh:
        for f in rows:
            review = f.pop("_review")
            fh.write(json.dumps(f) + "\n")
            with gzip.open(os.path.join(dest, "data", "cache", f["slug"] + ".html.gz"), "wt") as page:
                page.write("".join('<div class="body-text">%s</div>' % review for _ in range(5)))
    sys.path.insert(0, os.path.join(dest, "pipeline"))
    import common
    import intake
    assert common.ROOT == os.path.realpath(dest) or common.ROOT == os.path.abspath(dest)
    assert intake.create_profile("tester") is None
    pick = [f for f in rows if f["slug"] in ("film-000", "film-003", "film-006")]
    assert intake.create_pool("tester", "quiet", "", pick, {}, title="Quiet") is None
    env = dict(os.environ, CINESCOPE_PROFILE="tester", CINESCOPE_POOL="quiet", MODE="local", POSTERS="0")
    for script in ("score.py", "build_ui.py"):
        subprocess.run([sys.executable, script], cwd=os.path.join(dest, "pipeline"), env=env, check=True,
                       stdout=subprocess.DEVNULL)


if __name__ == "__main__":
    main(sys.argv[1])
