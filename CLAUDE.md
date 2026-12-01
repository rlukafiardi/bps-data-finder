# BPS Data Finder

## Goal
Locate where a BPS statistic lives (dynamic table, static table, Dalam Angka table, publication, press release)
from a plain-language question, and later return the value. The LLM picks the source; numbers are only ever
copied from API responses, never generated.
Success measured by: Recall@5 and MRR on a golden question set, against bps.go.id site search.

POC: can retrieval over the BPS WebAPI catalog (+ SIMDASI Dalam Angka table lists) put the correct source
in the top 5, better than the site search?
- Slice: domains 0000 (national) + 3200 (Jawa Barat): vars, static tables, publications and press releases
  from 2025-2026; SIMDASI table lists for 3200 and all 27 kab/kota. No kab/kota catalogs: kab/kota questions
  are answered by province tables "menurut kabupaten/kota" or SIMDASI.
  ~50 golden questions written by Radikal from real past searches.
- Method: BM25 vs multilingual embeddings vs hybrid (in-memory numpy), no generation; then LLM query
  parsing (indicator / region / period, acronym expansion, place name -> domain code) as one variant.
- Pass: hybrid + parsing Recall@5 >= 0.70 and >= 15 points above the site-search baseline.
  Stop / rethink: site search already close, or catalog text too thin (titles only).
- Risks, riskiest first: API key + terms + rate limits [cleared 2026-11-02]; SIMDASI coverage vs the printed
  Dalam Angka; var region/period coverage; thin statictable text; golden set quality.
- Out of scope until it passes: value fetching, UI / MCP server, all 514 kab/kota, scheduled refresh, deployment.

## Data
- Sources: BPS WebAPI (webapi.bps.go.id, spec at /documentation/openapi.yaml). Key in the path:
  `/v1/api/list/model/{var|statictable|publication|pressrelease|subject|...}/domain/{domain}/key/{key}`,
  `/v1/api/view/domain/{d}/model/{m}/lang/{lang}/id/{id}/key/{key}`, `/v1/api/domain/type/{type}` (region list),
  `/v1/searching/content/domain/{d}/model/{m}` (BPS's own search: usable as the automatic baseline),
  `interoperabilitas/datasource/simdasi/...` (SIMDASI regional tables, may cover "Dalam Angka" without PDF parsing).
- Terms (excerpts read, full text unverified): key must stay private; non-commercial unless authorized;
  rate limited, no numbers published, no multiple keys/IPs to get around it; apps must show
  "This service uses the Badan Pusat Statistik (BPS) API." Key issued after BPS approves the application.
- Grain / key tables (probed 2026-11-02 with a one-off script, removed; see git history): one row per catalog item.
  Domain 0000: var 1766, statictable 722, publication 5975, pressrelease 2421. Domain 3200: var 612, statictable 503.
  Jabar has 27 kab/kota domains (`domain/type/kabbyprov?prov=3200`).
- Text per item: var has title + def + notes + unit + subject; statictable title + subject only (thin);
  publication and pressrelease have abstract + pdf link; search returns title + body + relevance.
- SIMDASI (Yearbook Dataset = Dalam Angka): service 23 lists tables per 7-digit MFD area (`3200000`):
  id_tabel, kode_tabel (e.g. 1.1.1), judul / judul_en, bab, ketersediaan_tahun. Jabar 153 tables,
  Kota Bandung and Kab Bogor 47 each. Whether that covers the full printed book is unverified.
- Known quirks: envelope is `data: [paging, rows]`; SIMDASI nests a second envelope in `data[1]` with rows
  in `data[1].data`. List endpoints return 10 rows per page, fixed (perpage/per_page/limit ignored).
  Kab/kota catalogs are large (Kota Bandung: var 2506, statictable 4701). Rate limit ~20 requests/min
  (429 after 22 requests at 1/s; 3 s spacing is clean). Search: perpage works (100), category 1 = statictable,
  2 = var, 3 = SIMDASI (url id = base64 of "<id>#<cat>", or of id_tabel for 3), more tables than the lists;
  but pagination is unstable: items repeat across pages and others never show (0-13% missing per domain).
  Search returns nothing for press releases, and for publications outside 0000: use list + `year`. Titles carry HTML (`<sup>`, `<i>`). `domain/type/prov` returns 34 provinces, not 38.
  `load_dotenv()` fails from stdin scripts: pass `.env` explicitly. `domain/type/kabbyprov?prov=` returned
  Aceh for every province from 2026-11-02 evening: use `domain/type/kab` (all 514) and group by code prefix.

## Key decisions (full dated log: docs/decisions-log.md, grep it, never load it whole)
- 2026-11-02: Project created. Type: llm. Tools: uv, httpx, pandas, pyarrow, python-dotenv; in-memory numpy
  vectors for the POC (vector store chosen after it passes). Embeddings / BM25 / pdfplumber added when used.
- 2026-11-02: The LLM picks the source, never the number. Values come verbatim from the API (var data,
  SIMDASI service 25, statictable view) with source, year and footnotes. PDF-only tables: pointer + page,
  any extracted preview labelled unverified. POC tests finding only; value fetching is phase 2.
- 2026-11-02: Slice is national + province only: all 27 Jabar kab/kota catalogs would be ~19k requests
  (~16 h at 3 s); this slice is ~480 requests. All 34 provinces: ~4,600 requests if needed later.
- 2026-11-02: SIMDASI table lists replace PDF table-list extraction (no pdfplumber in the POC). PDF
  extraction comes back only if golden questions miss tables that are in the book but not in SIMDASI.

- 2026-11-02: Golden set v0: 30 questions drafted by Claude (`source=claude`) + 40 seeded from a random
  catalog sample (`source=claude-seeded`), labelled with keyword filters,
  then pooled judging of all methods' top 5 under one rule (asked statistic at asked breakdown). Pass / stop
  is judged on Radikal's real questions (`source=radikal`), not on these.
- 2026-11-02: SIMDASI kab/kota lists (47 tables) are a subset of the printed Dalam Angka: rainfall (Kota Bekasi),
  hospitals (Depok), rice production (Kab Karawang) have no table there. PDF route may come back for kab/kota.
- 2026-11-02: LLM rewrite = Gemini API free tier, `gemini-3.5-flash-lite` (free; prompts may be used by
  Google, fine for public-statistics questions). Rewrite returns an Indonesian BPS-style query + region;
  search uses question + rewrite. Cached per model/prompt/question. Prompt examples must not come from
  eval questions (v2 swapped leaked examples for neutral ones).
- 2026-11-03: POC passed: rewrite+hybrid+region R@5 0.93 vs BPS search 0.19 (+74 points; brief asked
  >= 0.70 and >= 15 points). Judged on the 70 Claude-written questions only: Radikal chose not to add real
  ones (accepted risk: real searches are messier). Collect real queries once there is a user-facing app. Search
  coverage: second pass at 50/page cut dropped tables from 8.1% to 0.7%; BPS search API returns nothing
  for most full-sentence queries (199/210 empty), so the baseline is the keyword+retry variant.

## Status
- Tooling (2026-11-14): pre-commit via `.githooks/` (after a fresh clone: `git config core.hooksPath .githooks`): gitleaks, large-file and merge-conflict checks, ruff lint and format (blocking; the format commit is in `.git-blame-ignore-revs`); Dependabot monthly (uv, npm, pre-commit). No GitHub Actions CI while the account has a billing lock. Tests: `uv run pytest -q`.
- Works: catalog builder, region lookup (`src/retrieval/regions.py`), BM25, dense (multilingual-e5-small),
  RRF hybrid, region-aware ranking, eval (`uv run python -m evals.run_eval`).
- Results (2026-11-22: 96 rows, rewrite v2+hybrid+region R@5 0.979 / MRR 0.830, `evals/history.csv`); the run below is 11-04 on the complete catalog (74,945 rows), 88 Claude-written questions, pooled judging, R@5 / MRR:
  BPS search literal 0.09/0.09 and keywords+retry 0.19/0.15 (measured on the first 70 questions,
  `evals/site_search_baseline.py`), bm25+region 0.85/0.68, hybrid+region 0.82/0.70,
  rewrite v2+hybrid+region 0.98/0.83 (`evals/history.csv`, `docs/eval-report.html`). Misses: "garis kemiskinan
  provinsi" (rank 8), "harga sembako di pematangsiantar" (rank 7).
- Built (full build, plan approved 2026-11-03; log in `docs/decisions-log.md`): search API with a results cutoff (only hits scoring at least
  0.7 of the best) and a `no_match` flag (best hit has under 30% of the question words), values API, region filter, web page `web/`
  (`uv run pytest -q tests`, `npm run test:e2e`), refresh script (`scripts/refresh.sh`, also saves the indexes the API loads) and eval report
  (`docs/eval-report.html`), architecture diagram (`docs/architecture.py`; update it when a component, store or flow changes). Not registered
  as a BPS application (owner's call).
- Live since 2026-11-04: https://cari-data-bps.netlify.app (Netlify `cari-data-bps`, token copied from the jabodetabek
  project), API https://api-823141605435.asia-southeast2.run.app (Cloud Run `api`, GCP project `bps-data-finder`, personal
  account via `./gcloud.sh`, max 1 instance, 2 GiB, catalog bucket `bps-data-finder-data` mounted read-only, keys in Secret
  Manager). Cold start about 42 s from the container start (saved indexes since 2026-11-05). Deploy steps in the README; after every deploy `scripts/check_live.py` and `node tests/e2e/live.mjs`.
- Public since 2026-11-16 (owner's go): this repo itself, https://github.com/rlukafiardi/bps-data-finder, with the decisions log and the LinkedIn drafts. History rewritten first to remove the personal email (it was in `gcloud.sh`, 60 commits); `gcloud.sh` now reads the account from the ignored `.personal_account`. Never push without the owner's go; before a push scan new files (gitleaks hook, no personal email). The old `bps-data-finder-showcase` repo is archived with a "moved" README (the LinkedIn post links to it). The export script and the `showcase/` folder were removed (2026-11-16).
- Next (updated 2026-11-22, details in the log of that day: BPS Dalam Angka and glosarium still down; since the floor 64 unique questions, 66% rewritten, 5% `no_match`; cutoffs 0.7 and 0.8 both kept all 5 hits on 12 likely-genuine questions, so neither is validated and the sender of a question is not logged; Claude judged 8 of them into the golden set as `source=claude-logged` (owner has not confirmed them); year-in-question miss fixed, deployed and pushed (commits 63a21e9 and d98c62c, revision api-00009-cbp, R@5 0.979 / MRR 0.830 on 96 rows); the `no_match` hole for "jembatan" with a rewrite was measured and not built (question-words-only coverage: 5 golden false positives, a rewrite-aware variant still 1)): (a) when real questions exist in the Cloud Run logs (unique questions only, none of the owner's tests): the share with a Gemini rewrite (retry once on a 503, 30 s cooldown, deployed 11-05), how often `no_match` fires (floor 0.3) and whether the results cutoff (0.7 of the best score; 0.8 is the option) fits them, and turn real questions into golden-set rows; (b) owner: Dalam Angka links still fail on BPS (rechecked 12-01, still down; 11-22 in Chrome: national link shows "Gagal Memuat Tabel"; glosarium endpoint still HTTP 500), retry later; if they load, try the kab/kota link (23,598 links); (c) billing: Rp569 on 11-05, Rp1,529 on 11-01..15 for the whole account (forecast Rp1,257 for the month vs the Rp20,000 budget; Class A Rp1,177, Jabodetabek's us-central1 bucket Rp1,021, registry Rp248, Cloud Run intercontinental egress Rp37); moving this bucket to the US gives nothing (free Class A already used up by Jabodetabek); 11-16 usage.py: Class A 1,837 / Class B 6,463 ops, registry 0.74 GB (over the free 0.5), November bill read 12-01: Rp4,661 for the whole account (forecast was Rp1,257), registry Rp1,506 and Scheduler Rp880; bps side checked (1 job, 1 image 0.66 GiB, not the cause), idx and jabodetabek listed 12-01: registry now 1.41 GiB (bps 0.66, idx 0.46, jabodetabek 0.29) matches the 1.33 GiB-month bill, 4 Scheduler jobs in the account (log 12-01); (f) [done 2026-11-16: `get()` raises BpsError on SIMDASI's HTML error page (not cached), Dalam Angka tables answer 502 "Tabel Dalam Angka BPS sedang bermasalah"; see log]; (e) [done: posted by the owner, final text in `docs/linkedin/post.md` and the log, 2026-11-07]. Start about 42 s (saved indexes); keep-warm works.
- Ideas: (1) finder-first [done] (2) unified catalog index [done] (3) Dalam Angka index via SIMDASI
  [done for lists; PDF route dropped] (4) hybrid BM25 + embeddings [done] (5) LLM query rewrite + region
  gazetteer [done: Gemini free tier, prompt v2] (6) fallback kab/kota -> province -> national [done:
  region filter + kab/kota name stripping] (7) fetch values verbatim (var data, SIMDASI 25, statictable view)
  [done: `src/values/`, `/api/value`] (8) web page [done, local; redesigned answer-first 2026-11-04; MCP server dropped] (9) period matching (month / quarter /
  year in the question vs title) [done] + BM25 title weight 5 [done] (10) BPS glosarium endpoint as acronym list [blocked 2026-11-04: endpoint returns HTTP 500 "service is currently unavailable"; retry later] (11) page numbers in publications: read the 80
  yearbook PDFs (1.1 GB; all 3,649 are 36 GB) [parked 2026-11-04: pilot works on one book, value unmeasured, see decisions log] (12) rank tables with an old newest year lower when the question names no year [dropped 2026-11-04: no eval gain, see decisions log] (13) slow-server message [done 2026-11-04]; (14) Cocok? feedback buttons [done 2026-11-04]; (15) copy citation, (16) CSV, (17) open-table link [done 2026-11-04]; (18-19) web ideas: chart, region dropdown [open, ranked in decisions log] (20) a note on BPS numbers that look odd (e.g. DIY hotel rooms), never a correction [open] (21) `no_match` that catches a rewrite changing the topic noun ("jembatan" -> road tables): embedding-similarity floor between the question and the top hit, or a softer "check this is the right table" note; needs calibration on the 96 rows [open, word-overlap versions measured and dropped 11-22]
