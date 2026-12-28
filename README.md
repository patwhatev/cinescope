# Cinescope

A local film recommender built on letterboxd's own film graph. You give it a
few films that define a taste. It crawls what letterboxd links to them,
scores every candidate, and serves a grading page. Your verdicts then retune
it each round.

It has no opinion of its own about what's good. Rom-coms, anime, slasher
films and slow cinema all go through the same machinery, and everything
specific to a person lives in that person's **profile**.

Self-hosted, standard-library Python 3.9+, no accounts, no dependencies, no
services beyond letterboxd itself.

## Profiles and pools

```
profiles/<person>/            one per person on this machine (gitignored)
  profile.json                person-wide settings: rating scale, popularity lean, boosts...
  grades.db                   every verdict, tagged with the pool it was given in
  watchlist.csv, KEEPERS.md
  pools/<pool>/               one rough taste: "dumb-comedy", "slow-sci-fi", "90s-anime"...
    seeds.txt                 the films that define it
    scores.json, dailies.html, grades.csv, reports/
data/                         shared letterboxd metadata cache (gitignored)
defaults.json                 neutral starting settings
```

Most people's taste is several tastes. If you blend a comedy pool and an
arthouse pool into one profile vector, you get recommendations that suit
neither. So **each pool is scored on its own**: it has its own seeds, its own
theme centroid, its own graph walk, its own learned channel weights, and its
own reel. A **mix** reel interleaves all of them.

Some things are about the person, not the mood, and apply across every pool:

- **Never.** "Don't show me things like this." It pushes away films similar
  to it, the people in it, and its flavour of theme, in every pool. The theme
  penalty is softer outside the pool where you said it
  (`cross_pool_theme_penalty`).
- **Rating scale.** What each number means to you (see below).
- **Person-wide settings.** Popularity lean, people boosts, junk filters.

### Where a verdict counts

A grade given in a pool's reel belongs to that pool, and a film can be in
several (see [Looking after pools](#looking-after-pools)). Imports and older grades
carry no pool, so they're **auto-assigned** to the nearest pool. "Nearest"
combines theme similarity to the pool's centroid with how directly
letterboxd's graph links the film to the pool's films. Assignment is
recomputed every run, so a new pool picks up the verdicts that clearly fit it
better than your default pool; near-ties stay put. Pin a
film by hand with `profiles.py move`. `profiles.py suggest` flags a pool
whose liked films fall into two distinct groups, and shows both groups.

## Quick start

```bash
./serve.sh             # -> http://localhost:8420
```

With no profiles yet, the page asks who's grading and for three films they'd
watch again, then deals matches straight away (see
[New pools from the browser](#new-pools-from-the-browser)). A short tour opens
the first time you grade.

The same from the command line:

```bash
python3 pipeline/profiles.py new alex                 # creates profiles/alex, pool "main"
python3 pipeline/profiles.py seed main "Paddington 2|2017" "Hot Fuzz|2007" "The Nice Guys|2016"
python3 pipeline/profiles.py pool add anime "hand-drawn, quiet, melancholy"
python3 pipeline/profiles.py seed anime "Perfect Blue|1997" "Mind Game|2004"

./run.sh alex          # crawl + score + build every pool (minutes; cached after)
./serve.sh             # -> http://localhost:8420, a short tour opens on first visit
```

Or start from a letterboxd account. Watched films, star ratings and the
watchlist all become verdicts, and auto-assignment sorts them into pools:

```bash
python3 pipeline/import_letterboxd.py <letterboxd-user> --profile alex --dry-run
python3 pipeline/import_letterboxd.py <letterboxd-user> --profile alex
```

A pool still needs at least one seed, either hand-written or promoted from a
5★ verdict on a re-weigh.

### New pools from the browser

Press **Pools** in the header, then **New pool** (or ⌘K → New pool, or go to
`/p/<profile>/new`).

![Start a pool: pick films you'd watch again](docs/img/pool-start.jpg)

1. **Pick three films you'd happily watch again.** Search, or click one of
   the well-known films on the wall. After the first pick the wall turns into
   matches, and picking one of those adds it too. A film that isn't in the
   local catalogue is looked up on letterboxd along with the films similar to
   it, about one a second, so this works on a machine that has never crawled.
2. **Add a mood, if you like.** Words ("slow and eerie, nothing too gory"),
   era, length, and hidden gems or crowd favourites. What it read from your
   words shows as tokens you can remove, next to the themes letterboxd lists
   on your own films. A word counts only if it's in a hand-checked list of
   what words mean (`CONCEPTS` in intake.py). Anything else is reported as not
   understood, never guessed. "No comedy" leaves a genre out entirely; other
   "no", "not" and "nothing too" words push scores down.
3. **Grade a mini-reel.** Twelve films, same two keys as the grading page,
   each with the reason it's there: letterboxd links it to one of your films,
   it shares their themes, or the same director made it. Sharing a genre
   isn't a reason. Every verdict re-deals what's left: films like the ones you
   loved move up, films like the ones you turned down move back, and a film
   you've seen counts for more than a hunch. That works inside the mood your
   picks set, so liking one dry comedy doesn't turn the pool into comedies
   (`Lessons` in intake.py).

![The mini-reel: grade before naming or saving anything](docs/img/pool-mini-reel.jpg)

4. **Keep it.** Name it, and a full reel opens within a couple of seconds,
   built from films already on disk. The full crawl runs behind your grading
   and offers a deeper reel when it's done. If another pool is being recut,
   this one waits its turn.

Until you keep it, a new pool is a draft: it's saved as you go, listed under
**Unfinished** on the Pools page, and has no effect on your other pools.

The description goes under the pool in profile.json along with `criteria` and
`popularity_lean`; your picks go in seeds.txt. Edit any of them by hand later.

### The related web

**Seed via related web** on the New pool page, or the switch in its header,
opens the other way in. Name one film you've never quite shaken and it opens
out into the feelings it might be about, each a branch you can pull closer (+)
or swap for another (×). Swapping one leaves the rest of the web as it was, and
**Refresh web** starts over with new branches and new films. Open a film to
grade it with the same two arrow keys as everywhere else. The **Wall** (V) shows
the same matches as a grid: one click adds a film.

The two views share one draft, so you can switch at any point. Films you pick,
grades, notes and threads all carry over, and what you said in the web helps
choose the films you're dealt to grade.

A pool you've kept has a web too, from the same switch on its grading page. It
opens on the pool's own films. What you grade or add there is saved to the pool
straight away, and pulling branches or leaving notes steers its next recut.

**Add a note**, on any film you open in the web, takes your own words ("loved
how lonely it was, not the jokes"). The page shows what it heard as more/less
chips you can remove, and says so when it couldn't read one. Notes are saved
with the pool in `notes.json`.

The web runs on feelings (`feelings.py`): 42 of them, such as lonely, deadpan
or slow dread, each with a hand-written list of words people use for it. A film
is scored by how many of the popular reviews on its saved letterboxd page use
them, plus its themes and similar films. `moodwork.py` turns taps, reactions
and typed words into what you seem to be after. Keeping the pool saves that as
`criteria.feelings`, which carries most of its theme score. Pools without it
score exactly as before.

### Looking after pools

![The Pools page](docs/img/pools.jpg)

- **Order.** Drag cards or use the arrows. The same order is used in the pool
  menu and the mix. You can also sort by last cut, most to grade or hit rate.
- **Rename** changes the title only. The folder and URL stay the same.
- **Archive** takes a pool out of the mix and out of recuts. It keeps its reel,
  and its verdicts still count.
- **Delete** removes the pool but never your verdicts. They move to the other
  pools they fit. The folder goes to `profiles/<person>/trash/`.

**A film can be in several pools.** There's one verdict per film, and it counts
in every pool the film is in. Once you have two pools, **Pools** on a film
shows where it is and lets you tick more. Judging a film again in a different
pool's reel adds it to that pool as well.

People work the same way: the circle at top right lists profiles and has
**New profile**. The gear beside each one sets the name they go by and a picture.
Each keeps its own verdicts, pools and star scale. There are
no logins.

<p>
<img src="docs/img/tour-new-pool.jpg" width="49%" alt="Tour: start a new pool">
<img src="docs/img/tour-new-profile.jpg" width="49%" alt="Tour: add another person">
</p>

Other commands:

```bash
python3 pipeline/profiles.py list | use <name> | show
python3 pipeline/profiles.py assign [--pool P] [--all]   # where each verdict landed, and why
python3 pipeline/profiles.py move <slug> <pool>          # pin one
python3 pipeline/profiles.py suggest                     # pools that look like two tastes
./run.sh alex anime                                      # just one pool
./serve.sh --lan                                         # grade from your phone on the same wifi
```

## Grading

![The grading page: one film, the two-key compass](docs/img/grade-armed.jpg)

The first time you open the page, a short tour walks through everything
below, including a practice card that records nothing. It also shows how to
start a new pool and add another person. Replay it from **?**
or **⌘K → Take the tour**, or open any page with `?tour` on the URL.

<p>
<img src="docs/img/tour-1.jpg" width="49%" alt="Tour: welcome">
<img src="docs/img/tour-4.jpg" width="49%" alt="Tour: practice card">
</p>

### Two keys per film

The page shows one film at a time. Key one asks whether you've seen it. Key
two gives the verdict:

| | ← against | → for | ↑ strongly for | ↓ strongly against |
|---|---|---|---|---|
| **← haven't seen** | a firm no (`miss_max`) | like: looks like a fit (`hit_min`) | watchlist: I mean to watch it | never |
| **→ seen it** | didn't like (`dislike_max`) | a hit (`hit_min`) | one above `hit_min` | hated it (1) |

![Key one pressed: the compass shows where each second key lands](docs/img/tour-3.jpg)

The landings come from the profile's scale, so "for" always lands on a hit.
Green means a hit, which steers the next reel toward films like it.

### Refine without lifting a finger

After a verdict, the next film waits for ← or →. That leaves ↑ and ↓ free to
move the verdict you just gave one rung. On `top-heavy`, →↑↑ is a 5★ heavy
seed in three presses.

![After a verdict: the last-verdict ladder and what the re-rank pulled forward](docs/img/grade-verdict.jpg)

| key | does |
|---|---|
| ↑ ↓ | nudge the last verdict a rung |
| Space | "maybe later": unseen, one rung under a hit. Not a yes or a no; it trains lightly |
| Tab | skip for now |
| Z / Backspace | undo, same as the circular arrow beside the film's title. It goes back up to 30 steps and survives a reload |
| Esc | cancel a half-made verdict |
| G | rare gems only / any and all, in every view |
| R | live re-rank on / off |
| ⌘K | jump to any pool, genre, profile, tab or film |
| ? | every key, and the tour |

**Live re-rank.** A strong verdict pulls up to three look-alikes to the
front right away: same director, shared seed paths, shared genres. A like
or a want pulls them forward; a hate or a never sends them to the back. You
can confirm or break a hunch while it's fresh. The new order only lives in
the page; the next recut replaces it. Press **R** (or click the
per-minute counter) to turn it off.

**Filters**, beside the Card / Web / Wall switch, works in all three views and
remembers your choice. It opens **Rare gems** (films few people
have rated) and the decades, from pre-1950 to the 2020s. Pick any number of
decades. Each shows how many films are left.

**Card, Web, Wall**, at the top right of every page you grade on, switches
between one film at a time, the related web and the Wall.

### Watchlist and model picks

Unseen films you're for go one of two ways:

- **Like** (← →) is for likely fits you haven't committed to.
- **Watchlist** (← ↑) is for the ones you mean to watch.

The **Watchlist** tab shows both, the ones you mean to watch first. **Only
ones I love** hides the likes. Select a film and press ↑ / ↓ to move it.
"Watched it" turns it into a seen verdict with a 1–5 rating.

Both count as hits for tuning: a like trains at the scale's
`interest_weights` for `hit_min`, a watchlist film a little harder.
`watchlist.csv` has a `list` column with the same split, where likes are
called `shortlist`.

**Model picks** sit under the list. They are the model's best-scored
films you haven't graded, so discovery doesn't wait on the grading queue.
Nothing there is yours until you press something: select a pick, then press
→ to like it, ↑ to put it on the watchlist, or ← to say no.

![Model picks](docs/img/model-picks.jpg)

**Wildcards.** About one reel slot in ten (`explore_share`) is a wildcard.
Each one is a film from just past the reel's cut, picked for a genre the reel
is short on. A new pool gets none until 30 films from its own reel are
graded. Its match score and crowd rating are hidden, so your verdict
isn't anchored by them. Wildcards show how the model does outside its
comfort zone (see *Measuring it*).

### Sort, reel, getting around

**Sort** lays out every verdict in five groups: seen and liked, watchlist, like,
didn't like and not for me. Each group is split by rung. Select a film,
then:

- ↑ / ↓ moves it a rung.
- ← / → moves it to the next group.

Seen films on the seed rungs become seeds on the next recut. **Reel** is the
whole reel as a poster sheet.

![Sort](docs/img/sort.jpg)

<p>
<img src="docs/img/reel.jpg" width="49%" alt="Reel">
<img src="docs/img/palette.jpg" width="49%" alt="Jump to (⌘K)">
</p>

The header switches pool (or the mix, or starts a new one), genre filter and profile. **Recut**
counts the verdicts you've given since the reel was cut and runs the whole
loop in the background:

pull grades → tune weights → promote seeds → crawl → score → report → build

The page also records how each verdict was given, for `tune.py`'s
diagnostics. These are the `src`, `ms` and `explore` columns in
`grades.db`:

- `src`: fast two keys, a strong key, a nudge afterwards, Space, a list, Sort,
  or a model pick.
- `ms`: how long the card was on screen.
- `explore`: whether the film was a wildcard.

### Rating scales

People use five stars differently, so the scale is a per-profile preset
(`"scale"` in profile.json; see `common.SCALES`):

| | `standard` (default) | `top-heavy` |
|---|---|---|
| meaning | 3 fine · 4 liked · 5 loved | 3 already a solid yes · 4–5 rare |
| hit | 4+ | 3+ |
| becomes a seed | 5 (heavy) · 4 (light) | 5 (heavy) · 4 (light) |
| pushes away | ≤2 | ≤2 |
| letterboxd import | straight across | shifted down a step |

Want-to-see never becomes a seed, however high. That takes a real watch.

## How scoring works

Four channels. Each is normalised by its own 95th percentile, then blended
by weights that `tune.py` learns per pool from your grades:

| channel | measures |
|---|---|
| **graph** | how many of the pool's seeds converge on the film through letterboxd's "similar films" edges, decayed by distance |
| **theme** | cosine between the film's idf-weighted theme vector (letterboxd mini-themes, themes, genres) and the pool's centroid |
| **people** | director / writer / cast overlap with people the seeds over-represent. It only counts in full when graph or theme back it up (`people_gate_floor`) |
| **quality** | letterboxd rating, Bayesian-shrunk toward the mean by rating count |

Corrections, all in settings:

- **`person_repeat_decay`.** A person's 2nd, 3rd... seed film confirms the
  affinity rather than multiplying it, so a few prolific favourites can't
  swamp the crawl budget. `person_cap_per_crawl` bounds it further, and
  "opportunity directors" spend some budget on directors with a single
  strong hit.
- **Anchors.** A pool's hits that aren't seeds act as lighter extra sources,
  so the search widens beyond the seeds alone. Links from anything but a
  hand-picked film count in full only when the themes fit too
  (`link_gate_floor`).
- **Thin films.** A film letterboxd gives only genres ("Comedy, Drama") counts
  as weak theme evidence, not a full match.
- **Negative anchors.** Nevers and dislikes, from every pool. Their theme
  penalty uses only what sets them apart from the pool. The part they share
  with it is projected out, so the pool doesn't penalise itself.
- **`reel_director_decay`.** Spreads the reel across directors.
- **`junk`.** Featurettes are dropped. Shorts must be well-known *and*
  well-regarded. `max_directors` can drop anthologies.
- **`popularity_lean`.** 0 is neutral; above 0 lifts lesser-known films,
  below 0 favours well-known ones.
- **`gem_max_rating_count`.** **Rare gems** lets through films rated by fewer
  people than this. `filter_reserve` is how many extra rare films each reel
  carries for it, and half that for each decade. They stay out of sight until
  a filter is on.
- **`seed_obscurity_bonus`.** 0 is neutral; above 0 makes lesser-known
  seeds pull harder.

## Tests

`./test.sh` drives the real pages in headless Chrome: two-key grading, undo,
the filters, The Web and the Wall, starting and keeping a pool. It builds its
own invented films in a temp folder, so it never reads your profiles and never
goes online. It needs Node 22+ and Chrome.

## Measuring it

`tune.py` prints a scorecard each run. Beyond hit rate and precision@k, it
covers the following.

**Backtest gate.** Verdicts are split by time: the newest `tune.holdout_share`
(25%) are held out. Each weight fitter is trained on the older verdicts and
scored by AUC on the held-out ones. When enough held-out films are seen and
rated, only those are used, because they are the clean labels. The two
fitters are:

- **pearson**: the original nudge by each channel's correlation with the
  0–5 verdict.
- **logistic**: a weighted logistic regression on hit / not hit, blended
  halfway with the current weights.

With `tune.method: "auto"`, whichever fitter wins is used. `--apply` (and so
Recut) refuses new weights that score worse than the current ones by more
than `tune.gate_tolerance`.

**By verdict kind.** Each channel's correlation is shown separately for seen
ratings and for unseen interest. Some channels predict wanting to see a film
but not enjoying it. That usually means they echo what the card shows, such
as the crowd rating, rather than your taste.

**Provenance.** This section shows:

- median time per card;
- hit rate for quick calls vs slow ones;
- how many verdicts were nudged afterwards (a high share means the first two
  keys land in the wrong place);
- wildcard hit rate vs the model's own picks. If they're close, the reel's
  cut is too narrow.

**Trend.** Every `--apply` adds a line to the pool's `history.jsonl`. The
scorecard ends with the last ten recuts: seen hit rate, p@20, and the
backtest AUC before and after.

**Leave-out recall.** `benchmark.py` tests seeding rather than weighting. It
splits the pool's seeds and seen hits into folds. For each fold it re-scores
with those films hidden (`CINESCOPE_HOLDOUT`, written to a scratch file) and
checks whether the rest of the pool finds them again. It reports recall at
reel size, against random, and the median rank. Pass `--weights
graph=.2,...` to try weights without saving them.

```bash
python3 pipeline/tune.py                 # scorecard, no changes
python3 pipeline/benchmark.py --folds 5  # would the pool find your favourites again?
```

Settings resolve in this order: `defaults.json`, then the profile's
`settings`, then the pool's `settings`. `tune.py --apply` writes learned
weights into the pool once it has `tune.min_rows` graded films. Until then
the pool inherits the profile's weights.

## On the data source

Only `/film/<slug>/` and `/director|actor|writer/<slug>/` serve to scripted
clients. Letterboxd's list, genre and similar-film pages sit behind
Cloudflare. Between them, the open pages carry crew, billed cast, genres,
themes, mini-themes, poster/synopsis/runtime (JSON-LD), TMDB/IMDb ids,
rating and count, and a short "similar films" edge list. That edge list is
the whole graph signal, which is why the theme and people channels carry so
much. Fetches are cached in `data/cache/` (30 days) and throttled to about 1
per second.

## Layout

```
defaults.json        neutral settings
starters.json        well-known films across genres for the start-a-pool wall
docs/img/            README screenshots (a demo profile, not anyone's real grades)
run.sh / serve.sh    pipeline for a profile / local server
pipeline/
  common.py          paths, settings, rating scales, verdict semantics -- start here
  pools.py           verdict -> pool assignment, split suggestions
  vectors.py         theme vectors
  profiles.py        CLI: profiles, pools, seeds, assignment
  intake.py          new-pool intake: films + words -> matches, criteria; drafts
  intake_page.py     the start-a-pool, new-profile and first-cut progress pages
  viewbar.py         the Card / Web / Wall switch and Filters, shared by every view
  web_page.py        the related web and the Wall, the other view of start-a-pool
  poolops.py         rename / order / archive / delete pools, film membership
  pools_page.py      the Pools page
  profile_page.py    your name and picture
  fetch.py parse.py resolve.py   letterboxd fetch / parse / title -> slug
  crawl.py           4-phase pool construction (seeds -> depth 1 -> depth 2 -> people)
  score.py           the four channels
  pull_grades.py     grades.db -> pool grades.csv + profile watchlist.csv
  tune.py            scorecard, backtest-gated learned weights, trend
  benchmark.py       leave-out recall of seeds and seen hits
  promote_seeds.py   seed-tier verdicts -> the pool's seeds.txt
  update_keepers.py  KEEPERS.md
  report.py          markdown report per iteration
  build_ui.py        the grading page (pool or mix). MODE=local|artifact
  fetch_posters.py   poster cache
  serve.py           local server + background re-weigh
  import_letterboxd.py  watched / ratings / watchlist -> grades.db
  okru_walk.py       step through a watchlist, one search tab per film
  reparse.py         re-run parse.py over cached html, no network
```
