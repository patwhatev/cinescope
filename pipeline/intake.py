"""New-pool intake: turn a few films (and maybe a sentence) into a pool.

The page at /p/<profile>/new asks for films first -- three examples say more
than a paragraph -- then deals a short "mini-reel" of matches to grade
before anything is named or saved. An unfinished start is a draft file under
profiles/<profile>/drafts/, invisible to every real pool. From the films and
words this module proposes, all of it editable:

  themes    the letterboxd themes on the example films themselves, plus the
            ones your words mean (CONCEPTS, a hand-checked list -- a word
            that isn't in it is reported, never guessed). Kept ones nudge the pool's
            theme centroid toward them; "no gore" / "nothing too X" ones push
            away.
  films     catalogue films with evidence behind them: letterboxd links them
            to an example, they share its themes, or its director made them.
            Sharing a genre isn't evidence. Each says which it is.
  criteria  era, longest runtime, genres to leave out, and how far to lean
            toward lesser-known films, read from the wording ("80s", "hidden
            gems", "under two hours", "no horror") or, failing that, from the
            example films' popularity. Each comes with the reason it was set.

Seeds are what the crawl starts from, so a pool needs at least one; the
rest are hints. create() writes the pool into profile.json + seeds.txt and
the server then runs the pipeline for it.
"""
import collections
import json
import math
import os
import re
import threading
import time
import unicodedata

import common
from vectors import ThemeSpace, dot, unit

RESERVED = common.RESERVED

STOP = set("""a an the and or but of to in on for with without from by at as is are be
been it its this that these those i me my we our you your want wanna like likes
liking love loves lot lots some any more most really very kind kinds sort sorts
film films movie movies something stuff things thing just also into about where
who whose which what when while than then them they their there here get got
make makes made story stories rewatch again watch watching find good great best maybe ones one feel feels
feeling vibe vibes type types style too over under two three hours hour minutes mins
long length year years era decade decades""".split())

NEGATORS = {"no", "not", "never", "without", "nothing", "avoid", "skip", "except", "minus", "less"}

# What a word means in letterboxd's own themes. Its theme names are long and
# share filler ("Inspiring sports underdog stories", "Enduring stories of
# family and marital drama"), so matching their words is a trap: asking for
# "existential stories" must never return sports. A word therefore counts only
# if it's listed here, pointing at themes that are *about* it. "g:x" is a
# genre. A word that isn't listed is reported as not understood, not guessed.
_DEEP = "surreal and thought-provoking visions of life|humanity and the world around us"
_DREAM = "dreamlike, quirky, and surreal|surreal and thought-provoking visions of life"
_SCARE = "g:horror|creepy, chilling, and terrifying horror|terrifying, haunted, and supernatural"
_GORE = "gory, gruesome, and slasher|extreme gory horror"
_COP = "g:crime|noir and dark crime|suspenseful crime"
_MOB = "g:crime|crime, drugs and gangsters|gritty crime and ruthless gangsters"
_LOVE = "g:romance|charming romances|passion and romance|captivating relationships and charming romance"
_WARM = "adorable animals and heartwarming|heartfelt and sentimental family|charming romances"
_SAD = "tragic sadness|powerful stories of heartbreak|heartbreaking and moving family"
_FUNNY = "g:comedy"
_DUMB = "g:comedy|crude humor and satire|funny jokes and crude humor|gags, jokes, and slapstick"
_TEEN = "emotional teen coming-of-age|teen friendship and coming-of-age|student coming-of-age"
_SPACE = "g:science-fiction|imaginative space odysseys|action-packed space and alien"
_WAR = "g:war|bravery in war|military combat|political drama, patriotism, and war"
_MIND = "twisted dark psychological|dreamlike, quirky, and surreal"
CONCEPTS = {}
for _words, _to in (
    ("existential existentialism existentialist existence philosophical philosophy meaning mortality metaphysical "
     "contemplative meditative introspective thought-provoking profound cerebral", _DEEP),
    ("surreal surrealist dreamlike dreamy trippy psychedelic hallucinatory oneiric absurd absurdist", _DREAM),
    ("weird strange bizarre offbeat quirky", "dreamlike, quirky, and surreal"),
    ("mindbending mind-bending twisty twist psychological paranoid", _MIND),
    ("scary horror terrifying frightening", _SCARE),
    ("eerie creepy spooky gothic haunted haunting ghost ghosts supernatural",
     "gothic and eerie|terrifying, haunted, and supernatural"),
    ("gory gore bloody splatter slasher gruesome", _GORE),
    ("vampire vampires", "bloody vampire"), ("zombie zombies undead", "zombie carnage|the undead"),
    ("monster monsters creature creatures", "monsters, aliens|sci-fi monster|creatures, and aliens"),
    ("violent violence brutal", "graphic violence|gripping, intense violent crime"),
    ("revenge vengeance", "brutal revenge"),
    ("funny hilarious comedy comedies comedic laugh", _FUNNY),
    ("dumb silly goofy stupid lowbrow crude raunchy", _DUMB), ("slapstick", "slapstick"),
    ("satire satirical witty", "witty satire"),
    ("sad tearjerker heartbreaking tragic tragedy grief devastating", _SAD),
    ("melancholy melancholic lonely loneliness bittersweet", "tragic sadness"),
    ("romantic romance romances love-story", _LOVE), ("romcom rom-com romcoms rom-coms", "relationship comedy|charming romances"),
    ("cozy cosy wholesome heartwarming comfort feel-good sweet", _WARM), ("christmas holiday", "holiday joy"),
    ("erotic sexy sensual erotica", "erotic relationships"), ("transgressive", "sexual transgression|challenging or sexual"),
    ("gay queer lesbian lgbt lgbtq lgbtq+", "lgbtq"),
    ("teen teens teenage teenager teenagers adolescence", _TEEN), ("coming-of-age", _TEEN + "|underdogs and coming of age"),
    ("sci-fi scifi science-fiction futuristic", "g:science-fiction"), ("space astronaut astronauts", _SPACE),
    ("alien aliens", "alien encounters|space and alien sagas"),
    ("apocalypse apocalyptic post-apocalyptic dystopia dystopian", "technology and the apocalypse|sci-fi and the apocalypse"),
    ("superhero superheroes", "superheroes in"), ("fantasy", "g:fantasy"), ("fairytale fairy-tale fairytales magic magical", "fairy-tale"),
    ("crime", "g:crime"), ("detective detectives cop cops police noir", _COP), ("mystery whodunit mysteries", "g:mystery|murder mysteries"),
    ("gangster gangsters mob mafia", _MOB), ("heist heists caper robbery", "heists and thrilling"), ("prison", "prison drama"),
    ("spy spies espionage", "spy thrillers"), ("thriller thrillers suspense suspenseful tense", "g:thriller"),
    ("casino gambling gamblers", "casino drama"), ("drugs", "crime, drugs|violent crime and drugs"),
    ("action", "g:action"), ("martial-arts kung-fu karate samurai", "martial arts"), ("racing cars", "fast cars"),
    ("war wartime military soldiers", _WAR), ("nazi nazis holocaust ww2 wwii", "nazis"),
    ("western westerns cowboy cowboys", "g:western"),
    ("sports sport athletes underdog underdogs", "sports underdog"), ("boxing boxer boxers", "boxing"),
    ("music musicians band bands", "g:music|legendary musicians"), ("musical musicals", "vocal performances and musicals|song and dance"),
    ("dance dancing dancers", "dance rhythms|song and dance"), ("artist artists painter painters", "renowned artists"),
    ("documentary documentaries", "g:documentary"), ("animation animated anime cartoon cartoons hand-drawn", "g:animation"),
    ("kids children", "g:family"), ("family families", "emotional and heartfelt family|family and marital"),
    ("marriage divorce marital", "marital drama"), ("politics political politicians", "political and presidential|politics and human rights|politics, propaganda"),
    ("racism civil-rights justice", "racism"), ("religion religious faith spiritual spirituality god", "faith and religion|faith and spiritual|religious faith"),
    ("historical history period", "g:history|epic history"), ("epic epics", "epic adventure|epic history|epic heroes"),
    ("royalty royal", "sumptuous royalty"), ("shakespeare shakespearean", "shakespearean"), ("bollywood", "bollywood"),
    ("adventure adventures", "g:adventure"),
):
    for _w in _words.split():
        CONCEPTS[_w] = _to.split("|")
# Said as several words, meant as one.
PHRASES = [(re.compile(r"\b%s\b" % a, re.I), b) for a, b in (
    (r"coming[\s-]+of[\s-]+age|growing up", "coming-of-age"), (r"sci[\s-]*fi|science[\s-]+fiction", "sci-fi"),
    (r"mess(?:es)? with (?:your|my) (?:head|mind)|mind[\s-]*bend\w*", "mind-bending"),
    (r"rom[\s-]*com(s?)", "rom-com"), (r"feel[\s-]+good", "feel-good"), (r"martial[\s-]+arts?|kung[\s-]+fu", "martial-arts"),
    (r"meaning of life|human condition|meaning of it all", "existential"), (r"true[\s-]+stor(?:y|ies)", "true-story"),
    (r"hand[\s-]+drawn", "hand-drawn"), (r"thought[\s-]+provoking", "thought-provoking"))]

ERA_WORDS = {"old": (None, 1979), "classic": (None, 1979), "classics": (None, 1979),
             "vintage": (None, 1969), "silent": (None, 1929), "recent": (2015, None),
             "new": (2018, None), "modern": (2005, None), "contemporary": (2005, None)}
OBSCURE = {"obscure", "underrated", "hidden", "gems", "lesser-known", "lesser", "unknown",
           "deep", "overlooked", "gem", "hidden-gem", "hidden-gems", "under-the-radar", "forgotten", "niche", "underground", "unseen"}
POPULAR = {"popular", "mainstream", "crowd", "crowd-pleaser", "crowd-pleasers", "blockbuster",
           "blockbusters", "well-known", "famous", "canon", "essential", "essentials"}
SHORT = {"short", "shorter", "quick", "brief", "tight"}


def words(text):
    return re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", (text or "").lower())


def stem(w):
    for suf in ("ings", "ing", "ers", "ies", "es", "ed", "er", "s", "y"):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            return w[:-len(suf)]
    return w


class Vocab:
    """Every theme token in the corpus with the words that describe it."""

    def __init__(self, films, cfg):
        self.films = {s: r for s, r in films.items() if not r.get("dead")}
        self.space = ThemeSpace(self.films, cfg["token_weights"])
        self.df = collections.Counter()
        self.label = {}
        for r in self.films.values():
            for key in ("genres", "themes", "mini_themes"):
                for slug, name in r.get(key) or []:
                    t = "%s:%s" % (key, slug)
                    self.df[t] += 1
                    self.label[t] = name
        low = {t: self.label[t].lower() for t in self.df}
        self.meaning = {}
        for w, frags in CONCEPTS.items():
            self.meaning[w] = [t for t in self.df for f in frags
                               if (t == "genres:" + f[2:] if f.startswith("g:")
                                   else not t.startswith("genres:") and f in low[t])]


def read_text(text):
    """[(stemmed word, negated, raw)] with stopwords dropped. A negator
    ("no", "not", "nothing too") covers the next three content words."""
    out, neg = [], 0
    for rx, to in PHRASES:
        text = rx.sub(" %s " % to, text or "")
    for w in words(text):
        if w in NEGATORS:
            neg = 3
            continue
        if w in STOP or len(w) < 3 and not w.isdigit():
            continue
        out.append((w, neg > 0))
        neg = max(0, neg - 1)
    return out


CRIT_PHRASES = re.compile(
    r"\b(?:(?:under|less than|shorter than|max|at most)\s+(?:\d+|two|three)\s*"
    r"(?:min|minutes|mins|hours?|hrs?|h)\b|(?:from|after|since|before|until|pre)[\s-]+(?:19|20)\d\d"
    r"|(?:19|20)?\d0s|'\d0s)", re.I)


def match_themes(V, text, limit=8):
    """(wanted, avoided, unread). wanted/avoided: [{token, label, kind, n,
    why}] in the order you said them. unread: words with no theme behind them.
    A token both wanted and avoided counts as avoided."""
    text = CRIT_PHRASES.sub(" ", text or "")
    pos, neg, unread = {}, {}, []
    known = set(OBSCURE) | set(POPULAR) | set(SHORT) | set(ERA_WORDS)
    for raw, negated in read_text(text):
        toks = V.meaning.get(raw)
        if not toks:
            if raw not in known and not raw.isdigit() and raw not in unread:
                unread.append(raw)
            continue
        for t in toks:
            (neg if negated else pos).setdefault(t, set()).add(raw)
    for t in neg:
        pos.pop(t, None)

    def rows(d, n):
        return [{"token": t, "label": V.label[t], "kind": t.split(":", 1)[0], "n": V.df[t],
                 "why": sorted(d[t])} for t in list(d)[:n]]
    # A genre to leave out is a hard filter, so it can't be crowded off the list.
    neg_g = {t: v for t, v in neg.items() if t.startswith("genres:")}
    neg_t = {t: v for t, v in neg.items() if not t.startswith("genres:")}
    return rows(pos, limit), rows(neg_g, 4) + rows(neg_t, limit), unread


def read_criteria(text, seed_recs):
    """Era / runtime / popularity lean / genres to leave out, each with a reason."""
    ws = words(text)
    low = " %s " % (text or "").lower()
    crit, why = {}, {}

    decades = []
    for m in re.finditer(r"\b(?:(19|20)(\d)0s|'?(\d)0s)\b", low):
        if m.group(1):
            decades.append(int(m.group(1) + m.group(2) + "0"))
        else:
            d = int(m.group(3))
            decades.append((1900 if d >= 2 else 2000) + d * 10)
    for m in re.finditer(r"\b(?:from|after|since)\s+((?:19|20)\d\d)\b", low):
        crit["year_min"] = int(m.group(1)); why["year"] = "you said %s" % m.group(0).strip()
    for m in re.finditer(r"\b(?:before|until|pre)[\s-]+((?:19|20)\d\d)\b", low):
        crit["year_max"] = int(m.group(1)); why["year"] = "you said %s" % m.group(0).strip()
    if decades:
        crit["year_min"], crit["year_max"] = min(decades), max(decades) + 9
        why["year"] = "you mentioned the %s" % ", ".join("%ds" % d for d in sorted(set(decades)))
    elif "year_min" not in crit and "year_max" not in crit:
        for w in ws:
            if w in ERA_WORDS:
                lo, hi = ERA_WORDS[w]
                if lo:
                    crit["year_min"] = lo
                if hi:
                    crit["year_max"] = hi
                why["year"] = "you said “%s”" % w
                break

    m = re.search(r"\b(?:under|less than|shorter than|max|at most)\s+(\d+)\s*(min|minutes|mins|hours?|hrs?|h)\b", low)
    if m:
        v = int(m.group(1)) * (60 if m.group(2).startswith("h") else 1)
        crit["runtime_max"] = v; why["runtime"] = "you said %s" % m.group(0).strip()
    elif re.search(r"\b(?:under|less than)\s+(?:two|2)\s+hours\b", low):
        crit["runtime_max"] = 120; why["runtime"] = "you said under two hours"
    elif set(ws) & SHORT:
        crit["runtime_max"] = 100; why["runtime"] = "you said “%s”" % sorted(set(ws) & SHORT)[0]

    def said(vocab):
        """The first run of `vocab` words, in the order you wrote them."""
        for i, w in enumerate(ws):
            if w in vocab:
                j = i + 1
                while j < len(ws) and ws[j] in vocab:
                    j += 1
                return " ".join(ws[i:j])
        return None
    if said(OBSCURE):
        crit["popularity_lean"] = 0.4
        why["lean"] = "you said \u201c%s\u201d" % said(OBSCURE)
    elif said(POPULAR):
        crit["popularity_lean"] = -0.3
        why["lean"] = "you said \u201c%s\u201d" % said(POPULAR)
    elif seed_recs:
        counts = sorted(r.get("rating_count") or 0 for r in seed_recs)
        med = counts[len(counts) // 2]
        if med and med < 25000:
            crit["popularity_lean"] = 0.3
            why["lean"] = "your examples are mostly lesser-known"
        elif med > 250000:
            crit["popularity_lean"] = -0.15
            why["lean"] = "your examples are mostly well-known"
    if seed_recs and "year" not in why:
        ys = sorted(int(r["year"]) for r in seed_recs if str(r.get("year") or "").isdigit())
        if ys:
            why["year_hint"] = "your examples span %d–%d" % (ys[0], ys[-1]) if ys[0] != ys[-1] \
                else "your example is from %d" % ys[0]
    return crit, why


# How far each kind of lesson moves a film, against 1.0 for the best match to
# your picks. Set by replaying real verdicts as if they were being given one
# at a time, then checked on sessions that weren't used to choose them.
LEARN_ALIKE, LEARN_LINK, LEARN_UNLINK, LEARN_MAKER, LEARN_RATING = 6.0, 1.0, 0.5, 0.25, 0.2
LEARN_FULL = 0.25   # likeness to the picks at which verdicts count in full
LEARN_FIT = 0.6     # and the share of that a film needs before they can vouch for it
LEARN_PRIOR = 2.0   # verdicts' worth of "don't know yet"


class Lessons:
    """What the mini-reel verdicts say about a film nobody has judged yet.

    Each judged film votes with its verdict, weighed by how alike the two are
    in themes, genres, era and how widely seen they are. LEARN_PRIOR keeps the
    first card or two from swinging everything. Letterboxd links and shared
    directors count on top."""

    def __init__(self, judged, flavour, links):
        self.judged = [(r, w, flavour(r), self._shape(r), links(r["slug"])) for r, w in judged]
        self.makers = collections.Counter()
        for r, w in judged:
            for d, _ in r.get("directors") or []:
                self.makers[d] += w

    @staticmethod
    def _shape(r):
        year = str(r.get("year") or "")
        return ({g for g, _ in r.get("genres") or []}, int(year) if year.isdigit() else None,
                math.log10((r.get("rating_count") or 0) + 10))

    def read(self, r, fl):
        """(score, why). why is (template, theme token, liked film), or None
        when no film you liked is close enough to be a reason by itself."""
        if not self.judged:
            return 0.0, None
        gs, year, seen = self._shape(r)
        num, den, link, unlink, top = 0.0, LEARN_PRIOR, 0.0, 0.0, (0.0, None)
        linked = None
        for jr, w, jfl, (jgs, jyear, jseen), jlinks in self.judged:
            th = dot(fl, jfl)
            k = th + math.exp(-1.5 * abs(seen - jseen))
            if gs and jgs:
                k += 0.5 * len(gs & jgs) / math.sqrt(len(gs) * len(jgs))
            if year and jyear:
                k += math.exp(-abs(year - jyear) / 12.0)
            num += w * k
            den += k
            if r["slug"] in jlinks:
                if w > 0:
                    link += w
                    linked = linked or jr
                else:
                    unlink -= w
            if w > 0 and th > top[0]:
                top = (th, jr, jfl)
        maker = sum(self.makers[d] for d, _ in r.get("directors") or [])
        score = (LEARN_ALIKE * num / den + LEARN_LINK * min(1.0, link) - LEARN_UNLINK * min(1.0, unlink)
                 + LEARN_MAKER * max(-2.0, min(2.0, maker)))
        why = None
        if linked:
            why = ("Similar to %s, which you liked", None, linked)
        elif top[0] >= 0.35:
            tok = max((t for t in fl if t in top[2]), key=lambda t: fl[t] * top[2][t])
            why = ("Shares \u201c%s\u201d with %s, which you liked", tok, top[1])
        return score, why


def suggest(films, cfg, text, seeds=(), extra=None, removed=(), picks=None, exclude=(), limit=12,
            signals=(), feelings=None, cut=None):
    """Everything the intake page shows under "A start".

    extra    recs resolved from letterboxd this session, not in films.jsonl yet
    removed  theme tokens the person took off either list
    picks    era / length / lean chosen on the page; a key that's present
             overrides what the wording implied (None = "any")
    exclude  films already shown or dismissed, so a refresh brings new ones
    signals  [(slug, -1..1)] mini-reel verdicts so far, oldest first: 1 loved
             it, 0.4 looks like a fit, 0 shrug, -1 never. See Lessons.
    feelings what the related web heard, {feeling: weight}; it reorders
             matches but never lets in a film with no other evidence
    cut      the Filters menu's choice (common.clean_cut)
    """
    allf = dict(films)
    allf.update(extra or {})
    V = Vocab(allf, cfg)
    wanted, avoided, unread = match_themes(V, text)
    removed = set(removed or ())
    seed_recs = [allf[s] for s in seeds if s in allf]
    # The surest tags are the ones letterboxd put on your own films.
    said = {t["token"] for t in wanted + avoided}
    counts = collections.defaultdict(list)
    for r in seed_recs:
        for key in ("mini_themes", "themes"):
            for slug, _ in r.get(key) or []:
                counts["%s:%s" % (key, slug)].append(r.get("title") or r["slug"])
    for tok, names in sorted(counts.items(), key=lambda kv: -len(kv[1]))[:8]:
        if tok not in said:
            wanted.append({"token": tok, "label": V.label[tok], "kind": tok.split(":", 1)[0],
                           "n": V.df[tok], "why": names[:3], "films": True})
    for t in wanted + avoided:
        t["removed"] = t["token"] in removed
    crit, why = read_criteria(text, seed_recs)
    for k, v in (picks or {}).items():
        if k in ("year_min", "year_max", "runtime_max", "popularity_lean"):
            why.pop({"year_min": "year", "year_max": "year", "runtime_max": "runtime",
                     "popularity_lean": "lean"}[k], None)
            if v is None:
                crit.pop(k, None)
            else:
                crit[k] = v
    # "no comedy" leaves the genre out entirely; every comedy theme it also
    # matched would just repeat that, so keep only themes with other reasons.
    gwords = {w for a in avoided if a["kind"] == "genres" for w in a["why"]}
    avoided = [a for a in avoided if a["kind"] == "genres" or not set(a["why"]) <= gwords]
    excl = [a["token"].split(":", 1)[1] for a in avoided if a["kind"] == "genres" and not a["removed"]]
    if excl:
        crit["genres_exclude"] = excl
    on = {w["token"] for w in wanted if not w["removed"] and not w.get("films")}
    off = {a["token"] for a in avoided if a["kind"] != "genres" and not a["removed"]}
    crit["themes"], crit["themes_avoid"] = sorted(on), sorted(off)
    # Taken off one of your own films: the full reel should ignore it too.
    crit["themes_ignore"] = sorted(t["token"] for t in wanted if t.get("films") and t["removed"])

    # Genres describe half the catalogue each ("Comedy, Drama" is not a taste),
    # so likeness is measured on themes; genre only breaks ties.
    def flavour(rec):
        v = V.space.vec(rec)
        return unit({t: x for t, x in v.items() if not t.startswith("genres:") and t not in removed})

    def blend(recs):
        c = collections.defaultdict(float)
        for r in recs:
            for t, x in flavour(r).items():
                c[t] += x
        return unit(c)
    judged = [(allf[s], max(-1.0, min(1.0, w))) for s, w in signals if s in allf]
    want_g = {t for t in on if t.startswith("genres:")}
    hint = unit({t: V.space.idf.get(t, 1.0) for t in on - want_g})
    seed_c = blend(seed_recs)
    q = unit({t: hint.get(t, 0) + seed_c.get(t, 0) for t in set(hint) | set(seed_c)})
    avoid = {t for t in off}
    seed_g = collections.Counter(g for r in seed_recs for g, _ in r.get("genres") or [])
    lean = crit.get("popularity_lean", cfg.get("popularity_lean", 0.0))
    lo, hi = cfg["popularity_clamp"]
    pivot = cfg["popularity_pivot"]

    # Letterboxd's similar-films links, both ways: one step from a pick, or two.
    back = collections.defaultdict(set)
    for slug, f in V.films.items():
        for n in f.get("similar") or ():
            back[n].add(slug)
    links = lambda s: (set((V.films.get(s) or {}).get("similar") or ()) | back.get(s, set())) & set(V.films)
    src = [(r, 1.0) for r in seed_recs]
    bad = {r["slug"] for r, w in judged if w < 0}
    lessons = Lessons(judged, flavour, links)
    one, two = collections.defaultdict(list), {}
    for r, w in src:
        for n in links(r["slug"]) - bad:
            one[n].append((w, r))
    for r, w in src:
        for n in links(r["slug"]) - bad:
            for m in links(n):
                if m not in one and m != r["slug"] and (m not in two or two[m][0] < w):
                    two[m] = (w, V.films[n], r)
    # A pick letterboxd hardly describes (no themes, no links) still has a
    # director, and that's the best lead there is on it.
    makers = {}
    for r, w in src:
        thin = not flavour(r) and not links(r["slug"])
        for d, name in r.get("directors") or []:
            makers[d] = max(makers.get(d, (0,)), (w * (0.5 if thin else 0.2), name, r.get("title")))
    qwords = {stem(w) for w, neg in read_text(text) if not neg}
    done = {r["slug"] for r, _ in judged}
    skip = set(seeds) | set(exclude or ())
    name = lambda r: r.get("title") or r["slug"]

    rows, best = [], 0.0
    for slug, r in V.films.items():
        if slug in seeds or slug in done or common.is_junk(r, cfg) or not passes(r, crit) \
                or cut and not common.in_cut(r, cut, cfg):
            continue
        fl = flavour(r)
        if avoid & set(fl):
            continue
        like = dot(fl, q)
        direct = min(1.0, sum(w for w, _ in one.get(slug, ())))
        maker = max((makers[d] for d, _ in r.get("directors") or [] if d in makers), default=None)
        asked = [t for t in fl if t in hint]
        # Evidence or nothing: a link, a maker, or a real share of the themes.
        # Two steps away is only a lead when the themes agree as well.
        near = bool(direct or maker or like >= 0.35 or (slug in two and like >= 0.15))
        lesson, liked_why = lessons.read(r, fl)
        # Verdicts steer inside the pool's mood; they don't replace it. Liking
        # a dry comedy in an existential pool isn't asking for slapstick.
        fit = min(1.0, max(like / LEARN_FULL, direct, 1.0 if maker else 0.0)) if q else 1.0
        if fit < LEARN_FIT:
            liked_why = None
        if lesson > 0:
            lesson *= fit
        if not near and not liked_why:
            continue
        s = 0.5 * like + 0.45 * direct + (0.2 * two[slug][0] if slug in two else 0) + (maker[0] if maker else 0)
        gs = {g for g, _ in r.get("genres") or []}
        s += 0.06 * sum(seed_g[g] for g in gs) / (len(seed_recs) or 1)
        s += 0.02 * len(qwords & {stem(w) for w in words(r.get("synopsis"))})
        if want_g and not {t.split(":", 1)[1] for t in want_g} & gs:
            s *= 0.5   # you named a genre and this isn't it
        rating = r.get("rating") or 3.0
        s *= 0.75 + 0.25 * max(0.0, min(1.0, (rating - 2.8) / 1.4))
        if lean:  # same tilt score.py applies, so the preview matches the reel
            cnt = r.get("rating_count") or 1
            s *= min(hi, max(lo, 1.0 - lean * math.log10(cnt / float(pivot))))
        best = max(best, s)
        if (s <= 0.05 and not liked_why) or slug in skip:
            continue
        shared = max(((dot(fl, flavour(x)), i) for i, (x, _) in enumerate(src)), default=(0, 0))
        common_t = sorted((t for t in fl if src and t in flavour(src[shared[1]][0])), key=lambda t: -fl[t])
        if liked_why and not direct and (not near or lesson > 0.5):
            why_ = liked_why[0] % ((V.label[liked_why[1]].lower(), name(liked_why[2])) if liked_why[1]
                                   else name(liked_why[2]))
        elif direct:
            why_ = "Similar to " + " and ".join(name(x) for _, x in sorted(one[slug], key=lambda z: -z[0])[:2])
        elif maker and maker[0] >= 0.5 * like:
            why_ = "Also by %s, who made %s" % (maker[1], maker[2])
        elif common_t:
            why_ = "Shares \u201c%s\u201d with %s" % (V.label[common_t[0]].lower(), name(src[shared[1]][0]))
        elif asked:
            why_ = "%s: you said \u201c%s\u201d" % (V.label[asked[0]], next(
                w["why"][0] for w in wanted if w["token"] == asked[0]))
        elif slug in two:
            why_ = "Similar to %s, which is similar to %s" % (name(two[slug][1]), name(two[slug][2]))
        else:
            why_ = "Also by %s, who made %s" % (maker[1], maker[2])
        rows.append((s, r, why_, lesson + LEARN_RATING * (rating - 3.0), liked_why))
    # Stop where films are under 30% of the best match (best counts films
    # already shown) unless your verdicts vouch for them. Then order by match
    # plus lessons, and don't let one director fill the deal.
    rows = [((s / best if best else 0.0) + learned, r, w)
            for s, r, w, learned, vouched in rows if s >= 0.3 * best or vouched]
    if feelings:
        import feelings as fe
        import moodwork
        F = fe.load(films)
        rows = [(s + 0.4 * moodwork.fit(F.get(r["slug"], {}), feelings), r, w) for s, r, w in rows]
    rows.sort(key=lambda x: -x[0])
    lead, rest = [], []
    per = collections.Counter((r.get("directors") or [["?" + r["slug"]]])[0][0] for r, _ in judged[-6:])
    for x in rows:
        d = (x[1].get("directors") or [["?" + x[1]["slug"]]])[0][0]
        per[d] += 1
        (lead if per[d] <= 2 else rest).append(x)
    rows = lead + rest
    picks_out = [dict(film_card(r), why=[w]) for _, r, w in rows[:limit]]
    return {"themes": wanted, "avoid": avoided, "films": picks_out, "more": len(rows) > limit, "unread": unread[:5],
            "criteria": crit, "why": why, "name": suggest_title(text, seed_recs),
            "seeds": [film_card(r) for r in seed_recs]}


passes = common.passes_criteria


def suggest_title(text, seed_recs=()):
    ws = [w for w, neg in read_text(text) if not neg and not w.isdigit()][:3]
    if ws:
        return " ".join(ws)[:40].capitalize()
    return ("Like %s" % (seed_recs[0].get("title") or ""))[:48].strip() if seed_recs else ""


def slug_name(title, taken=()):
    """A folder/URL name for a title, made unique: "Like Hot Fuzz" -> like-hot-fuzz."""
    plain = unicodedata.normalize("NFKD", title or "").encode("ascii", "ignore").decode().lower()
    base = re.sub(r"[^a-z0-9]+", "-", plain.replace("'", "")).strip("-")[:36].strip("-") or "pool"
    name, i = base, 2
    while name in taken or name in RESERVED:
        name, i = "%s-%d" % (base, i), i + 1
    return name


def film_card(r):
    return {"slug": r["slug"], "title": r.get("title") or r["slug"], "year": r.get("year"),
            "poster": "/posters/%s.jpg" % r["slug"] if r.get("poster") else None,
            "dirs": [n for _, n in r.get("directors") or []][:2],
            "genres": [n for _, n in r.get("genres") or []][:3],
            "cast": (r.get("cast_billed") or [n for _, n in r.get("cast") or []])[:3],
            "runtime": r.get("runtime"), "synopsis": (r.get("synopsis") or "")[:420]}


def starters():
    """Well-known films across genres to pick from before typing anything.
    Shipped with the repo, so a new install has something to click."""
    return common.load_json(os.path.join(common.ROOT, "starters.json"), [])


def search_starters(q, have):
    """Starters matching a title search that the catalogue doesn't hold yet."""
    q = plain(q)
    return [s for s in starters() if len(q) >= 2 and s["slug"] not in have
            and (" " + q) in (" " + plain(s["title"]))][:4]


# ---- drafts ---------------------------------------------------------------------

DRAFT_RE = re.compile(r"^[a-z0-9]{6,24}$")


def draft_path(profile, did):
    return os.path.join(common.profile_dir(profile), "drafts", did + ".json")


def save_draft(profile, did, data):
    path = draft_path(profile, did)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = "%s.%d.tmp" % (path, threading.get_ident())
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(dict(data, id=did, ts=int(time.time() * 1000)), fh, ensure_ascii=False)
    os.replace(tmp, path)


def load_draft(profile, did):
    if not DRAFT_RE.match(did or ""):
        return None
    return common.load_json(draft_path(profile, did))


def drop_draft(profile, did):
    if DRAFT_RE.match(did or "") and os.path.exists(draft_path(profile, did)):
        os.remove(draft_path(profile, did))


def drafts(profile):
    d = os.path.join(common.profile_dir(profile), "drafts")
    out = []
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        if f.endswith(".json"):
            x = load_draft(profile, f[:-5])
            if x:
                out.append(x)
    return sorted(out, key=lambda x: -(x.get("ts") or 0))


def plain(s):
    """Lowercase, accents folded, apostrophes and end punctuation dropped:
    "Youve Got Mail" finds "You've Got Mail", "Amelie" finds "Am\u00e9lie"."""
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return re.sub(r"\s+", " ", re.sub(r"['\u2019.!?]", "", s)).strip()


def search(films, q, limit=8):
    """Local title search: exact > prefix > word-prefix > substring, then
    by how many people logged it."""
    q = plain(q)
    if len(q) < 2:
        return []
    m = re.match(r"^(.*?)[\s(]+((?:19|20)\d\d)\)?$", q)
    year = None
    if m:
        q, year = m.group(1).strip(), m.group(2)
    out = []
    for r in films.values():
        if r.get("dead"):
            continue
        t = plain(r.get("title"))
        if year and r.get("year") != year:
            continue
        if t == q:
            rank = 0
        elif t.startswith(q):
            rank = 1
        elif (" " + q) in (" " + t):
            rank = 2
        elif q in t:
            rank = 3
        elif fuzzy(q, t):
            rank = 4
        else:
            continue
        out.append((rank, -(r.get("rating_count") or 0), r))
    out.sort(key=lambda x: x[:2])
    return [film_card(r) for _, _, r in out[:limit]]


def _near(a, b):
    """Edit distance <= 1 (one typo), for words long enough to have one."""
    if a == b:
        return True
    if abs(len(a) - len(b)) > 1 or min(len(a), len(b)) < 3:
        return False
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    swapped = len(a) == len(b) and a[i + 2:] == b[i + 2:] and a[i:i + 2] == b[i:i + 2][::-1]
    return swapped or a[i + 1:] == b[i + 1:] or a[i + 1:] == b[i:] or a[i:] == b[i + 1:]


def fuzzy(q, title):
    """Every word of the query is in the title, allowing one typo per word
    ("belle du jour" finds "Belle de Jour"; the last word may be a prefix
    because you're still typing it)."""
    qs, ts = words(q), words(title)
    if not qs or not ts:
        return False
    for i, w in enumerate(qs):
        last = i == len(qs) - 1
        if not any(_near(w, t) or (last and len(w) >= 2 and t.startswith(w)) for t in ts):
            return False
    return True


def parse_title(q):
    """'Hot Fuzz 2007' / 'Hot Fuzz (2007)' -> ('Hot Fuzz', '2007')."""
    m = re.match(r"^\s*(.*?)[\s(]+((?:19|20)\d\d)\)?\s*$", q or "")
    return (m.group(1).strip(), m.group(2)) if m else ((q or "").strip(), None)


def clean_criteria(c):
    out = {}
    for k in ("year_min", "year_max", "runtime_max"):
        try:
            v = int(c.get(k)) if c.get(k) not in (None, "") else None
        except (TypeError, ValueError):
            v = None
        if v and (k == "runtime_max" and 20 <= v <= 600 or k != "runtime_max" and 1880 <= v <= 2100):
            out[k] = v
    ex = [g for g in (c.get("genres_exclude") or []) if isinstance(g, str) and re.match(r"^[a-z0-9-]+$", g)]
    if ex:
        out["genres_exclude"] = ex[:12]
    for k in ("themes", "themes_avoid", "themes_ignore"):
        ts = [t for t in (c.get(k) or []) if isinstance(t, str)
              and re.match(r"^(genres|themes|mini_themes):[a-z0-9-]+$", t)]
        if ts:
            out[k] = ts[:16]
    fs = c.get("feelings") if isinstance(c.get("feelings"), dict) else {}
    fs = {k: round(max(-1.5, min(2.0, float(w))), 2) for k, w in fs.items() if isinstance(k, str)
          and re.match(r"^[a-z]{2,12}$", k) and isinstance(w, (int, float)) and not isinstance(w, bool)}
    if fs:
        out["feelings"] = dict(sorted(fs.items(), key=lambda kv: -abs(kv[1]))[:12])
    return out


def create_pool(profile, name, description, seeds, criteria, lean=None, title=None):
    """Write the pool. `seeds` = [{slug, title, year}] already resolved.
    Returns an error string, or None."""
    import profiles as _profiles
    if not common.NAME_RE.match(name or "") or name in RESERVED:
        return "pool name: lowercase letters, digits, - or _ (and not %s)" % " / ".join(sorted(RESERVED))
    if name in common.pools(profile):
        return "there's already a pool called %s" % name
    seeds = [s for s in seeds if re.match(r"^[a-z0-9-]+$", s.get("slug") or "")]
    if not seeds:
        return "add at least one film that is exactly this -- the search starts from it"
    try:
        _profiles.add_pool(profile, name, (description or "").strip()[:200])
    except SystemExit as e:
        return str(e)
    P = common.paths(profile, name)
    with open(P.seeds, "a", encoding="utf-8") as fh:
        for s in seeds[:40]:
            note = "%s (%s)" % (s.get("title") or s["slug"], s.get("year") or "?")
            fh.write("%-34s | %.1f | %s\n" % (s["slug"], 1.0, note.replace("\n", " ")[:80]))
    title = " ".join((title or "").split())[:48]
    if title and title != name:
        prof = common.load_profile(profile)
        prof["pools"][name]["title"] = title
        common.save_profile(prof, profile)
    settings = {}
    crit = clean_criteria(criteria or {})
    if crit:
        settings["criteria"] = crit
    if isinstance(lean, (int, float)) and -1 <= lean <= 1:
        settings["popularity_lean"] = round(float(lean), 2)
    if settings:
        prof = common.load_profile(profile)
        prof["pools"][name]["settings"] = settings
        common.save_profile(prof, profile)
    return None


def save_notes(profile, name, notes):
    """What was said about films while the pool was being found, kept with it
    in the person's own words so a better reader can go back over them."""
    out = []
    for n in (notes if isinstance(notes, list) else [])[:200]:
        if isinstance(n, dict) and re.match(r"^[a-z0-9-]+$", str(n.get("slug") or "")) and str(n.get("note") or "").strip():
            ids = lambda k: [str(x)[:20] for x in n[k][:40]] if isinstance(n.get(k), list) else []
            out.append({"slug": n["slug"], "title": str(n.get("title") or "")[:200], "kind": str(n.get("kind") or "")[:8],
                        "note": str(n["note"]).strip()[:240], "why": ids("why"), "drop": ids("drop")})
    path = os.path.join(common.paths(profile, name).pool_dir, "notes.json")
    if out or os.path.exists(path):
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(out, fh, ensure_ascii=False, indent=1)


def create_profile(name, scale="standard"):
    if not common.NAME_RE.match(name or ""):
        return "profile name: lowercase letters, digits, - or _"
    if name in common.list_profiles():
        return "there's already a profile called %s" % name
    if scale not in common.SCALES:
        return "scale must be one of %s" % ", ".join(common.SCALES)
    # With several profiles, scripts need to know which one is meant when
    # nothing says: pin the current one as active before adding another.
    active = os.path.join(common.PROFILES, ".active")
    existing = common.list_profiles()
    if existing and not os.path.exists(active):
        with open(active, "w") as fh:
            fh.write(existing[0])
    os.makedirs(common.profile_dir(name), exist_ok=True)
    common.save_profile({"name": name, "settings": {"scale": scale}, "default_pool": None,
                         "pools": {}}, name)
    if not existing:
        with open(active, "w") as fh:
            fh.write(name)
    return None
