"""How films feel, read from what people wrote about them.

Letterboxd's themes say what a film is about ("Crude humor and satire"). They
have no word for lonely, aimless or tender. Its film pages carry a dozen
popular reviews, though, and those do. Each feeling below is a hand-written
list of words people use for it. A film's score is how many separate voices
(reviews, synopsis, tagline) use them, topped up by matching themes and by
its similar films, then ranked against every other film.

Everything comes from pages already in data/cache; nothing is fetched here.
"""
import collections
import gzip
import html
import json
import math
import os
import re
import threading
import time

import common

CACHE = os.path.join(common.DATA, "cache") if hasattr(common, "DATA") else \
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "cache")
STORE = os.path.join(os.path.dirname(CACHE), "feelings.json")
VERSION = 6

# id: (chip label, how the read-back says it, how it says "not that",
#      words people use, letterboxd theme labels that imply it)
FEELINGS = {
 "adrift": ("People adrift", "people with nowhere to be", "aimless",
   r"aimless\w*|drift(?:ing|er|ers)|just[. ]+drift|adrift|wander(?:s|ing|er)?|rootless|slackers?|nowhere to (?:go|be)|roam\w*|ennui|listless|peripatetic|plotless|meander\w*|directionless", ()),
 "lonely": ("The loneliness", "lonely", "lonely",
   r"lonel(?:y|iness)|solitude|solitary|isolat(?:ed|ion)|alienat(?:ed|ion)|disconnect(?:ed|ion)?|all alone", ()),
 "talk": ("The conversations", "talk that goes somewhere", "talky",
   r"conversations?|dialogues?|talky|monologues?|discussions?|chatting|banter|people talking|just talking", ()),
 "night": ("The city at night", "a city after dark", "nocturnal",
   r"neon|nocturnal|insomnia\w*|sleepless|one night|all night|night ?life|late[- ]night|after[- ]hours|after dark|taxis?|cabb(?:y|ies)|city streets|at night", ()),
 "dream": ("The dream logic", "dream logic", "dreamlike",
   r"dream(?:s|like|y|scape)?|surreal\w*|hallucinat\w*|subconscious|lynchian|trance|fever dream|hypnotic|psychedelic|trippy", ("Dreamlike, quirky", "Surreal and thought")),
 "off": ("A world slightly wrong", "a world that's slightly wrong", "strange",
   r"uncanny|absurd\w*|weird\w*|strange|strangely|strangest|strangeness|bizarre\w*|off[- ]?kilter|kafka\w*|peculiar|oddity|wtf|what the fuck did", ("Dreamlike, quirky",)),
 "bleak": ("How bleak it gets", "bleak", "bleak",
   r"bleak\w*|grim|despair\w*|hopeless\w*|nihilis\w*|miser(?:y|able)|soul[- ]?crushing|harrowing|devastat\w*|depress(?:ing|ed|ion)", ("Powerful stories of heartbreak",)),
 "ache": ("The quiet ache", "quietly heartbreaking", "sad",
   r"melanchol\w*|heartbreak\w*|heartbroken|sad(?:ness|dest)?|grie(?:f|ving)|mourn\w*|wistful\w*|bittersweet|aching(?:ly)?|cr(?:y|ied|ying)|sob(?:bed|bing)?|tears", ("Tragic sadness", "Heartbreaking and moving", "Powerful stories of heartbreak")),
 "yearning": ("The yearning", "full of longing", "yearning",
   r"yearn\w*|longing|unrequited|pining|forbidden|desires?|unspoken|repress(?:ed|ion)", ("Erotic relationships", "Passion and romance")),
 "romance": ("Falling for someone", "a love story", "romantic",
   r"romances?|romantic\w*|love stor(?:y|ies)|falling in love|fall in love|fell in love|chemistry|swoon\w*|soulmates?|meet[- ]cute", ("Charming romances", "Captivating relationships", "Passion and romance")),
 "tender": ("The tenderness", "tender with its people", "gentle",
   r"tender\w*|gentle\w*|warmth|warm|kindness|wholesome|comfort(?:ing)?|co[sz]y|heart ?warming|humane|compassion\w*|empath\w*|sweet", ("Quirky and endearing",)),
 "silly": ("How stupid it is", "gloriously stupid", "goofy",
   r"stupid\w*|dumb\w*|idiots?|idiotic|moron\w*|silly|silliness|goof\w*|hilarious\w*|laugh(?:ed|ing|s)?|laugh out loud|funniest|jokes?|gags?|slapstick", ("Gags, jokes", "Funny jokes", "Crude humor")),
 "deadpan": ("The deadpan", "deadpan", "deadpan",
   r"deadpan|dry (?:humou?r|wit|comedy)|droll|wry|understated|awkward\w*|dark(?:ly)? (?:comedy|comic|funny|humou?r)|black comedy", ("Amusing jokes and witty",)),
 "satire": ("Who it skewers", "with something to skewer", "satirical",
   r"satir\w*|skewer\w*|capitalis\w*|bourgeois\w*|the rich|consumeris\w*|parod(?:y|ies)|mocku?m?(?:ing|entary)|commentary", ("Crude humor and satire", "Amusing jokes and witty")),
 "dread": ("The slow dread", "slow dread", "tense",
   r"dread|uneas[ey]\w*|unsettl\w*|eerie|ominous|paranoi\w*|suspens\w*|tension|tense|slow[- ]burn|claustrophobi\w*|anxiety|menac\w*", ("Twisted dark", "Creepy, chilling")),
 "scare": ("Being scared", "properly frightening", "scary",
   r"terrif\w*|scar(?:y|ed|iest|es)|nightmares?|jump ?scares?|haunt(?:ed|ing)|horrif\w*|horror", ("Terrifying, haunted", "Creepy, chilling", "Horror, the undead", "Gothic and eerie")),
 "shock": ("It goes too far", "willing to go too far", "shocking",
   r"disturb\w*|transgress\w*|shock(?:ing|ed)?|provocat\w*|deprav\w*|gross|disgust\w*|perver[st]\w*|fucked[- ]up|messed up|taboo|vile|sick(?:ening)?", ("Intense violence and sexual", "Challenging or sexual", "Extreme gory")),
 "violence": ("The violence", "violent", "violent",
   r"violen(?:t|ce)|brutal\w*|revenge|vengeance|blood(?:y|bath|shed)?|gore|gory|carnage", ("Graphic violence", "Gory, gruesome", "Gripping, intense violent", "Brutal, violent")),
 "rush": ("The adrenaline", "a rush", "loud",
   r"adrenaline|car chases?|explosi\w*|stunts?|fight scenes?|badass|thrill(?:ing|s|ride)?|non[- ]?stop|kinetic|fast[- ]paced|propulsive|action", ("Explosive and action", "High speed", "Adrenaline-fueled", "Violent action", "Heists and thrilling")),
 "cool": ("How cool it is", "effortlessly cool", "stylish",
   r"cool(?:est)?|styl(?:e|ish|ized|ised)|swagger|slick|sexy|sexiest|cigarettes?|sunglasses|leather jacket|vibes?", ()),
 "beauty": ("How it looks", "beautiful to look at", "pretty",
   r"beautiful(?:ly)?|gorgeous\w*|cinematograph\w*|visual(?:s|ly)?|stunning\w*|every frame|breathtaking\w*|painterly|paintings?|colou?rs", ()),
 "slow": ("It takes its time", "in no hurry", "slow",
   r"slow(?:ly|ness)?|patien(?:t|ce)|meditat(?:ive|ion)|contemplat\w*|quiet\w*|stillness|silences?|long takes?|minimalis\w*|languid|glacial|sedate\w*", ()),
 "big": ("The big questions", "asking the big questions", "philosophical",
   r"existential\w*|meaning (?:of|in) (?:life|his|her|existence)|philosoph\w*|mortality|consciousness|free will|the universe|human condition|existence|faith|spiritual\w*|metaphysic\w*", ("Surreal and thought", "Humanity and the world", "Faith and spiritual", "Religious faith")),
 "memory": ("The nostalgia", "full of memory", "nostalgic",
   r"memor(?:y|ies)|nostalgi\w*|the past|childhood|passage of time|passing of time|time passes|regrets?|growing old|ag(?:e)?ing", ()),
 "young": ("Being that age", "about being young", "teenage",
   r"teen(?:s|age|agers?)?|adolescen\w*|growing up|coming[- ]of[- ]age|high school|youth\w*|puberty|twenty-?somethings?", ("Emotional teen coming", "Teen school", "Underdogs and coming", "Student coming", "Teen friendship")),
 "family": ("The family", "tangled up in family", "about family",
   r"famil(?:y|ies)|mothers?|fathers?|moms?|dads?|daughters?|sisters?|siblings?|parents?", ("Heartfelt and sentimental family", "Emotional and heartfelt family", "Heartbreaking and moving family")),
 "couple": ("Two people coming apart", "two people coming apart", "about a marriage",
   r"marriages?|divorc\w*|married|husbands?|wife|wives|spouses?|infidelity|affairs?|break[- ]?ups?|toxic|relationships?", ("Enduring stories of family and marital", "Moving relationship")),
 "friends": ("The company", "good company", "a hangout",
   r"friend(?:s|ship|ships)?|buddy|buddies|hang(?:ing)?[- ]?out|the boys|the gang|bromance|camaraderie|pals?|best friends?", ()),
 "road": ("Being on the move", "on the move", "a road movie",
   r"road[- ]?(?:trip|movie|film)s?|highways?|hitch ?hik\w*|on the road|deserts?|travel(?:s|l?ing|l?ers?)?|cross-country|motels?", ()),
 "crime": ("Bad people, bad plans", "bad people with bad plans", "about criminals",
   r"heists?|criminals?|gangsters?|robber(?:y|s|ies)|con ?(?:man|men|artists?)|noir|thie(?:f|ves)|hit ?m[ae]n|mob|drug deal\w*|bank rob\w*|crimes?", ("Crime, drugs", "Gritty crime", "Noir and dark", "Violent crime", "Engaging, intense crime")),
 "puzzle": ("Working it out", "a puzzle", "a puzzle",
   r"myster(?:y|ies|ious)|twists?|puzzl\w*|confus\w*|mind[- ]?(?:fuck|bend|blow)\w*|detectives?|clues?|labyrinth\w*|figure (?:it )?out|enigma\w*|ambigu\w*", ("Thrillers and murder", "Intriguing and suspenseful")),
 "undone": ("Someone coming undone", "somebody coming undone", "unhinged",
   r"madness|insan(?:e|ity)|unravel\w*|obsess\w*|breakdowns?|psycho\w*|descent|descend\w*|self[- ]destruct\w*|mental(?:ly)? (?:ill\w*|health|state)|losing (?:his|her|their) mind|spiral\w*", ("Twisted dark",)),
 "misfits": ("The misfits", "misfits", "about oddballs",
   r"outsiders?|misfits?|weirdos?|outcasts?|freaks?|losers?|oddballs?|eccentrics?|loners?|rejects?", ("Quirky and endearing",)),
 "raw": ("How real it feels", "raw and lived-in", "gritty",
   r"gritt(?:y|iness)|poverty|working[- ]class|realis(?:m|tic)|raw|naturalis\w*|documentary[- ]like|junk(?:ie|y)s?|margins|squal\w*|lived[- ]in|authentic\w*|slice of life|heroin|homeless\w*", ()),
 "power": ("What it's angry about", "angry about the world", "political",
   r"politic\w*|fascis\w*|governments?|revolution\w*|injustice|racis\w*|oppress\w*|coloni\w*|propaganda|war(?:s|time)?|police|class (?:war|struggle)", ("Politics", "Intense political", "Racism", "War and historical", "Political drama")),
 "wonder": ("The wonder", "full of wonder", "fantastical",
   r"wonder(?:ment|s)|sense of wonder|magic(?:al)?|imaginati(?:on|ve)|adventur\w*|fairy ?tales?|childlike|enchant\w*|whole new world|mythic\w*", ("Fairy-tale", "Emotional and captivating fantasy", "Fantasy adventure", "Kids' animated")),
 "future": ("The strange future", "somewhere in the future", "science fiction",
   r"futur(?:e|istic)|technolog\w*|robots?|androids?|sci[- ]?fi|science fiction|spaceships?|outer space|aliens?|dystop\w*|cyberpunk", ("Thought-provoking sci-fi", "Imaginative space", "Dangerous technology", "Monsters, aliens", "Action-packed space")),
 "whimsy": ("The whimsy", "whimsical", "whimsical",
   r"whims\w*|quirk\w*|twee|charm(?:ing|s)?|playful\w*|storybook|delightful\w*|cute(?:st)?|adorabl\w*|symmetr\w*|wes andersone?d?", ("Quirky and endearing",)),
 "camp": ("The trashiness", "proudly trashy", "campy",
   r"campy|campiest|high camp|trash(?:y)?|cult (?:classic|film|movie)|schlock\w*|so bad|over[- ]the[- ]top|b[- ]?movies?|chees[ey]\w*|unhinged|ridiculous\w*|exploitation", ("Chilling experiments", "Spooky, scary comedy")),
 "music": ("The music", "carried by its music", "musical",
   r"music(?:al|ian|ians)?|songs?|soundtracks?|bands?|sing(?:s|ing|er|ers)?|danc(?:e|es|ing)|concerts?|punk|jazz|needle ?drops?", ("Song and dance", "Catchy songs", "Dazzling vocal", "Legendary musicians", "Dance rhythms")),
 "hope": ("It leaves you lighter", "leaves you lighter than it found you", "uplifting",
   r"hopeful\w*|full of hope|uplift\w*|life[- ]affirming|joy(?:ful|ous|s)?|feel[- ]good|inspiring|happiness|happiest|healing|optimis\w*|serotonin", ()),
 "past": ("Another time entirely", "somewhere long ago", "a period piece",
   r"period (?:piece|drama|film)|medieval|samurai|(?:1[5-9]|sixteen|seventeen|eighteen|nineteen)th[- ]century|ancient|histor(?:y|ical)|costumes?|victorian|feudal|kingdoms?|empires?|epic", ("Epic history", "Historical battles", "Lavish dramas", "Epic heroes")),
}
IDS = list(FEELINGS)
LABEL = {k: v[0] for k, v in FEELINGS.items()}
_rx = {k: re.compile(r"\b(?:%s)\b" % v[3], re.I) for k, v in FEELINGS.items()}
_NOT = re.compile(r"(?:\bnot?|\bnothing|\bnever|n[’']t|\bwithout|\bisn[’']?t|\bless|\bhardly|\blacks?)\s+(?:\w+\s+){0,2}$", re.I)
_lock = threading.Lock()
_state = {}
SMALL = 500


def _clean(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def voices(slug, rec):
    """[(weight, text)]: the synopsis, the tagline, then each popular review."""
    out = [(1.5, rec.get("synopsis") or "")]
    try:
        with gzip.open(os.path.join(CACHE, slug.replace("/", "_") + ".html.gz"), "rt",
                       encoding="utf-8", errors="replace") as fh:
            page = fh.read()
    except (OSError, EOFError):
        return out
    tag = re.search(r'class="tagline">(.*?)</', page, re.S)
    if tag:
        out.append((0.7, _clean(tag.group(1))))
    for body in re.findall(r'<div[^>]*class="[^"]*body-text[^"]*"[^>]*>(.*?)</div>', page, re.S):
        body = _clean(body)
        if not body.startswith(("Synopsis", "Letterboxd is an independent")):
            out.append((1.0, body[:1500]))
    return out


def read(slug, rec):
    """{feeling: [evidence, [words they used]]} for one film, before ranking.
    A long review touches on everything, so each hit in it counts for less."""
    title = re.compile(r"\b%s\b" % re.escape(rec.get("title") or "\0"), re.I)
    got = {}
    for weight, text in voices(slug, rec):
        text = title.sub(" ", text)
        if not text.strip():
            continue
        w = weight / (1.0 + max(0, len(text) - 300) / 700.0)
        for k, rx in _rx.items():
            hits = [m.group(0).lower() for m in rx.finditer(text)
                    if not _NOT.search(text[max(0, m.start() - 30):m.start()])]
            if hits:
                e = got.setdefault(k, [0.0, collections.Counter()])
                e[0] += w * (1 + 0.35 * min(3, len(set(hits)) - 1))
                e[1].update(set(hits))
    labels = [x[1] for key in ("themes", "mini_themes") for x in rec.get(key) or []]
    for k, v in FEELINGS.items():
        n = sum(1 for lab in labels if lab.startswith(v[4])) if v[4] else 0
        if n:
            got.setdefault(k, [0.0, collections.Counter()])[0] += 1.0 + 0.4 * (min(n, 3) - 1)
    return {k: [round(e, 3), [w for w, _ in c.most_common(3)]] for k, (e, c) in got.items()}


def _rank(films, raw):
    """Evidence -> 0..1, borrowing a little from similar films, so a film whose
    reviews are all jokes still gets a reading."""
    # One person saying it is a hint; it takes two or three to be sure.
    val = {s: {k: math.sqrt(e[0]) * min(1.0, 0.45 + 0.3 * e[0]) for k, e in r.items()} for s, r in raw.items()}
    near = collections.defaultdict(set)
    for s in val:
        for n in films[s].get("similar") or ():
            if n in val:
                near[s].add(n)
                near[n].add(s)
    out = {}
    for s, v in val.items():
        ns = near[s]
        blend = {k: 0.7 * v.get(k, 0.0) for k in IDS}
        if ns:
            for n in ns:
                for k, x in val[n].items():
                    blend[k] += 0.3 * x / len(ns)
        out[s] = blend
    if not out:         # a fresh install, before the first film is looked up
        return {}
    for k in IDS:
        xs = sorted(v[k] for v in out.values())
        lo, hi = xs[int(len(xs) * 0.6)], xs[int(len(xs) * 0.975)]
        for v in out.values():
            v[k] = round(max(0.0, min(1.0, (v[k] - lo) / ((hi - lo) or 1.0))), 3)
    return {s: {k: x for k, x in v.items() if x > 0} for s, v in out.items()}


def load(films):
    """{slug: {feeling: 0..1}} for the catalogue. Reads each page once, then
    keeps the result in data/feelings.json. A crawl adds films every second;
    once there's an answer, new ones are read behind it, never in its way.
    A small catalogue is quick to read, and on a new machine it's all there is,
    so that one is always read in full."""
    if _state.get("n", 0) >= SMALL and "v" in _state:
        if _state["n"] != sum(1 for f in films.values() if not f.get("dead") and f.get("title")) \
                and not _state.get("busy") and time.time() - _state["at"] > 60:
            _state["busy"] = True
            threading.Thread(target=_build, args=(dict(films),), daemon=True).start()
        return _state["v"]
    return _build(films)


def _build(films):
    live = {s: f for s, f in films.items() if not f.get("dead") and f.get("title")}
    with _lock:
        if _state.get("n") == len(live):
            return _state["v"]
        if not _state:
            try:
                with open(STORE, encoding="utf-8") as fh:
                    d = json.load(fh)
                _state["raw"] = d["raw"] if d.get("version") == VERSION else {}
            except (OSError, ValueError, KeyError):
                _state["raw"] = {}
        raw = _state["raw"]
        new = [s for s in live if s not in raw]
        for s in new:
            raw[s] = read(s, live[s])
        if new:
            tmp = "%s.%d.tmp" % (STORE, os.getpid())
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump({"version": VERSION, "raw": raw}, fh, ensure_ascii=False)
            os.replace(tmp, STORE)
        _state["v"] = _rank(live, {s: raw[s] for s in live})
        _state.update(n=len(live), at=time.time(), busy=False)
        return _state["v"]


def said(slug, k):
    """The words people used, for showing why: ["aimless", "drift"]."""
    return ((_state.get("raw") or {}).get(slug, {}).get(k) or [0, []])[1]


# Words people type for a mood but that say too little in a review to score by.
TYPED = {"deadpan": r"funny|funnier|humou?r|comic|comedy", "hope": r"happy|happier|cheer(?:ful|ing)?",
         "scare": r"creepy|spooky", "romance": r"in love|lovers?", "rush": r"exciting|fast",
         "tender": r"kind(?! of)|soft", "bleak": r"dark|darker|heavy", "slow": r"calm|peaceful|drag(?:s|ged|gy)?|pac(?:e|ing)",
         "ache": r"wrecked me|broke me|gutted|destroyed me|moved me|moving", "raw": r"(?:felt|feels|so|too|how) real|honest(?:y)?",
         "adrift": r"lost|no direction|doing with (?:their|his|her|my) li(?:fe|ves)", "beauty": r"the look|looks|looked|shots?",
         "talk": r"talk(?:s|ed|ing)?|writing", "family": r"brothers?", "couple": r"couples?"}
_typed = {k: re.compile(r"\b(?:%s)\b" % v, re.I) for k, v in TYPED.items()}


def from_text(text):
    """Feelings named in the person's own words: ({id: 1 or -1}, [unread words])."""
    out, seen = {}, set()
    for k, rx in list(_rx.items()) + list(_typed.items()):
        for m in rx.finditer(text or ""):
            out[k] = -1 if _NOT.search(text[max(0, m.start() - 30):m.start()]) else out.get(k, 1)
            seen.update(re.findall(r"\w+", m.group(0).lower()))
    return out, seen


# A note is about one film, so its words lean the way the reaction did unless
# they say otherwise: "the violence" under a no is a complaint, "too slow" is
# one anywhere, and "wasn't funny enough" is asking for more.
_CLAUSE = re.compile(r"([.;!?\n,]+|\b(?:but|though|although|however|except|yet)\b)", re.I)
_CANT_STOP = re.compile(r"\b(?:can|could)(?:no|n[\u2019']|\s+no)t\s+(?:stop|help|get enough(?: of)?)\b", re.I)
_JUST = re.compile(r"\b(?:not|n[\u2019']t)\s+(?:just|only)\b", re.I)
_WANT = re.compile(r"\b(?:not|n[\u2019']t|never)\b.*\benough\b|n[\u2019']t\b.*\benough\b|\black(?:s|ed|ing)?\b|\bmissing\b"
                   r"|\b(?:wish|want\w*|need\w*|could|should)\b.*\bmore\b", re.I)
_NOLIKE = re.compile(r"(?:\bnot|n[\u2019']t|\bnever)\s+(?:\w+\s+){0,2}(?:lik\w*|lov\w*|enjoy\w*|car(?:e|ed)|into|buy|stand)\b", re.I)
_BAD = re.compile(r"\b(?:hat(?:e|ed|es|ing)|dislik\w*|too|overly|less|annoy\w*|ruin\w*|spoil\w*|tired of|sick of|bor(?:ed|ing)"
                  r"|put me off|turned me off|tedious|worst|awful|terrible)\b", re.I)
_GOOD = re.compile(r"\b(?:lov(?:e|ed|es|ing)|liked|i like|ador(?:e|ed)|enjoy(?:ed)?|great|brilliant|amazing|perfect|incredible"
                   r"|gorgeous|beautiful(?:ly)?|favou?rite|best)\b", re.I)
_WASNT = re.compile(r"(?:\bnever|n[\u2019']t)\s+(?:\w+\s+){0,2}$", re.I)


def from_note(text, liked):
    """What a note says about its film: {id: 1 more of this, -1 less of it}."""
    text = _JUST.sub(" ", _CANT_STOP.sub(" loved ", text or ""))
    base = 1 if liked else -1
    out, sign, told = {}, base, False
    for part in _CLAUSE.split(text):
        if _CLAUSE.fullmatch(part):
            if part[0].isalpha():       # "but" turns around whatever was said
                sign, told = (-sign, False) if told else (base, False)
            elif part[0] != ",":
                sign, told = base, False
            continue
        if re.match(r"\s*(?:also|still)\b", part, re.I):
            sign = base
        want, nolike = _WANT.search(part), _NOLIKE.search(part)
        if want:
            sign, told = (-1 if re.search(r"\bless\b", part, re.I) else 1), True
        elif nolike or _BAD.search(part):
            sign, told = -1, True
        elif _GOOD.search(part):
            sign, told = 1, True
        for k, rx in list(_rx.items()) + list(_typed.items()):
            for m in rx.finditer(part):
                before = part[max(0, m.start() - 30):m.start()]
                s = sign
                if not want and not nolike and _NOT.search(before):
                    # "It wasn't funny" under a no means you wanted funny.
                    s = 1 if not liked and _WASNT.search(before) else -1
                out[k] = s
    return out
