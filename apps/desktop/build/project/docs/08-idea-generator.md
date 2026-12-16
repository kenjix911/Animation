# Idea generator: 10 ideas, honest scores, YouTube check

> **2026-12-02: the app uses the Idea Lab now** (`src/stages/00-lab.ts`, docs/13-overhaul.md P1): ideas for the
> director (any place, any era) with hook, beginning/middle/end, characters, place, key visual moments, a separate
> critic's rubric (hook, visual, fun, originality, clarity, buildable, simple) added up in code, and a code check of
> what the studio can't build yet. The narration is written per idea. This file still describes `npm run ideas`
> (the older kids-in-the-bedroom generator), which stays for `npm run calibrate`.

## What you do

```
npm run ideas -- --preset scary            # 10 scored ideas in ~1 minute
npm run ideas -- --preset funny --seed "school picture day"
npm run make -- --idea <idea-id>           # turn the one you like into a video
```

Output: `ideas/<date>-<preset>.md` (readable list, best first) and `.json` (for the app).
Each idea shows a score out of 100, a letter tier, the score breakdown, its biggest
weakness, and the YouTube evidence (top comparable videos with views and age).

## How it works

```
archetypes + recent history ─▶ 1 GENERATE (LLM) ─▶ 2 MARKET CHECK (code + YouTube API) ─▶ 3 CRITIC (separate LLM call) ─▶ 4 SCORE (code) ─▶ list
```

1. **Generate** (`prompts/generate-ideas.md`): one call writes 14 candidates spread
   across at least 6 archetypes (max 2 per archetype), each with a premise line, a
   one-paragraph story sketch, a planted detail, an ending, and **two search queries**:
   a *specific* query (this exact angle) and a *pattern* query (the broader trope).
2. **Market check** (code only, no AI opinions): YouTube Data API looks up comparable
   Shorts for both queries and computes Demand and Room (below).
3. **Critic** (`prompts/score-ideas.md`): a **separate** LLM call that never sees the
   generator's reasoning scores the 7 judgment criteria against anchored examples. It must
   name each idea's biggest weakness.
4. **Score** (code): weighted total, safety gate, then keep the best 10 while preserving
   archetype variety.

Why split it this way: a model grading its own ideas inflates scores. Code computes the
market part, a separate critic does the judgment part, and real results recalibrate both
over time (see "Keeping scores honest").

## Archetypes (from `docs/07-kids-story-psychology.md`)

| id | Archetype | Example premise | Evidence |
| --- | --- | --- | --- |
| impostor | Someone close isn't who they seem | "My sister came home early. My sister also texted: 'still at Maya's.'" | Strongest: 25M, 8.2M, 5.5M hits |
| secret-sight | Only I can see the truth | "Some grown-ups are monsters in people costumes. Only I can see the zippers." | 44M, 3.6M hits |
| deadly-rule | In this world, X is dangerous | "In this world, if you laugh after sunset, you float away." | 11M, 9M hits |
| whodunit | One of us is a monster; viewers guess | "Someone in my class is a werewolf. Full moon is Friday." | 7.4M, 4.7M hits (crowded) |
| protector | A small/loved one protects the hero (or vice versa) | "Every night-light is a tiny guard. Mine is the smallest." | Hamster story, Tickle Monster 4.9M |
| invisible-friend | Imaginary or invisible friend | "My imaginary friend moved out… into my brother's room." | 6.8M, 2.4M hits |
| haunted-everyday | A normal object/place acts wrong | "My reflection is one second late." | Weak: best ~35K, very crowded |
| comedy-flip | Scary setup, silly reveal | "The thing under my bed is scared of my snoring." | Tickle Monster 4.9M |

Archetypes live in `config/scoring.json`. Their prior weights update from your own results.

## Score (out of 100)

| Criterion | Pts | Who scores | What earns full marks |
| --- | --- | --- | --- |
| Hook clarity | 15 | Critic | A 10-year-old gets the premise from line one in 2 seconds |
| Emotional stakes | 15 | Critic | Someone the hero loves is at stake (sibling, parent, friend, pet) |
| Kid agency | 10 | Critic | The kid solves it with a test, ability, clue or courage |
| Fear sweet spot | 10 | Critic | Tension then release; spooky-goofy, fantasy threat, not disturbing |
| Twist / payoff | 10 | Critic | A planted detail pays off; the ending flips the opening |
| Comment & rewatch | 10 | Critic | A question viewers want to answer, a detail worth rewinding for |
| Production fit | 10 | Code + critic | Uses existing assets; new assets needed lower the score |
| **Market evidence** | **20** | **Code** | Pattern proven on YouTube recently, and room left for this angle |

Tiers: **A** 80-100 · **B** 65-79 · **C** 50-64 · **D** under 50.

**Safety gate (pass/fail, not points):** no realistic threats, gore, injury, parental
abuse/abandonment, adult horror characters, harm songs, real brands/IP or well-known kids'
characters. A failed idea is dropped and logged, not shown with a low score.

### Market evidence (code)

Per idea, using the YouTube Data API:

1. `search.list` for the **pattern** query: `type=video`, `videoDuration=short`,
   `publishedAfter` = 90 days ago, `order=viewCount`, `maxResults=25`, `relevanceLanguage=en`.
2. `search.list` for the **specific** query, same filters but `order=date` (finds crowding).
3. `videos.list` (`statistics,contentDetails`) for all returned ids, max 50 per call.
4. `channels.list` (`statistics`) for their channels: channel average = viewCount ÷ videoCount.

Then:

- **Demand (0-12)** from the pattern query's best views-per-day and its outliers
  (a video at 3× or more its channel average, so a small channel's hit counts more than
  a big channel's normal day):
  - best video < 10K views → 2 · 10K-100K → 5 · 100K-1M → 8 · 1M-5M → 10 · > 5M → 12
  - minus 2 if none of the top 5 is a 3× outlier (a big channel effect, not the idea)
- **Room (0-8)** from the specific query's last 30 days:
  - start at 8; minus 1 per 2 uploads in the last 30 days whose views are under 5K,
    down to 0 (crowded and not working)
  - plus 2 (max 8) if no upload in the last 30 days copies this exact angle
  - **copycat risk:** minus 3 if the specific search already shows a 1M+ video from the
    last 30 days (you'd be arriving after the wave of copies)
- **Market = Demand + Room**, capped at 20.

Quota (current docs): `search.list` has its own bucket of **100 calls/day**; `videos.list`
and `channels.list` cost 1 unit each from 10,000/day
([YouTube quota page](https://developers.google.com/youtube/v3/determine_quota_cost)).
14 candidates × 2 searches = 28 search calls, so about 3 batches a day.
Cache results for 7 days per query in `cache/youtube/`.

**TikTok:** there's no TikTok API for looking up other creators' views for commercial
users; its Research API excludes creators and commercial users
([TikTok](https://developers.tiktok.com/doc/research-api-faq)). YouTube is the evidence
source. TikTok trends can be noted by hand in `config/trends.json` (optional).

## Keeping scores honest

The owner asked that scores not always be high. These mechanisms keep them truthful:

1. **Code computes the market score.** The LLM can't talk it up.
2. **A separate critic** grades against anchors (below) and must give each idea's
   biggest weakness and a "why not higher" line.
3. **Anchors in the critic prompt:** one 90-point idea, one 60-point idea and one 35-point
   idea, with reasons, so scores mean the same thing every run.
4. **No forced curve.** If a batch is weak, it shows as weak, with a note to try another seed.
5. **Show the base rate:** every list shows `base_rate_note` from `config/scoring.json`
   ("Typical uploads in this format get a few thousand views; hits are rare outliers"). The score ranks ideas; it doesn't promise views.
6. **Calibration loop:** 7 and 28 days after a video publishes, pull its views
   (`videos.list`) and save `{predicted_score, archetype, views_7d, views_28d}` to
   `jobs/history.json`. Every 20 published videos, `npm run calibrate` refits the criterion
   weights and archetype priors in `config/scoring.json` and reports how well scores predicted
   views (rank correlation). If scores stop predicting, the report says so.

## Critic anchors (copy into the prompt)

- **90:** "My sister came home early. Then my phone buzzed: my sister, still at the
  sleepover." Instant hook, family stakes, the kid tests with their secret handshake,
  fantasy impostor, handshake planted early, "what's your secret code?" comments, simple
  assets. Proven pattern.
- **60:** "The elevator has a 13th floor at night." Clear hook, but no one the hero loves
  is at stake, weak agency, and the trope is crowded.
- **35:** "A haunted house tour goes wrong." Vague hook, no stakes, no kid edge, and no
  payoff idea.

## Output format (each idea)

```
#2  THAT'S NOT MY SISTER                             88  A
Premise: My sister came home early from her sleepover. Then she texted me: "still at Maya's."
Archetype: impostor · Est. length 60-75 s · New assets: none
Breakdown: Hook 14/15 · Stakes 13/15 · Agency 9/10 · Fear 8/10 · Twist 9/10 · Comments 9/10 · Production 9/10 · Market 17/20
Biggest weakness: the impostor pattern is popular; it needs our own test (the handshake) to stand out.
Safety note: the real sister is safe the whole time; keep the impostor goofy.
YouTube: pattern "not my mom" top 25M (21 d), 5.5M (12 d); this angle: 8 uploads in 30 d, median 12K.
```
