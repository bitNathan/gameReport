# Design Write-up: Indie Game Market & Niche Report

Expands on `README.md`. This document lays out the architecture the README points toward, and marks the **decisions still open** (🔶) and **key obstacles** (⚠️). It doesn't make the decisions. Where it says "lean", that's a suggestion, not a choice.

---

## 1. Verdict on the README architecture

**Overall the approach works.** It's the standard "git scraping" / [Flat Data](https://githubnext.com/projects/flat-data/) pattern (scheduled Action → append data → derive artifacts → publish), and it fits a low-volume daily pull. The cost is close to zero and nothing needs to be hosted.

Five problems stand out. Each is covered in more detail below.

1. **The README treats two kinds of data as one.** RSS items are *events*: something new appeared. Itch browse lists and Steam stats are *snapshots*: here's the ranking or number today. Trends depend on snapshots (rank movement, review velocity). They need separate schemas and separate dedup rules. (§3)
2. **The gamebeeper feed list barely covers indie games.** Of its 34 feeds, only about 2 are indie-focused (Indie Games Plus, itch.io Devlogs). The rest are AAA, console, and hardware news (IGN, Xbox Wire, Digital Foundry…). That's useful as macro context, but weak as a niche signal. (§4.1)
3. **"Markan MCP" belongs to the skill layer, not the pipeline.** MCP is something Claude calls interactively. The Actions pipeline should call Markan's **GraphQL** endpoint directly. Keep MCP for the analysis skills. (§4.2)
4. **It's unclear where Claude runs.** "Compares to an existing Claude doc each day" implies an LLM in the daily loop. Whether that happens inside Actions (API key, cost, non-determinism) or locally on demand is an architecture decision, not a detail. (§6)
5. **There's no taxonomy layer.** Comparing a proposal with the market needs a shared vocabulary (genre, mechanic, art style, platform…). Itch tags, Steam tags, and free-text news don't share one. This is the hardest part of the project, and the README doesn't mention it. (§5)

---

## 2. Detailed sketch

```mermaid
flowchart LR
  subgraph Sources
    A1[Itch browse .xml<br/>new / popular / per-tag]
    A2[Itch feeds<br/>feed/new.xml, devlogs.xml]
    A3[News RSS<br/>gamebeeper subset + indie additions]
    A4[Markan GraphQL<br/>Steam games, tags, est. sales]
  end

  subgraph "GitHub Actions (daily cron)"
    B1[fetch_*.py<br/>raw responses]
    B2[normalize.py<br/>→ events.jsonl / snapshots.jsonl]
    B3[enrich.py<br/>tag mapping → shared taxonomy]
    B4[build_db.py<br/>JSONL → SQLite]
    B5[aggregate.py<br/>daily stats + diffs]
    B6[render.py<br/>static HTML dashboard]
  end

  subgraph Outputs
    C1[(data/ JSONL<br/>committed, source of truth)]
    C2[(market.db<br/>GitHub Release asset)]
    C3[GitHub Pages<br/>dashboard + dated reports]
  end

  subgraph "Claude skills (local / on-demand)"
    D1[trend-review<br/>current vs previous report,<br/>JSONL diff, SQL over db]
    D2[proposal-fit<br/>design doc → taxonomy →<br/>comparables & niche report]
    D3[Markan MCP<br/>live Steam lookups]
  end

  A1 & A2 & A3 & A4 --> B1 --> B2 --> B3
  B3 --> C1
  C1 --> B4 --> C2
  C1 --> B5 --> B6 --> C3
  C2 --> D1 & D2
  C3 --> D1
  D3 --> D2
```

### Pipeline stages

| Stage | Input → Output | Notes |
|---|---|---|
| **fetch** | HTTP → `raw/YYYY-MM-DD/<source>.xml\|json` (optional) | Keeping raw responses lets you re-parse after a parser bug without losing history. 🔶 Whether to keep raw (§7, D3). |
| **normalize** | raw → JSONL rows with a fixed schema + `schema_version` | One parser per source type, not per feed. Atom and RSS both go through `feedparser`. |
| **enrich** | rows → rows + `taxonomy_tags[]` | Deterministic tag mapping first. An LLM is optional, only for free text (news). |
| **build_db** | all JSONL → `market.db` | Rebuild from scratch on each run, so JSONL stays canonical and the DB is disposable. |
| **aggregate** | db → `stats/YYYY-MM-DD.json` | Tag frequency, rank deltas, new entrants, velocity. Plain SQL, no LLM. |
| **render** | stats → `site/` | Jinja templates + a small chart lib. Pages deploys `site/`. |

### Proposed data shapes (illustrative)

```jsonc
// events.jsonl — something appeared (dedupe on source + guid/url)
{"schema_version":1,"kind":"event","source":"itch:feed/new","guid":"...","url":"...",
 "title":"...","published":"2026-11-29T10:00:00Z","fetched":"2026-11-29T12:00:00Z",
 "raw_tags":["roguelike","pixel-art"],"taxonomy_tags":["genre:roguelike","art:pixel"]}

// snapshots.jsonl — state of a ranked list or a metric today (never deduped across days)
{"schema_version":1,"kind":"snapshot","source":"itch:browse/top-rated/tag-horror",
 "captured":"2026-11-29","rank":7,"game_id":"itch:someone/game","title":"...",
 "price":0,"raw_tags":["horror","short"]}

// steam_snapshots.jsonl — per-game metrics from Markan
{"schema_version":1,"kind":"steam_snapshot","appid":123,"captured":"2026-11-29",
 "reviews_total":1520,"reviews_positive_pct":0.91,"est_owners":"...","tags":["..."],
 "price":9.99,"release_date":"2026-03-04"}
```

### SQLite schema sketch

- `games(game_id PK, platform, title, url, first_seen, release_date, price)`
- `game_tags(game_id, tag_raw, tag_canonical, source)`
- `list_snapshots(source_list, captured, rank, game_id)` drives the rank-movement trends
- `steam_metrics(appid, captured, reviews_total, positive_pct, est_owners, ...)`
- `news_items(guid PK, source, published, title, url, taxonomy_tags)`
- `taxonomy(tag_canonical PK, facet, aliases_json)`
- Views: `tag_daily_counts`, `tag_momentum_7d_30d`, `new_entrants_by_tag`

---

## 3. Events vs snapshots ⚠️

This distinction matters most for whether the trend analysis works.

- **Events** (news items, new itch uploads, devlogs) answer "how much activity is there in niche X?" Supply side: how many people are *making* horror deckbuilders.
- **Snapshots** (itch popular/top-rated lists by tag, Steam review counts over time) answer "what is *succeeding* in niche X?" Demand side.
- **Niche = demand ÷ supply.** A tag that shows up often in popular lists but rarely in new uploads is the classic underserved niche. You can only compute this if both kinds of data are collected and kept separate.

Dedup rules differ by kind. Events dedupe forever on a GUID. Snapshots must *not* dedupe across days, because the repetition is the signal.

---

## 4. Sources

### 4.1 News RSS (gamebeeper list)

The [feeds.json](https://github.com/dante0747/gamebeeper.gg/blob/main/data/feeds.json) list (MIT) has 34 feeds in these categories: Latest (11), Platform (6), PC (3), Reviews (6), Trailers, Esports, Industry, Hardware (2), Indie (3: Siliconera, Indie Games Plus, itch.io Devlogs). There are no Steam feeds.

🔶 **D1. What role does news play?**
- (a) Macro context only: industry events, platform shifts, a "what's in the conversation" section of the report.
- (b) Niche signal: requires classifying free text into the taxonomy (LLM or keyword rules).
- (c) Drop most of it and replace with indie-focused sources (e.g. Steam "Upcoming"/Next Fest coverage, indie-focused outlets, r/IndieDev or r/gamedev RSS, itch jam listings).

⚠️ Republishing feed text on a public dashboard raises copyright and ToS questions. The safe default is to store and show title + link + derived tags only.

### 4.2 Steam via Markan

Markan advertises free, no-account MCP and GraphQL access to about 200k Steam games and DLC, including **estimated** sales ([listing](https://mcpservers.org/servers/markan-games-developers)). These are vendor claims I haven't verified.

⚠️ **Single point of dependency.** It's a free third-party service with unknown rate limits, uptime, and lifespan. Build a thin client wrapper so it can be swapped for SteamSpy, Steam's public `appreviews`/`appdetails` endpoints, or Gamalytic-style sources.
⚠️ **"Estimated sales" are a model, not data.** Most such estimates derive from review counts × a multiplier (the "Boxleiter" approach, with wide variance by genre and price). The report should label them as estimates and ideally show review counts alongside.
🔶 **D2. Which Steam games do you track?** All 200k daily isn't realistic or useful. Options: (a) a watchlist plus games matching tracked tags, (b) new releases in the last N days plus top-K per tag, (c) a rotating sample. This choice sets the pipeline's runtime and the db's growth.

### 4.3 Itch

Itch officially supports appending `.xml` to browse URLs to get an RSS feed ([itch update post](https://itch.io/updates/rss-feeds-for-browsing-games)). It also has `feed/new.xml`, `feed/featured.xml`, `feed/sales.xml`, and per-tag feeds ([tag-rss tool](https://itch.io/tools/tag-rss)). Verify the exact URLs before relying on them.

Browse feeds return 36 games per page, and `?page=2` onwards works (checked to page 3 on 2026-12-25). The overall, platform and genre/tag popular lists are fetched three pages deep, a top 108. Games can move between pages during a run, so one may be listed twice.
⚠️ Itch has no public sales or download numbers. "Popular" is itch's opaque ranking. That's useful as a relative signal, not as performance.
🔶 **D3. Live itch feeds or the [itchio-popular-pages-dataset](https://dominosxpizza.itch.io/itchio-popular-pages-dataset)?** It's not either/or. The dataset could **backfill history** (solving cold start, §8) while the feeds give daily freshness. Check its licence, date range, and schema compatibility first (it's already a TODO in the README).

---

## 5. Taxonomy, the core problem ⚠️

Every downstream feature (trend by niche, proposal comparables) depends on mapping three vocabularies into one:

| Source | Vocabulary |
|---|---|
| Itch | Free-form-ish creator tags + genre field; long tail, inconsistent ("roguelike", "rogue-lite", "roguelite") |
| Steam | Curated user tag set (~400 tags), voted, ordered by weight |
| News / proposal docs | Natural language |

🔶 **D4. How is the canonical taxonomy built?**
- (a) **Adopt Steam's tag set as canonical** and alias itch tags onto it. Fast, well-understood, but biased toward Steam's view of genres.
- (b) **Faceted custom taxonomy** (genre / mechanic / theme / art style / perspective / session length / platform / price tier). Better for niche definition ("cozy × deckbuilder × short sessions"), but it has to be maintained by hand.
- (c) **Embeddings** (tag or description vectors, nearest-neighbour). Handles the long tail and free text, but it's opaque, adds a model dependency, and is harder to show on a static dash.

🔶 **D5. What is a "niche"?** A single tag? A tag pair or triple? A cluster? Pairs grow combinatorially, so you'll probably need a minimum-support threshold. This definition decides what the dashboard can show.

The jeffzzq "22 tags on itch" devlog in the README TODOs is relevant here. Read it before choosing.

---

## 6. Where Claude runs 🔶

**D6. LLM inside the daily pipeline, or only on demand?**

| | (a) Deterministic pipeline, Claude on demand | (b) Claude in Actions daily |
|---|---|---|
| Daily output | Stats, diffs, charts | Above + written narrative summary |
| Cost | ≈ $0 | API tokens per run (small, but recurring) |
| Secrets | None | `ANTHROPIC_API_KEY` in repo secrets |
| Reproducibility | Full | Narrative varies run to run |
| "Compare with yesterday's doc" | Done by skill when you ask | Automatic, stored in `reports/` |

A hybrid is common: the pipeline emits a structured `diff.json` every day, and an LLM summary runs weekly, or only when the diff crosses a threshold.

🔶 **D7. What is "the existing Claude doc"?** A markdown report committed to the repo, a Claude Docs or Artifact page, or the Pages HTML? It decides how the skill reads "previous" and writes "current". The simplest option is a dated markdown file in `reports/` that git diffs cleanly.

### Skill: `trend-review`
Inputs: latest + previous `stats/*.json`, `git diff` of JSONL (or better, a pre-computed diff, since raw JSONL diffs get large), SQL access to `market.db`. Output: a narrative of what changed, which tags are rising or falling, notable new entrants, and anomalies.
⚠️ The skill needs the db locally. Add a `scripts/fetch_db.sh` (`gh release download`) and keep the SQL query set in the skill so Claude doesn't invent ad-hoc schema guesses.

### Skill: `proposal-fit`
Flow: design doc → extract structured profile (genre, mechanics, theme, scope, price, platform) → map to taxonomy → query comparables (itch + Steam) → niche metrics (supply, demand, momentum) → prior-art list → report.
⚠️ **Survivorship and visibility bias.** The data only shows games that surfaced in popular lists or were tracked. "Nobody made this" may really mean "nobody who made this got visible". The report needs to say this.
⚠️ **Prior art vs. performance.** Finding similar games is easy. Saying how *this* one would perform is mostly speculation. 🔶 **D8. How assertive should performance claims be?** Ranges with comparables, a qualitative score, or no prediction at all, just positioning?

---

## 7. Storage & publishing decisions

🔶 **D9. Where does data live?**
- (a) JSONL in `main`. Simple, but every daily commit adds noise to history.
- (b) A separate `data` branch (or a separate data repo). Keeps `main` clean. This is the usual git-scraping pattern.
- (c) Releases only. No git history of data, which loses the "diff the JSONL" feature.

⚠️ **Growth.** Snapshot data grows by roughly (lists × items × days). Per-tag itch lists × 30 items × 365 days is fine. Steam metrics for thousands of games daily adds up within a year. Plan to partition JSONL by month (`data/snapshots/2026-11.jsonl`) and compress older months.

🔶 **D10. Release cadence for `market.db`.** One rolling `latest` release with the asset overwritten, vs. dated releases (lots of releases, but true point-in-time archives). Release assets max out at 2 GB each.

🔶 **D11. Dashboard tech.** Pre-rendered static charts (simplest), client-side JSON + a chart lib, or SQLite-in-browser (sql.js / `sql.js-httpvfs`) for ad-hoc queries on Pages. The last is powerful, but more work and only worth it if people other than you will explore the data.

🔶 **D12. Public or private repo?** Pages on a private repo needs a paid plan. A public repo exposes your tracked watchlist and, later, any proposal analyses. Keep proposal docs and their reports **out** of the public pipeline either way.

---

## 8. Key obstacles (summary)

| # | Obstacle | Impact | Mitigation direction |
|---|---|---|---|
| O1 | **Cold start.** Trends need history; day 1 has none. | Weeks before momentum metrics mean anything | Backfill from the itch dataset and Markan historical fields, if any; start collection ASAP, even before analysis is built |
| O2 | **Taxonomy mismatch** across itch/Steam/text | Cross-source comparison is unreliable | D4. Start with a small hand-curated alias table and grow it |
| O3 | **Weak indie signal** in the news feed list | Noise in "trends" | D1. Curate indie sources |
| O4 | **Third-party dependency** (Markan) | Pipeline breaks or estimates change silently | Wrapper + record `source_version`; alert on schema change |
| O5 | **Estimates presented as facts** | Misleading reports | Label estimates; show the raw review counts |
| O6 | **GitHub Actions scheduling quirks** | Missed days | Scheduled workflows on public repos are disabled after 60 days without repo activity (daily data commits count as activity); cron can be delayed under load; add `concurrency:` to prevent overlapping runs; make runs idempotent per date |
| O7 | **Rate limits / ToS** on itch and Markan | Blocks or bans | Polite delays, a descriptive User-Agent without personal details, caching, use feeds rather than HTML scraping |
| O8 | **Schema drift** in your own JSONL over time | Old rows break new code | `schema_version` field from day one; migrations happen in `build_db.py` |
| O9 | **Repo bloat** | Slow clones | D9 / monthly partitioning |
| O10 | **Proposal-fit overclaiming** | False confidence in a game decision | D8; explicit bias caveats in the skill's output template |

---

## 9. Suggested ordering (not decisions, just dependency order)

1. Resolve D3/D4/D5 enough to define the snapshot schema, then **start collecting immediately** (O1).
2. Normalize + build_db + a minimal stats JSON.
3. `trend-review` skill against real data (decide D6/D7 once you've seen what the diffs look like).
4. Dashboard (D11).
5. `proposal-fit` skill, last, because it depends on everything above and on enough history.

## 10. Open TODOs carried from README

- [ ] Read chimi-scraper (npm). Possible itch scraping reference; check whether it's needed if `.xml` feeds suffice.
- [ ] Read the jeffzzq "22 tags on itch" devlog. Feeds D4/D5.
- [ ] Evaluate the itchio-popular-pages-dataset. Feeds D3/O1.
- [ ] Verify Markan GraphQL schema, rate limits, and whether it exposes history.
- [ ] Verify exact itch `.xml` URLs and page size.
- [ ] Review prior art: matcha / rss-gpt (LLM-summarized feeds → patterns for D6), feed-to-sqlite (normalize/build_db), Flat Data (Actions pattern), steamboard / steamforecast MCPs (alternative Steam sources for O4).
