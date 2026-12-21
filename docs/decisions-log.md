# Decisions log

Dated findings, decisions and incidents, newest last. Search with grep; the key decisions that still shape
the work are in `CLAUDE.md`.

## 2026-11-03: full build, risks 1-2

- Plan: Netlify page (`web/`) + Python search/values API on Cloud Run (HF Spaces as fallback host), values
  verbatim for var / SIMDASI / static tables, monthly local refresh. Netlify Functions can't run the torch
  model; a Netlify-only build would drop semantic search (R@5 ~0.81 instead of 0.93).
- BPS WebAPI terms (all 23 sections read via a fetched summary; verbatim text and the BPS content policy
  of section 20 unverified): public non-commercial use allowed. Requirements: credential tied to its
  registered application (register / update the app description for the public site), token server-side
  only, one token and no rate-limit evasion, attribution "This service uses the Badan Pusat Statistik (BPS)
  API.", no implied endorsement, derived results not presented as official, no altered data, caching OK
  but never present stale data as current (show period + retrieved date), commercial use needs approval.
- var values: `/api/list/model/th/domain/{d}/key/{k}?var=` lists periods (`th_id`, `th`), newest = max `th`.
  `/api/list/model/data/domain/{d}/var/{var}/th/{th_id}/key/{k}` returns `vervar` (rows), `turvar`,
  `tahun`, `turtahun` (sub-periods, e.g. Februari/Agustus), `var` (unit, decimal, note), `last_update`,
  and `datacontent` keyed by the concatenated vals vervar+var+turvar+tahun+turtahun
  (e.g. `11005430126189` = Aceh, var 543, turvar 0, 2026, Februari -> 5.88).
- static table values: `/api/view/domain/{d}/model/statictable/lang/ind/id/{id}/key/{k}` -> `table` (HTML,
  82 KB for table 1555), `updt_date`, `excel` link. Parser to be checked on merged headers.
- Links without slug work (HTTP 200, right page): `https://{site}/id/publication/{YYYY/MM/DD rl_date}/{pub_id}`
  and `/id/pressrelease/{YYYY/MM/DD}/{brs_id}`; `{site}` is `www.bps.go.id` or the domain_url. PDF links
  carry a token and are never shown.

## 2026-11-03: risk 4, startup cost (measured locally, M-series Mac)

- Imports 4.4 s, catalog + BM25 2.5 s, e5-small + 75k embeddings 5.4 s, first hybrid query 1.0 s; peak
  memory ~1.6 GB (`ru_maxrss` is bytes on macOS). torch is 613 MB on disk (macOS wheel).
- Cloud Run needs 2 GiB; cold start with min instances 0 estimated 15-30 s. Mitigations in order: serve a
  plain float32 matrix (115 MB) instead of the cache parquet, CPU-only torch wheel in the image (the default
  Linux wheel bundles CUDA), then an ONNX query encoder without torch. Decide at deploy with a measured cold
  start. No local Docker: Cloud Build builds the image remotely.

## 2026-11-03: region filter + kab/kota name stripping (fallback ladder)

- Found by using the API: "TPT kota bandung 2025" and "jumlah penduduk miskin kabupaten garut" returned
  off-topic Dalam Angka tables of that kab/kota (civil servants, health workers): its own tables all repeat
  "di Kota X", which BM25 rewarded, while the answer was the province table "menurut Kabupaten/Kota".
- Added 5 golden questions for the case (`source=claude-ladder`, labelled with keyword filters before the
  change): kab/kota with no own table, answered at province or national level.
- Fix: retrievers take an allowed-domain set (bm25s `weight_mask`, dense score mask); RegionRank searches
  only kab/kota + province + national, and removes **kab/kota** names from the scored text. Removing
  province/national names too cost 5 questions whose answering titles contain the name ("Statistik
  Indonesia 2026", "Provinsi Sumatera Utara Dalam Angka 2026"), so those stay.
- rewrite+hybrid+region R@5 / MRR: before 0.88 / 0.67 (75 q), after 0.93 / 0.70; ladder questions 0.20 -> 1.00,
  original 70 unchanged at 0.93. One genuine shift: "indeks kedalaman kemiskinan tiap provinsi kota dan desa"
  4th -> 6th. Pooled judging added var:1900:1017 (NTP Tanaman Perkebunan Rakyat) for "NTP perkebunan babel".

## 2026-11-03: public app not registered with BPS (Radikal's decision)

- Radikal decided not to register the public website as an application in the BPS developer portal. The
  terms (section 2) tie each credential to its registered application and let BPS restrict or revoke
  requests; if the key stops working after the site goes public, check this first.

## 2026-11-03: values (`/api/value`, `src/values/`)

- One shape for all three table types (title, unit, period + available periods, columns, rows with
  `highlight`, note, source, updated, `fetched_at`). Numbers are the API's own text: var values via the
  `datacontent` key (vervar + var + turvar + tahun + turtahun), Dalam Angka via each cell's `value`, static
  tables via the exported HTML. Nothing is computed, rounded or reformatted.
- BPS client: one slot per 3 s for all visitors together (the key's limit is ~20/min), a visitor whose slot is
  more than 15 s away gets 429 "coba lagi sebentar"; answers cached 24 h and shown with their fetch time (the
  terms forbid presenting stale stored data as current). Errors never carry the URL: it contains the key.
- Dalam Angka tables list columns that most rows have no value for (the province total row has them): a
  missing cell is shown empty, not treated as an error.
- Static tables are Excel exports without header tags (title row, header row, data, footnotes). pandas
  `read_html` corrupted them (years became `2021.0`, thousands separator guesses), so `html_grid` reads the
  cells with lxml (merged cells repeated across their span). Known limits: a two-level header shows its
  second row as the first data row; short footnotes (<20 chars, e.g. `*)Backcasting`) stay as data rows.
- Tests: `tests/test_values.py` (7, inline tables copied from live shapes). A deliberate bug in the value-key
  order made one fail; after restoring the file a stale `.pyc` (same size, same second) still failed: clear
  `__pycache__` when a mutation check looks wrong.
- Live checks through the API: var (national, Jabar), Dalam Angka (Jabar, years 2023/2025), static (Jabar);
  400 for a publication, an unknown period; 404 for an unknown doc; the key does not appear in the log.

## 2026-11-03: web page (`web/`) and link checks

- Page: plain HTML/CSS/JS, no build step, Netlify-ready. Welcome card, search box + example chips, result
  cards (type badge, region, years/date, "Lihat Angkanya" + "Buka di BPS"), value panel (phone: bottom sheet,
  desktop: right side panel; year picker, sticky header and first column, asked region highlighted and scrolled
  into view, fetch time, BPS attribution). Text is set with `textContent` only; CSP `script-src 'self'`.
  Light and dark follow the system. Not done: other languages, a focus trap inside the panel, an About page.
- Security headers: `web/_headers` (CSP with `connect-src 'self' API_ORIGIN`, frame-ancestors none, nosniff,
  referrer and permissions policy). At deploy replace `API_ORIGIN` there and `API_BASE` in `web/config.js`;
  the API's `ALLOWED_ORIGINS` must be the Netlify site.
- Tests: `npm run test:e2e` (11 checks, real Chrome, fake API replaying recorded responses, served under the
  real headers; asserts the CSP is not violated, no third-party requests, wording rules, 44 px targets, no
  sideways scroll, phone/desktop/light layouts; screenshots in `tests/e2e/shots/`, ignored by git).
  `LIVE=1 npm run test:e2e` runs the page against the real API on :8000 (one Gemini + a few BPS calls).
  Three deliberate breaks (titles as HTML, no bottom sheet, a stiff word) each failed the matching check.
- Link checks (`tests/e2e/links.mjs sample.json`, 15 s between pages): publication and press-release links
  built by us open the right page (6 of 6, including province sites). Tables: BPS's own national link
  renders; province and kab/kota sites answer headless Chrome with a bot-defense challenge (HTTP 520 on a
  `TSPD` request), which we do not work around, so their table pages cannot be checked here. Our Dalam Angka
  token form (`id#3#domain`) equals the 5,271 national/province links BPS gave us; for kab/kota it is
  unchecked, and the 3 dynamic tables that search never listed fail inside bps.go.id. Those 23,598 + 3 rows
  now have no link (`url` null): the page shows their numbers but no "Buka di BPS".
- Found while testing: the BPS websites rate-limit visitors (429 after ~6 page loads in 20 s).

## 2026-11-03: period matching and BM25 title weight

- Trigger: "BRS DKI Januari 2025" never found its exact-title publication. Cause: BM25 divides by document
  length and BRS publications carry long abstracts (979 chars vs an empty one for "Juli 2025"), and the abstract
  names the data month (Desember 2024), not the release month; the exact title ranked 98th in dense and
  beyond 300th in BM25, so no re-ranking could save it.
- Two changes, measured separately (88 questions, rewrite+hybrid+region R@5 / MRR; baseline 0.932 / 0.729):
  1. Period matching (`src/retrieval/period.py`, applied in `RegionRank`): month / quarter / year parsed from
     the question and each title (ranges expanded, glued "Desember2024" handled, base years like "Seri 2010",
     "2018=100", "SP2020" ignored; Dalam Angka rows use the years BPS has them for). Agreement boosts the
     score (x1.3 month / quarter, x1.15 year), a different period demotes it (x0.7 / x0.75), a title without
     a period is left alone. Alone: 0.943 / 0.737; period questions 0.92 -> 1.00. It cannot fix a document
     that is missing from the candidates.
  2. BM25 title weight 5 (`TITLE_WEIGHT`, title counted 5 times): tried 1, 2, 3, 5, 8, 12, 20 on all
     questions; flat from 5 to 12 (Recall@5 0.943-0.955), worse at 20 (kab/kota fallback questions slip).
     Took 5, the lowest value on the plateau, so abstracts still count. Together: 0.955 / 0.800.
- 13 period questions added before the change (`source=claude-period`, labelled by title keywords).
  16 questions improved, 6 got worse; the two big "regressions" were label gaps (the new ranking found
  other tables that answer the question: current wage tables by education, "NTP Menurut Subsektor") and
  were added by pooled judging under the same rule as before. Final: **0.977 / 0.831**; misses left:
  "garis kemiskinan provinsi" (rank 8), "harga sembako di pematangsiantar" (rank 7).
- A first unit test for the title weight passed even with the weight reverted (it set the weight itself);
  rewritten to use the shipped value, then confirmed to fail on a revert.
- Not done, by size: page numbers inside publications. The catalog holds only title, abstract and PDF link.
  Page-level search needs the PDFs read: all 3,649 PDFs of 2025-2026 are 36 GB (median 7.6 MB, 479 over 20 MB),
  too much at the BPS rate limit; the 80 yearbooks (Dalam Angka, Statistik Indonesia) are 1.1 GB. PDF links
  carry a token, whether they are text or scans is unchecked, and bulk downloads need a look at the terms.

## 2026-11-04: page numbers inside publications, pilot on one yearbook (parked)

- Terms re-read: the API terms PDF (Dec 2022, scanned images, read by eye) says nothing about downloading PDFs;
  section 12 sends content use to the website terms. The website terms (`https://www.bps.go.id/en/term-of-use`,
  section 13, read through a fetch summary with verbatim quotes) allow copying, distributing, extraction and
  modification, commercial or not, with credit (title, access date, direct link). No ban on bulk download found;
  sections 14-15 only reserve monitoring and blocking. Old `S&K.pdf` link is a 404.
- PDF link tokens expire: a link stored in the catalog returned "Invalid Token"; a fresh one comes from one
  `view/.../model/publication/.../id/` call (`data.pdf`). The download server ignores Range requests and ran at
  about 50 KB/s (12.8 MB in ~4 min).
- Pilot on Statistik Indonesia 2026 (920 pages, text layer, 36 near-empty pages): the contents pages list every
  table with its printed page. Parsed 406 tables (codes `x.y.z` and `x.y`; section headings dropped because they
  never get a page); printed page + 44 = PDF page, and the table title is on that page for 404 of 406. Table-title
  BM25 found the right page for the test questions ("garis kemiskinan" hal. 331, "kejahatan menurut polda" hal.
  302, "inflasi bulanan" hal. 635); "angka harapan hidup" has no table in that book.
- Values: `pymupdf` `find_tables().extract()` scrambles separators ("71896 ," for 718,96). Filling each cell with the
  words inside its box keeps the text exact ("718,96", "1.110,92"). Checked on all 406 tables: 55,789 numbers
  inside the table box, 0 lost and 0 duplicated (mutation check: a removed or swapped cell is caught). Not
  covered: wrong column header, multi-level headers (came out partly blank), tables that continue on a next page,
  and a footer URL that can land in a cell (filtered). `pymupdf` is 4x faster than `pypdf` (17 s vs 74 s).
- Catalog count: 157 yearbook-type publications, 153 province + 4 national, no kab/kota (publication lists were
  only pulled for national and provinces). Province and national yearbooks mostly compile tables already in
  var / SIMDASI (not measured). The known gap (kab/kota tables absent from SIMDASI) needs ~1,000 more PDFs.
- Decision: parked. Cost (new result type, per-layout parser, hours of polite downloading, "read from PDF,
  unchecked" labels) against an unmeasured gain. Revisit when the logged real queries show how many end with only
  a publication link and no table; first slice then = 4-5 kab/kota books. Pilot scripts were in the scratchpad
  and are not in the repo.

## 2026-11-04: web page redesign, answer-first (`web/`)

- Looked at the page as a first-time visitor (phone, light and dark, desktop) before changing it. Found: the how-to
  card sat above the search box; the panel opened on the oldest years, so on a phone a 2002-2016 table showed
  2002-2004; the asked region's value was not pulled out; an old archive table ranked first without any sign it was
  old; the desktop panel dimmed the list it belongs to. Radikal chose "answer-first" over a visual refresh or
  guided steps (steps would drop the free-text rewrite and region matching).
- Changes: headline + search first with a short "Cara pakai" card below (first visit, remembered, reopened by ?);
  "Paling cocok" tag on the first result unless it is old; "Data lama" tag when the newest year is more than 2
  years back (`OLD_AFTER_YEARS`), with "Tahun terakhir di judul: N" so the source of the year is clear; answer
  strip at the top of the panel: the asked region's row, last three columns with a value, cells copied as given;
  a table with years across opens on its newest year (only if the years ascend); desktop: panel beside the list
  (no dimming layer, `aria-modal` false), phone keeps the bottom sheet.
- API: results carry `latest_year` (`src/retrieval/period.latest_year`: newest year in the title, or the years BPS
  has a Dalam Angka table for). 98% of archive tables have a year in the title, only 2% of dynamic tables, so the
  tag mostly covers archive tables. A title year that is a base year (not a period) could in rare cases show a
  wrong "Tahun terakhir"; the card says where the year comes from.
- Tests: 11 browser steps pass. Mutation checks: no scroll to newest, answer strip taking the first three
  columns, no old tag, desktop without the side layout each fail a step. The first answer-strip assertion used a
  6-column fixture and could not tell first from last three columns; it now also checks the 15-column archive
  table.
- Open: kab/kota Dalam Angka link format still unverified; (12) rank tables with an old newest year lower when the
  question names no year (Garut question puts a 2002-2016 table first).

## 2026-11-04: web page ideas after the redesign (all open, ranked by value for cost)

Before deploy: (13) slow-server message after ~5 s (Cloud Run cold start 15-30 s is an estimate, not measured);
(14) "Cocok?" Ya/Tidak buttons per result, logged with question + doc_id, no IP, rate limited: real labels for the
next golden set. Cheap: (15) "Salin kutipan" button (BPS website terms section 13 require credit with title,
access date, direct link); (16) CSV download of the shown table, cells as given; (17) `?q=...&buka=<id>` link that
opens a table. Bigger: (18) small chart of the asked region's row for years-across tables (numbers parsed from
"1.110,92" for drawing only, needs a parse test); (19) a region dropdown to correct a wrongly recognised region.
Low: light/dark toggle (page follows the device setting, no switch), panel focus trap, recent searches, English.
Outside the page: idea 12 (rank old tables lower).

## 2026-11-04: ideas 10, 12, 13

- (13) done: the page shows "Servernya baru bangun..." when a search takes over 5 s (`SLOW_AFTER_MS`), cleared when the
  answer arrives. Browser step added; fails if the timer is never cleared (it overwrote the result count) or the
  threshold is raised to 50 s.
- (10) blocked: `/v1/api/list/model/glosarium/key/{key}` returned HTTP 500 `{"status":"Error","message":"This service is
  currently unavailable"}` with no parameters, with `prefix=t`, and with `prefix=t&perpage=500` (3 calls, 3 s apart). Not
  our parameters; retry on another day before dropping. Not built: nothing to put in the prompt without the entries.
- (12) dropped: demoting tables whose newest title year is older than today minus 2 (no year in the question), measured
  on the 88-question set with the cached rewrite (baseline R@5 0.977, MRR 0.831): all old-year tables, factor 0.85 ->
  0.966 / 0.812, 0.7 -> 0.955 / 0.810; archive tables only (`statictable`), 0.85 -> 0.977 / 0.821, 0.7 -> 0.966 / 0.820.
  The Garut question improved (archive "2002-2016" tables left the top 5), but 4-5 golden questions gained one rank and
  1-2 lost their top-1, because their golden answer is an old table ("2008 - 2017" visitors; a regional-revenue archive).
  Old tables are valid answers, so the page keeps the "Data lama" tag and does not mark an old table "Paling cocok".
  Reopen if real feedback (idea 14) shows people skipping old tables.

## 2026-11-04: idea 14, "Hasil ini cocok?" Ya/Tidak per result

- `POST /api/feedback` {q, doc_id, verdict ya|tidak} -> 204 and one stdout log line (`event: feedback`), like searches: no IP.
  doc_id must be in the catalog (404 otherwise); per-IP limit shared with search (20/min) plus a global 200/min cap.
  CORS now allows POST and the Content-Type header. The page footer says questions and ratings are logged without identity.
- Probe found a bug: a body of `NaN` returned 500, because FastAPI's 422 reply echoes the input and nan cannot be encoded.
  Fixed with a `RequestValidationError` handler that returns only loc + msg; NaN, Infinity, `[1]`, empty body now give 422.
  With 230 spoofed client IPs: 200 x 204, then 30 x 429 (the global cap works).
- Logs are the only store: Cloud Run keeps stdout in Cloud Logging for a default retention (30 days, unverified). Export the
  `feedback` and `search` events to a file before they expire (part of the refresh script) or the labels are lost.
- Unverified before deploy: the per-IP limit trusts the first X-Forwarded-For entry, which a caller can set; the global
  cap is what protects the log volume.

## 2026-11-04: ideas 15-17 in the table panel

- (15) "Salin Kutipan": `"<table title>", Badan Pusat Statistik, diakses <date, Asia/Jakarta> dari <BPS link>` (title, access date and
  direct link, as the website terms ask). Hidden when the table has no BPS link. Panel only: publications and press
  releases have no panel, so they have no citation button yet.
- (16) "Unduh CSV": the shown table, cells as BPS gave them, separated by `;` (CSV_SEPARATOR) with a BOM: Excel in an Indonesian
  locale splits on `;` because `,` is its decimal mark. pandas needs `sep=";"`. A cell that starts with `= + - @` and is not a number
  (or a lone "-") gets a `'` in front so a spreadsheet does not run it as a formula.
- (17) "Salin Tautan": `?q=<question>&buka=<doc_id>`. The search runs first (the asked region is highlighted), then the panel
  opens; a link with only `buka` opens the table without searching. The period is not in the link.
- Browser clipboard needs `clipboard-sanitized-write` as well as `clipboard-write` in the test's permission override. Running the
  browser suite while the catalog refresh was loading the machine crashed Chrome ("Connection closed"): run them one at a time.

## 2026-11-04: BPS Dalam Angka (simdasi) table pages fail to load

- Radikal opened a BPS-supplied Jawa Barat Dalam Angka link in a normal browser: "Gagal Memuat Tabel. Silakan coba beberapa saat lagi.
  (Error: Error Unknown)". The built Kota Bandung link failed the same way. So the failure is BPS's page, not our kab/kota link
  format, and the format cannot be verified while it lasts. Plain curl and headless Chrome are no use as a check: curl gets the same
  error shell for every link, and the anti-bot layer refuses headless Chrome (HTTP 520 from /TSPD/).
- Decision: change nothing on the page. "Lihat Angkanya" shows the numbers from the API, which does not depend on that page;
  kab/kota Dalam Angka cards keep having no BPS link. Retry in a browser on another day; if the BPS pages load again, check the
  built kab/kota link then. Untested: whether dynamic-table (var) links open.

## 2026-11-04: catalog refresh script and the first eval report

- `scripts/refresh.sh [recent|all]`: `pull_catalog --refresh` (recent = current-year publication and press-release lists;
  all = every page, resumable through `data/raw/catalog/refresh_started`), build the catalog, show added/removed rows by type,
  run `evals.run_eval --smoke` (fails below Recall@5 0.947 = 0.977 minus 3 points, then the previous catalog is put back), and
  rebuild `docs/eval-report.html`. First real run: 74,938 -> 74,945 rows (6 publications, 1 press release added, none removed),
  smoke 0.977. Not in the script yet: the bucket upload and the Cloud Logging export of `search`/`feedback` events (deploy).
- Eval report: every `run_eval` run saves its questions to `data/processed/eval_results.parquet` and appends one row per method to
  `evals/history.csv` (58 rows backfilled from the old text outputs, no intervals for those). `evals/report.py` builds the HTML with
  bootstrap 95% intervals and paired comparisons of each step.
- Finding: hybrid vs BM25 + region alone is -2.3 points (interval -6.8 to +2.3), and embeddings on top of rewrite + BM25 are
  +3.4 points (-1.1 to +9.1): both within noise on these 88 questions. Region ranking (+31.8) and the rewrite (+14.8) are clear.
  The embedding model costs the Cloud Run image size and cold start, so whether to ship it is open until real questions
  (idea 14 ratings) can settle it. MRR differences were not tested.

## 2026-11-04: first deploy

- GCP project `bps-data-finder` (personal account, billing "My Billing Account 1"; the Rp 20,000 budget alert has no project
  filter, so it covers this project too). Free tiers of Cloud Run and Artifact Registry are per billing account, shared with
  the jabodetabek project (pricing pages could not be read in full: unverified). CLI through `./gcloud.sh` (copy of the
  jabodetabek wrapper, login in `.gcloud/`, refuses project commands unless the account is the personal one).
- Image: CPU-only torch 2.15.0 (installed before the other locked packages: installing it after let sentence-transformers pull the
  NVIDIA build), embedding model baked in, `HF_HUB_OFFLINE=1`. 739 MB compressed, built by Cloud Build in 2 min 45 s. Catalog,
  embeddings and the two region lists in the private bucket `bps-data-finder-data`, mounted read-only at /app/data.
- Cloud Run `api`: max 1 instance (the BPS spacing is in memory), 2 GiB, 1 vCPU, CPU boost, min 0, service account `api-runtime`
  (bucket objectViewer, accessor on the two secrets only). Cold start 53 s (mount <1 s, imports + catalog + BM25 ~41 s, model <1 s,
  embeddings ~12 s); the page's timeout went from 45 s to 90 s. Speed-up candidates: vectors as .npy, BM25 index saved.
- Limits before going public: the per-client key is the last X-Forwarded-For entry (Cloud Run appends the address it saw; a forged
  first entry did not lift the limit on the live service), global caps search 120 / value 60 / feedback 200 a minute.
- Gemini free tier on 2026-11-04 evening: 3.5-flash-lite 14-40 s or 504, other Flash models mostly 503; a 2-minute cooldown after a
  failure keeps searches fast (without the rewrite, R@5 0.83 instead of 0.977). Re-measure and consider `gemini-3.5-flash`
  (2 of 5 calls ok at about 2.5 s) once it answers; a model change needs a new eval run.
- Netlify site `cari-data-bps` was created with Netlify login protection on (`sso_login: true`, every visitor got 401): turned
  off through the API. Live checks: `scripts/check_live.py` (14 checks) and `tests/e2e/live.mjs` (desktop and phone) pass.

## 2026-11-04: "Buka di BPS" for press releases was a 404

- Radikal: "pariwisata bali" -> Buka di BPS -> "404 - Page Not Found". Cause: bps.go.id press-release addresses now need a slug
  after the id (`/id/pressrelease/2026/08/03/169528/<slug>.html`); without it HTTP 404, with any slug the right page (the real slug
  is used). The format without a slug worked on 2026-11-03 (6 of 6), so BPS changed it. All 5,450 press-release links were
  rebuilt (no other column changed); 6 random ones across regions open the page of their title. Publications still work
  without a slug. `check_live.py` now opens 2 press-release and 2 publication links from live searches after every deploy.
- Tables: BPS's own links from its search answer 200 with the right page title, so the address is known to bps.go.id; whether
  the table then fills in needs a browser (plain requests cannot tell, headless Chrome is challenged on province sites).
- Later the same evening Radikal opened the Bali dynamic-table link (`statistics-table/2/MTI5IzI=/...`) in a browser: it works.
  So the table links are right, and the earlier "Gagal Memuat Tabel" was bps.go.id failing for a while.
- Same night: the Kota Bandung Dalam Angka link we built and the BPS-supplied Jawa Barat Dalam Angka link both show "Gagal Memuat
  Tabel (Error Unknown)" in Radikal's browser, while a Bali dynamic table opens. So bps.go.id's Dalam Angka (statistics-table/3)
  pages fail in general, BPS-supplied links included; the kab/kota link format stays unverified. Nothing changed on the page.
  Recheck in a browser on 2026-11-05; if they still fail, add a short note on Dalam Angka results that the BPS page may not open.

## 2026-11-04: dynamic-table column names; registry cleanup

- Radikal: the DI Yogyakarta hotel table (var 3400:75) showed columns "Akomodasi  Tahun", "Kamar Tahun" and "Satuan: Tidak Ada
  Satuan". Cause: the sub-period id 0 ("Tahun", yearly) came as a number and the code only dropped the string "0"; labels kept
  BPS's stray spaces. Fixed (`column_label`, unit hidden when it says there is none), likely affecting most yearly tables; live in
  revision api-00003 (image eeb42ab).
- The same table's numbers are odd (DIY 222 hotels, 21 rooms; Sleman 87 hotels, 9 rooms) but equal BPS's raw datacontent, so they
  stay as given. Guess, unverified: values from 1,000 up were typed with the Indonesian thousands dot and cut by decimal 0.
- The cancelled first build had pushed a 3.5 GB image (b013b0c, with the NVIDIA packages); it and dddcdc6 were deleted after checking
  the service runs eeb42ab. One image left (739 MB). Older revisions point at deleted images: roll back by redeploying, not by
  shifting traffic.

## 2026-11-04: LinkedIn post and carousel (drafts, not posted)

- Post draft v2 (`docs/linkedin/post-draft.md`): the owner's own bottleneck first (every province and kabupaten has its own BPS site;
  numbers hard to find, especially in publications); one limit: publications link to the publication, the numbers inside the PDF
  are not shown. No accuracy claim (skill rule), no repo link (private).
- Carousel (`docs/linkedin/cari-data-bps-carousel.pdf`, 8 pages, built by `build_carousel.py` from live-page phone screenshots made by
  `capture_shots.mjs`). Facts: "lebih dari 540 situs" = 548 regional addresses in BPS's own region lists (34 provinces, 514
  kab/kota) + bps.go.id; catalog counts from the 2026-11-04 build (74,945: Dalam Angka 28,926, tabel angka 20,898, tabel arsip
  16,016, berita resmi 5,450, publikasi 3,655); Garut figures from the live Jawa Barat Dalam Angka table (year 2025).
- Check before posting: Gemini reliability, billing, BPS application decision, Dalam Angka pages on bps.go.id (carousel avoids the
  "Buka di BPS" button on those). Rebuild the carousel from the live page if the wording or layout of the page changes.

## 2026-11-04: voice feedback on the first drafts ("AI slop")

- Owner: the post and carousel read as AI slop, e.g. "BPS dibantu model bahasa". Causes found: passive stacks from avoiding the first person,
  pipeline explained in the post, slogans ("Satu angka, banyak situs"), a labelled "Satu batasan:" paragraph, and the builder's
  bold-label-plus-gloss triplet on every feature page. The owner's own final Jabodetabek post is the reference (gua, active verbs, one
  concrete number, tools named once, links last). `social-posting` skill reworked (workspace commit after this entry); the post
  (v3, gua, "AI") and the carousel copy (`carousel-copy.md`, v2) are rewritten and wait for the owner's OK before any page is built.
- Same day, after the owner's OK: the carousel is rebuilt from `carousel-copy.md` (neutral voice, no "Tulis di komentar" line on the
  last page, no labelled triplets, headline plus one sentence per page). The owner posts it; final texts get recorded here.

## 2026-11-04: public showcase repo (option B), tests no longer need the pulled data

- Scan before deciding (full history, 61 commits): one author (GitHub noreply), no key values, no employer or local paths; the only
  personal email is in `gcloud.sh` (since e4708ac), and the working notes hold the billing account name and budgets. Chosen: a curated
  export as for Jabodetabek, so the working repo stays private and no history is rewritten. No data-rights blocker (no BPS data
  committed except ~20 KB of test fixtures).
- `scripts/export_showcase.py` (allow-list, leak scan with your .env values, noreply identity check, local commit, never pushes) writes
  `projects/bps-data-finder-showcase/` (README from `showcase/README.md`, MIT licence written after the scan). Not exported: CLAUDE.md,
  this log, LinkedIn files, gcloud.sh, deploy and publish scripts. Scan hits fixed on the way: a `radikal` source label in
  `evals/README.md` (now `owner`), and a pattern that matched across lines.
- The exported tests failed on a fresh checkout (region lists and `requests.log` lived under `data/raw/`): `tests/conftest.py` now
  points the region lists at `tests/fixtures/catalog/` (BPS's own public lists) and the pull tests log to a temp file. 27 tests pass
  in both repos.
- Not pushed: the owner creates the public repo and pushes after the scan; the BPS-application decision is still open.
- 2026-11-04: showcase published by the owner's go: https://github.com/rlukafiardi/bps-data-finder-showcase (public, one commit, noreply author,
  MIT). Final scan before the push: authors, tree grep for email, billing and cloud ids, 61 tracked files. Update it with the export script
  and a normal push after the scan; the private repo stays private.

## 2026-11-05: day-after checks

- Dalam Angka pages on bps.go.id still fail server-side (BPS-supplied national, Jawa Barat and Bali links, and the Kota Bandung link we built:
  "Gagal Memuat Tabel Statistik"); dynamic and static table pages load. So the rule stays (no "Buka di BPS" on Dalam Angka results, a note instead)
  and the kab/kota link format stays unverified. A browser check by the owner is still the only way to confirm they work again.
- Gemini free tier: direct calls today, `gemini-3.5-flash-lite` 2 of 5 ok (median 1.3 s), `gemini-3.5-flash` 3 of 5 (median 2.6 s); the failures are fast 503s
  (1-3 s), not the 14-40 s of last night. On the live API, 3 searches spaced beyond the cooldown: rewrite used in 2 (1.7 s each). The stored secret equals the
  local key (hash compared). Over the 12 h since the deploy, 0 of 171 searches used the rewrite: the evening outage, plus test searches inside the 2-minute
  cooldown. Idea, needs a deploy: retry once on a fast 503 and shorten the cooldown, since half of the calls work and one 503 now switches the rewrite off for
  two minutes. Not worth switching models on 5 calls each.
- Keep-warm (`api-keep-warm`): 156 pings in 12 h, all 200, latency up to 0.09 s; no cold start after 14:58 UTC on 11-04.
- Usage (`scripts/usage.py`, adapted from Jabodetabek; the free amounts are per billing account): this project's month to date 443 requests, 587 vCPU-s,
  813 GiB-s (1.4% and 1.0% of the free vCPU-s and GiB-s at its pace; the first day includes setup tests); Jabodetabek 3.1% and 0.7%; together about 4.5% of free
  vCPU-s and 1.7% of GiB-s. Registry: 0.74 GB here + 0.31 GB there = 1.05 GB against 0.5 GB free, about 0.55 GB billed (about $0.06 a month at the unverified
  $0.10 per GB). Data bucket 0.136 GB in Jakarta (billed, cents). The cost table itself is only in the console (Billing, Reports, group by SKU): not read yet.

- 2026-11-05: Gemini rewrite: a server error (503) is retried once at once, then Gemini is skipped for 30 s (was 120 s for every failure; a 429 or timeout keeps 120 s). Reason: the checks showed fast 503s on about half of calls, and the next call usually worked, so the long cooldown threw away working calls. Unit tests cover both. Not deployed yet; re-measure the share of searches with a rewrite after the deploy.

- 2026-11-05: Deployed the Gemini retry (revision api-00004-225, image b787bc9). check_live.py 0 failed; live.mjs passes on desktop and phone. Measured 16 live searches 7 s apart: 11 got a rewrite (before: 2 of 3 on a smaller sample). The 5 misses were consecutive (a Gemini outage window of about 35 s), then it recovered after the 30 s cooldown, as designed. Small sample; recheck with the logs later.

- 2026-11-05: Billing report read (console, Billing > Reports by SKU, month to date, whole billing account): total Rp569 against the Rp20,000 budget. Rp563 of it is Cloud Storage Class A operations (11,197), which are not from this project: its own storage requests were about 140 Class A and 900 in total over 3 days (Cloud Monitoring), so they probably come from the Jabodetabek project's jobs on the shared account (inferred, not checked there). Cloud Run CPU/memory fully offset by the free tier. Artifact Registry storage 0.04 GiB-month, Rp0 so far; image 1.05 GB vs 0.5 GB free, so about $0.06 at month end (estimate). Cloud Scheduler shows 4 jobs, Rp0 so far; the free tier is 3 per account as far as I recall, so the fourth may bill about $0.10/month (unverified); keep-warm stays. Expected month total for this project under about Rp2,500. Recheck around the 1st.

- 2026-11-05: Cold-start speed-up (code done, not deployed). Cloud Run log of a start: 52 s from the bucket mount to the embedding model load (Python imports, catalog, BM25 tokenizing and indexing), then 14 s to read the 126 MB embedding cache and match 75k rows. Laptop split: imports 5.8 s, BM25 tokenize+index 3.5 s, model 2.8 s, embeddings parquet+dict 0.6 s, so the Cloud Run 14 s is mostly the bucket read of the parquet. Change: `src.retrieval.save_index` writes a BM25 index (bm25s save, loaded with mmap) and the vectors as .npy into data/processed/serving, with a fingerprint of the catalog text that the loader checks (a stale index fails at start); `scripts/refresh.sh` runs it, `publish_data.sh` uploads it. Checks: 88 of 88 golden questions return the same top 10 as before; local start 8 s; the guard test fails when the fingerprint is weakened. Python imports (about 6 s on the laptop, more on Cloud Run) are untouched. Expected gain on Cloud Run unmeasured: deploy, restart, read the log.

- 2026-11-05: Deployed the saved indexes (publish_data.sh, then revision api-00005-s9x, image from the last commit). check_live.py 0 failed. Start measured from the Cloud Run log, mount to "Application startup complete": 42 s (was 67 s on api-00004-225): imports/catalog/BM25 until the model load 38 s (was 52 s), model load to startup 5 s (was 14 s). Remaining cost is mostly Python imports and the model. The old embeddings parquet stays in the bucket, unused by the API.

- 2026-11-05: Deleted the unused embeddings parquet (126 MB) from the bucket after the saved-index deploy; the local copy stays (the eval and save_index use it). The API reads only catalog.parquet and processed/serving/.

- 2026-11-07: Dalam Angka recheck in headless Chrome (tests/e2e/links.mjs, a national and a Jabar statistics-table/3 link from the catalog): both still show "Gagal Memuat Tabel (Error Unknown)" after the page has drawn, so BPS has not fixed them; the page keeps hiding "Buka di BPS" for these results. usage.py: month to date 1,132 requests, 3.6% of free vCPU-s, 2.3% of GiB-s, 0 5xx; Class A 504 of 5,000 free (so the Rp563 Class A cost seen on 11-05 was not this project). The registry held 3 images (2.22 GB, each deploy adds one); deleted the two old ones, kept the running image 85dadd4 (739 MB, rollback now means a rebuild). Rule for next time: prune old images after each deploy (deploy-ops). The console billing report was not rechecked: the CLI cannot read cost, recheck around the 1st.

- 2026-11-07: scripts/deploy_api.sh now prunes the registry after a deploy: it refuses unless the service runs the new image, then deletes every other image (each deploy left a 0.74 GB image; 0.5 GB is free). Checked the selection against the live listing (keeps the current tag, selects the image when the current tag is a different one); the delete itself runs at the next real deploy.

- 2026-11-07: Removed the footer line "Pertanyaan dan penilaian ... dicatat tanpa identitas" from web/index.html at the owner request (local e2e passes; not deployed to Netlify yet). The API still logs search questions and Ya/Tidak feedback (no IP) to Cloud Run logs; the page no longer says so.

- 2026-11-07: Owner report: "tambang ilegal kalimantan timur" showed 5 results with only the first valid, and the static table "Data Kasus Ilegal ..." had a messy header. (1) Results: the API now shows only hits scoring at least 70% of the best one (`close_matches`, `MIN_SCORE_SHARE`). Chosen on the 88 golden questions (top 5 of the production pipeline; 440 results, 126 labelled right): at 0.7 Recall@5 stays 0.977, the average drops from 5.0 to 4.4 results, 5 questions show a single result; at 0.8 recall fell to 0.966 and 12 questions show one, so 0.7. Caveat: the golden labels list only the right sources found by pooled judging, so some results counted as "not right" are fine, and the cut could not be checked on real traffic. Absolute signals did not work: the e5 cosine of right and wrong results overlaps (0.88-0.93 vs 0.87-0.91), BM25 share lost more recall (0.955 at 0.6). The example now returns 2 results (ratios 1.00, 0.93, then 0.58); the Garut and Riau questions still return 5. (2) Static-table headers: rows above the header that repeat one long text over several columns ("Tabel | Judul | Judul | Judul", the English title, the column group) are dropped, so table 6400:319 shows its real column names (Kehutanan/ Logging, ...) instead of the title repeated in every column and the group name as a data row. Tests added for both; each fails when its code is broken. Not deployed.

- 2026-11-07: Deployed the results cutoff (0.7), the static-table header fix and the footer line removal: API revision api-00006-h4f (image 88b4745; the new deploy script pruned the old image, one image left), site on Netlify. check_live.py 0 failed, live.mjs passes desktop and phone, table 6400:319 now has columns Kehutanan/ Logging ... . The live example "tambang ilegal kalimantan timur" returns 4 results, not the 2 I measured by hand: the live Gemini rewrite was "tambang ilegal pertambangan" (without "tanpa izin"), which gives ratios 1.00, 0.95, 0.76, 0.75, then 0.61 and below, so two weak tables (Produksi Batubara, Indeks Kemahalan Konstruksi) sit just above 0.7. Ratio cut is rank-based and moves with the rewrite. Option: 0.8 (golden Recall@5 0.966, 12 of 88 questions show one result). Left at 0.7 pending the owner.

- 2026-11-07: Scarce-data test of the 0.7 cutoff: 25 questions with thin or no BPS coverage (bitcoin price, nasi goreng recipe, pondok pesantren Banten, kelapa sawit Kalbar, mobil listrik, tiktok, narkoba, bunuh diri, gempa NTB, ...), real Gemini rewrite, local pipeline. Findings: (1) when BPS has nothing, the top result is itself unrelated and the other four score 0.87-1.0 of it, so a share-of-best cutoff cannot say "nothing matches"; it only trims tails (kept all 5 for bitcoin, nasi goreng, pondok pesantren; cut gempa NTB to 4 and banjir Kalsel to 4, narkoba kept all 5). (2) Second signal tried: share of the question words (minus region words and generic words like jumlah/menurut) that the top result contains. On the 88 golden questions the right top-1 has at least 0.4 (median 0.83), so a floor of 0.3 flags none of them; on the scarce set it flags bitcoin 0.0, pondok pesantren 0.0, gempa bumi NTB 0.0, nasi goreng 0.2, but misses the partial cases (sawit 0.375, mobil listrik 0.4, tiktok 0.6, kecelakaan 0.67, which show a related but wrong table). Not built: it would need a "tidak ada yang cocok" message on the page, the owner decides.

- 2026-11-07: Built the no-match signal (not deployed). `src/retrieval/coverage.py`: share of the question topic words (minus region and generic words) found in the top result; below 0.3 the API sets `no_match: true` (results still returned, also logged in the search event). The page then says "Sepertinya BPS belum punya data yang pas untuk ini..." and shows the nearest results behind a "Lihat hasil terdekat" button. Local app check: bitcoin and pondok pesantren Banten flagged; inflasi riau and sawit Kalbar not (sawit shows padi tables, a partial miss, known). Tests: unit (5, the floor between 0.25 and 0.33 checked by boundary cases) and the browser suite (a "nihil" case); each fails when its code is broken. The golden set has no false flags at 0.3 (lowest right top-1 coverage 0.4).

- 2026-11-07: Deployed the no-match signal: API revision api-00007-kkc (image fdfe39a, old image pruned by the script), site on Netlify. First check_live.py run after the deploy had 3 failures (two press-release link checks and the forged X-Forwarded-For limit) while the new revision was cold-starting and a second copy of the checks ran at the same time; rerun alone: 0 failed. Live: "harga bitcoin" -> no_match true; "tambang ilegal kalimantan timur" -> no_match false, 4 results; live.mjs passes desktop and phone. Lesson: run the post-deploy checks one at a time, after the first search has answered (the cold start takes about 40 s).

- 2026-11-07: Owner decision: keep the results cutoff at 0.7 and the no-match floor at 0.3 and wait for real questions before changing either. The notes' Next list now says what to read from the logs then.

- 2026-11-07: Showcase updated and pushed (commit 2896876, exported from private 0d331a0): results cutoff, no-match signal, saved indexes, static-table header fix, prune-on-deploy, footer change. History scanned before the push (author and committer are the noreply address only, no .env value, no personal email or key patterns); 39 tests pass from the exported tree.

- 2026-11-07: LinkedIn post v4 and carousel v3 (9 pages, PDF rebuilt) drafted, not posted. Owner changes: "bukan ditulis AI" removed (post: "Angkanya langsung dari API BPS."; page 4 caption likewise); new page 5 "Bedanya sama pencarian biasa.": word-only matching vs word-and-meaning matching, with the checked example "jumlah penganggur" (word match returns rainfall tables, meaning match returns Tingkat Pengangguran Terbuka) and one line on the AI rewrite ("sembako" -> "harga eceran bahan pokok"). The claim covers our own method only; the BPS search API result (199 of 210 full-sentence queries empty) was left out by the owner. Owner rule: any method may go in the carousel if it is easy to understand and takes at most one page. The owner posts it; record the final text here afterwards.

- 2026-11-07: Post v5 and carousel v4. Owner caught a wrong word: "penganggur" is not Indonesian, so the earlier example ("jumlah penganggur" finds rainfall tables by word match) was an artifact of the typo; with the right word ("jumlah pengangguran") word matching alone already finds the unemployment tables. New example, tested on the catalog (national, no region): "bayi yang meninggal" - BM25 alone returns disaster-victim and AIDS tables (they contain "meninggal"), meaning matching and the hybrid return Angka Kematian Bayi (AKB), and the AI rewrite gives "angka kematian bayi". Owner asked to name the methods: the post now says BM25 for keyword matching, semantic search for meaning and AI to translate the question into BPS terms (987 characters); carousel page 5 heads are "Cuma kata kunci (BM25)" and "Kata dan arti (semantic)". Lesson for social-posting: an example used in a post must be run again with the exact words shown, spelled correctly.

- 2026-11-07: Post v6 and carousel v5: the example is now "turis asing yang datang" (owner asked for another sample than "bayi yang meninggal"). Tested on the catalog, national: BM25 alone returns "Rata-rata Harga Valuta Asing" tables (they contain "asing"); meaning matching returns "Jumlah Kedatangan Wisatawan Mancanegara ke Indonesia"; the full system returns the Wisatawan Mancanegara tables, and the real Gemini rewrite of the question is "wisatawan mancanegara", so the AI line on page 5 uses "turis asing" -> "wisatawan mancanegara" (a verified rewrite output, not an example from the prompt). Post 1,000 characters.

- 2026-11-07: Owner rewrote the post (kept as docs/linkedin/post-owner-draft.md) and asked to enhance it; post-draft.md is the light edit of that text (post v7). Changes: full stops and commas fixed ("back and forth."), "semisal mau cari data" -> "buat nyari", "74k+ metadata data" -> "74 ribu lebih tabel, publikasi, dan berita resmi" (the catalog is 74,945 sources), "jadi cepat" dropped (speed was never measured), one sentence added on what comes out ("langsung keluar tabelnya, angkanya dari API BPS"), "pdf" -> "PDF", passive "menggunakan" -> "pakai", single blank lines. Voice, order and the example are the owner's. The Garut number and the publication limit stay out, as in the owner version.

- 2026-11-07: FINAL LinkedIn post text (the owner wrote and posts it; saved as docs/linkedin/post.md, never to be rewritten by Claude). Voice notes from the owner edits: more English technical terms than the drafts ("rewrite ulang", "hybrid retrieval", "semantically", "Feel free to explore"), "pake", the idea told as "Dari sini muncul ide", no Garut number and no limits line, links last with the codebase on its own line, a request to name the methods (BM25, semantic search, AI rewrite) with one example. One factual point flagged to the owner: the final text says the AI rewrites the question "jika terjadi ambigu", but the API rewrites every search when Gemini is available (and skips it when Gemini is busy), not only ambiguous ones. The carousel (9 pages, docs/linkedin/cari-data-bps-carousel.pdf) is the companion; its page 5 says "AI nerjemahin pertanyaan ke istilah BPS dulu", which matches the code.

- 2026-11-07: The LinkedIn post (docs/linkedin/post.md) and the carousel are live. Baseline before any traffic from the post: Cloud Run request counts and search events up to this time are the owner and Claude tests only.
- 2026-11-14 (showcase export, owner's go): re-exported to `bps-data-finder-showcase` and pushed (841d634): adds `.pre-commit-config.yaml`, `.githooks/pre-commit`, `.github/dependabot.yml`, the ruff lint fixes and formatting; leak scan clean, tests pass from the exported copy, added files only those three, none deleted; read back: public, contributors only rlukafiardi, noreply author, licence MIT.
- 2026-11-16: Checkpoint after the LinkedIn post (post text already final, see 2026-11-07). Findings, all read-only:
  - Real traffic: 391 `search` events since 11-04 (Cloud Run logs, query text only). 113 of the 124 on 11-07 fall 08:00-11:00 Jakarta (owner tests); only 12 events 11-08 to 11-14 (4, 3, 2, 1, 1, 1 a day), so the post drove almost no traffic. Of those 12: rewrite used 11, `no_match` fired once (gibberish "GH pVhS siBae", correct). Too few to judge the 0.7 cutoff or the 0.3 floor; the 11-07 decision to wait stands. Recheck at about 100 unique questions or about a month. About 9 look like genuine searches ("desa wisata jogja", "pdrb buru", "inflasi oktober 2026", "kedalaman air kota bogor", "tingkat pengangguran jawa tengah"); not yet golden-set rows (they need pooled judging).
  - Dalam Angka page still fails on bps.go.id (Chrome, Jawa Barat link: "Gagal Memuat Tabel ... Error Unknown"); glosarium endpoint still HTTP 500 "This service is currently unavailable". Both BPS-side; kab/kota link format still unverified.
  - Same outage on the values side: SIMDASI service 25 (`/api/interoperabilitas/datasource/simdasi/id/25/...`) returns a one-element list holding an HTML page titled "SIMDASI - Error" for every table probed (Kab Buru 8104 for 2015, 2020, 2024 and 2025; Jawa Barat 3200; Kota Bekasi 3273 at the newest year). Bug on our side: `simdasi_table` (`src/values/tables.py`, `d = d["data"][1]`) assumes a dict, so it raises TypeError and the API answers 500 instead of the 502 "BPS belum menjawab" the page handles (the one 5xx this week: 2026-11-14 19:20 UTC, `/api/value` for the Kab Buru PDRB table, right after the "pdrb buru" search). Not fixed or deployed yet. Fix would be: if the response is not a dict with `data`, raise `BpsError`; add a test with that HTML-in-a-list shape.
  - 429s: 103 in November, all `/api/search` and `/api/value` on 11-04, 11-05 and 11-07 (the rate-limit tests and owner testing); none since the post.
  - Billing (1-15 Nov, shared billing account, console summary pasted by the owner): Rp1,529 in total (about US$0.10), forecast Rp1,257 for November. Cloud Storage Rp1,243, of which Rp1,021 is tagged to the Jabodetabek project, so the BPS bucket is about Rp220 (my subtraction, not a console figure); Artifact Registry Rp248 (BPS image 0.74 GB vs 0.5 GB free; shared with the other project is unverified); Cloud Run Rp37 (internet egress). `scripts/usage.py` on 11-15: Cloud Run requests 3,850 MTD (0.4% of free), vCPU-s 1.4%, GiB-s 1.0%; bucket Class A 1,837 and Class B 6,463 operations (the free 5,000 / 50,000 apply to US regions only, the bucket is in Jakarta, so these are billed). The "293,863%" is growth from an October base of about Rp0.5, not a cost problem.
  - Owner decision: the BPS-application decision (d) is dropped from the Next list.
- 2026-11-16: Fixed and deployed the SIMDASI outage bug (owner's go). `src/values/bps.py` `get()` raises `BpsError("HTML error page")` when a 200 response is a list holding a string (SIMDASI's HTML error page) and does not cache it (the cache TTL is 24 h, so a cached page would have outlived the outage); test `test_bps_html_error_page_is_an_error_and_not_cached` (fails without the fix). `app/main.py`: a `BpsError` on a Dalam Angka (simdasi) table answers 502 "Tabel Dalam Angka BPS sedang bermasalah. Coba lagi nanti." (owner's wording); other types keep "BPS belum menjawab. Coba lagi nanti.".
- 2026-11-16: Deployed commit 001fcb2 (owner's go): API revision api-00008-55j, old image fdfe39a pruned by the script (one image left). Site not redeployed (no web change). `check_live.py`: 0 failed. Live call for the Kab Buru Dalam Angka table: HTTP 502 `{"detail":"Tabel Dalam Angka BPS sedang bermasalah. Coba lagi nanti."}` (before: 500). `tests/e2e/live.mjs` FAILS on desktop and phone for a reason outside the deploy: its query's top result is a Dalam Angka table, BPS's SIMDASI service is still down, so the panel shows that new message and the script treats an error panel as a failure. Rerun it after BPS recovers; if the outage lasts, the script could open a dynamic table instead (not changed).
- 2026-11-16: Went public with this repo instead of keeping a separate showcase (owner's call: no data-rights reason for two repos; no BPS data is in git, only `.gitkeep` in `data/`). Steps: history scan (gitleaks 0 leaks over 99 commits, authors noreply only, the 'IOH' and phone-number hits were base64 and lockfile hashes); the only finding was the personal email in `gcloud.sh` (60 commits and HEAD). `gcloud.sh` now reads it from `.personal_account` (ignored; it refuses to run when the file is missing, since an empty account would otherwise match an empty setting). History rewritten with git-filter-repo (replace text) in a fresh clone, 100 commits, HEAD tree identical, gitleaks 0 leaks, email in 0 blobs; backup mirror kept in the session scratchpad only. Force-pushed to the then private origin, working copy reset to it, repo made public (`gh repo edit ... --visibility public`). Showcase repo: README now points here, then archived (public, read-only), so the link in the LinkedIn post still works. The log, the notes and the LinkedIn drafts (`docs/linkedin/`) are public by the owner's decision.
- 2026-11-16: Removed `scripts/export_showcase.py` and `showcase/README.md` (obsolete: the repo itself is public). Earlier log entries that mention the export keep their wording.
- 2026-11-16: Billing 11-01..15 read (console, whole account): Rp1,529, forecast Rp1,257 for November. Cloud Storage Rp1,243 (Class A Rp1,177; Jabodetabek project Rp1,021 in us-central1, so the 5,000 free Class A a month is already used there; this project's share about Rp220, inferred as the remainder). Artifact Registry Rp248 (asia-southeast2), Cloud Run intercontinental egress Rp37. Asked whether to move the Jakarta data bucket (0.136 GB) to a US region: no, the free tier is per billing account and already spent, and Cloud Run stays in Jakarta so each cold start would read across regions (unmeasured cost and time). Fixed the stale `us-central1` comment in `scripts/usage.py`. Lever left: Jabodetabek's Class A operation count; image prune after the 11-21 run.
- 2026-11-16 (cloud leftover audit, read-only, then cleanup on the owner's go): deleted the 7 inactive Cloud Run revisions `api-00001` to `00007` (`api-00008-55j` active, 100% traffic). Rest clean: one image (`api:001fcb2`, 705 MB registry size), secrets `bps-api-key` and `gemini-api-key` one enabled version each, `api-keep-warm` Scheduler enabled, data bucket 140 MB, one 121 KB build source archive. Image size, measured locally (not rebuilt): `multilingual-e5-small` `model.safetensors` is 449 MB (fp32; about 96M of its 118M parameters are the 250k-word embedding table), torch (CPU build, installed 613 MB on the Mac) is the other big part; the Dockerfile already installs the CPU torch and fails on any NVIDIA package. Options, none done: (a) fp16 weights, about 225 MB less, needs the golden-set check; (b) ONNX int8 plus onnxruntime in place of torch, the largest cut, a real change (Opus + plan); (c) model on the mounted bucket instead of the image, slower cold start. Value is small: the 0.5 GB Artifact Registry free tier is per billing account and the three projects add up to about 1.6 GB (bps 705 MB, idx-sharia-lq45 563 MB, jabodetabek about 0.3 GB), so slimming bps alone does not get under it; at the list price of about USD 0.10 per GB-month (unverified, from memory) the saving is under USD 0.05 a month. Decision: leave the image as is; revisit only if cold starts or deploy time matter.
- 2026-11-22 (recheck of open items 1 and 2, read-only on the live service): BPS is still down. `node tests/e2e/live.mjs` passes (desktop and phone, 87 numbers, no CSP violation, no third-party request). Glosarium endpoint: HTTP 500 "This service is currently unavailable" (one call). National Dalam Angka link in headless Chrome: page loads, shows "Gagal Memuat ... Error Unknown", no table title. The Jabar and Kota Bandung links did not show their title either (page text not read for the error). `built_link` builds no kab/kota links, so the kab/kota format stays unverified (the token form on `bandungkota.bps.go.id` loaded but showed no title). Cloud Run `search` events 11-04..11-22: 467 events, 94 unique questions; since the floor (11-07) 159 events, 64 unique, 42 with a rewrite (66%), `no_match` on 7 unique (bitcoin, jembatan, one nonsense string, four bare numbers; all fair) and 5.0% of events. The count is inflated by the owner's own tests (272x "inflasi riau", 44x "jumlah penduduk miskin kabupaten garut"); the logs do not say who asked, so "genuine" is a guess. Rerun of 12 likely-genuine questions (from 11-17, not in the golden set, not the known tests; rewrite from Gemini, hybrid+region) at both cutoffs: all five hits survive at 0.7 and at 0.8 for every question (scores are packed between 0.81 and 1.00), so the cutoff changed nothing on them and neither value is validated or refuted. Unjudged misses by my reading (not pooled, owner has not judged): "jumlah penduduk grobogan 2025" returns only national tables (the same question without the year returns Grobogan tables), "hs code timah" returns price indices, not a trade-by-HS table, "ipm raja ampat" returns Papua Barat tables, "minyak 2025" mostly export tables. "jembatan" had `no_match` true live (no rewrite then) but false with a rewrite ("panjang jembatan..."). Golden set untouched.
- 2026-11-22 (judged by Claude on the owner's request, not by the owner): pooled the top 10 of hybrid+region and rewrite+hybrid+region for the 12 likely-genuine logged questions and judged them under the project rule (asked statistic at asked breakdown). 8 labelled and appended to `evals/golden_set.csv` with `source=claude-logged` (96 rows now; eval and `history.csv` not rerun): rank of the first right hit with rewrite+hybrid+region: pdb 1, tingkat pengangguran 1, tingkat pengangguran jawa barat 1, jumlah penduduk indonesia per provinsi berdasarkan jenis kelamin 1, jumlah penduduk grobogan 2, ipm raja ampat 2, total penduduk indonesia per provinsi dan per kabupaten/kota 3 (top 2 are "Angka Kelahiran Total" tables: the word "total" misled), jumlah penduduk grobogan 2025 not in the top 10 (a real miss: the two Grobogan tables from domain 3315 cover 2025-2026 but the year pulls national 2025 tables). Correction of the entry above: "ipm raja ampat" is not a miss, Raja Ampat belongs to Papua Barat Daya since 2022 and the right tables (`var:9100:338`, `381`, `382`, the PBD publications) sit in the top 2; the Papua Barat tables ahead of them are the wrong province. Not labelled (4): "hs code timah" (the HS code is a classification, no tin-by-HS table in the catalog; the nearest is the monthly export-by-HS bulletin), "minyak" and "minyak 2025" (one word, intent unknowable), "jembatan" (no national bridge table exists; the catalog has only old Jawa Tengah and Jawa Timur ones). Finding on "jembatan": with a rewrite ("panjang jembatan menurut jenis permukaan") the floor does not fire and the page shows road-length tables, because the rewrite adds words ("panjang", "menurut", "jenis", "permukaan") that the road tables share; without a rewrite it did fire. Not fixed; candidate: compute `no_match` on the question's own words, or ignore the generic words. The 0.7 and 0.8 cutoffs are still undecided (no hit was ever trimmed).
- 2026-11-22 (eval on the 96-row golden set, rewrite+hybrid+region, cached rewrites): R@5 0.969, MRR 0.811 (88 rows on 11-04: 0.977 / 0.824). The 8 `claude-logged` rows: R@5 0.875, MRR 0.667 (the one miss is "jumlah penduduk grobogan 2025"); the other sources are unchanged. Other misses as before: "garis kemiskinan provinsi" (rank 8), "harga sembako di pematangsiantar" (rank 7). Claude-written labels, so this is not a measure on the owner's own questions.
- 2026-11-22 (`no_match` on the question's own words: measured, not built; the plan's stop rule applied): measured on the top hit of the 96 golden questions (must not fire) and 7 logged `no_match` questions (must fire), cached rewrites, `MIN_COVERAGE` 0.3. A = today (question + rewrite + region): 0 of 96 golden fire, 5 of 7 logged fire (misses: "jembatan", and "5,66 juta" whose rewrite echoes it, so its coverage is 1.0). B = question words only: 5 golden false positives (English questions and paraphrases: "life expectancy by province", "rice yield per hectare south sumatra", "harga sembako di pematangsiantar", "jumlah SD dan murid kota bandung", "berapa persen penduduk jambi yang punya BPJS"), 6 of 7 logged fire. C = B, but a question word the rewrite replaced counts as covered when at least half of the replacement words are in the hit: 1 golden false positive ("jumlah SD dan murid kota bandung": "murid" is spelled "peserta didik" in the title), 6 of 7 logged fire ("jembatan" now fires). Decision: no change. A one-word question about a synonym ("murid" vs "peserta didik") and "jembatan" vs a road table look the same to a word-overlap test (the rewrite words that remain are in the hit in both), so a fix needs meaning, not words, and a floor that fires on a real question is worse than a missed "no data" message. Code, tests and live behaviour unchanged. Options if it matters later: an embedding-similarity floor between the question and the top hit (needs its own calibration on the 96 rows), or only show a softer "check that this is the right table" note when the rewrite changed the topic noun. Throwaway script not kept; the numbers above are the record.
- 2026-11-22 (grobogan-with-year miss: cause, fix, not deployed): cause measured on "jumlah penduduk grobogan 2025": the year token makes the base hybrid score favour national tables that spell "2025" in the title (base ranks 1-3, final 0.0264 after the 0.7 national weight), while the two Grobogan Dalam Angka tables (domain 3315, years only in the `years` field, covering 2025-2026) sit at base rank 67 and 117 (final 0.0139 and 0.0105, final ranks 28 and 50); the period boost is equal for both (both agree with 2025), so the region weights cannot recover it. Without the year they are at base rank 7 and 11. Tried on the 96-row golden set with cached rewrites (R@5 / MRR; today 0.969 / 0.811): (1) drop the year from the text the base retriever sees, keeping the period factor: 0.958 / 0.813, fixes grobogan but loses recall on "BRS DKI jakarta januari 2025" (5 -> 10) and "laporan inflasi sumsel 2025" (3 -> 8), rejected; (2) search with and without the year and keep each table's better score: 0.979 / 0.830, ranks that changed: "TPT per provinsi 2025" 4 -> 2, "TPT kota bandung 2025" 4 -> 1, grobogan not found -> 1, "kemiskinan kabupaten di bengkulu 2021" 2 -> 3, nothing else moved. Built (2) in `src/retrieval/region_rank.py` (`without_years` in `period.py`; only when the question names a year and has other words left), tests in `tests/test_region_rank.py`; `pytest` 44 passed, ruff clean, `run_eval` 0.979 / 0.830 (history row 2026-11-22). Caveats: the grobogan row was labelled after the miss was seen, so its gain is in-sample; the two TPT gains are independent rows that show the same mechanism. Cost: a question with a year runs the base search twice, 66 ms against 25 ms (local, warm). Not deployed: needs the owner's go, then `scripts/check_live.py` and `node tests/e2e/live.mjs`. Not committed.
- 2026-11-22 (deployed, owner's go "go all"): committed 63a21e9 (noreply identity, hooks passed) and ran `scripts/deploy_api.sh`: Cloud Run revision `api-00009-cbp` serves 100% of traffic, image `api:63a21e9`, old image `api:001fcb2` pruned by the script (one image left). `scripts/check_live.py <api> <site>`: 0 failed. `node tests/e2e/live.mjs`: desktop and phone ok. Live "jumlah penduduk grobogan 2025": the two Grobogan Dalam Angka tables are now results 1 and 2 (before: national tables only). Not pushed to GitHub (public repo: needs the owner's go); site not redeployed (no web change). Billing: the new image replaces the old one, so the registry size is unchanged; the console recheck stays on the board.

- 2026-12-01 (recheck of open items 1 and 3, read-only): BPS is still down. Dalam Angka links from the catalog (national `www.bps.go.id` and Jawa Barat `jabar.bps.go.id`, `tests/e2e/links.mjs`, headless Chrome): both load the page shell and show "Gagal Memuat Tabel (Error Unknown)", neither shows its title (screenshot read for the national link only). Glosarium endpoint not retried: the call sourced `.env` and was denied; it needs the project code path or the owner's own curl. Kab/kota link format still unverified. `scripts/usage.py` 12-01: registry 1 image, 0.74 GB (free 0.5); Cloud Run 0.5% of free requests, 1.2% vCPU-s, 0 5xx and 429; bucket Class A 37 of 5,000.
- 2026-12-01 (November billing, whole billing account, console CSV `My Billing Account 1_Reports, 2026-11-01 — 2026-11-30.csv` from the owner): total Rp4,661 (about USD 0.28 at an assumed Rp16,500) against the Rp20,000 budget; the 11-16 forecast was Rp1,257. Lines: Cloud Storage regional Class A 27,745 ops Rp2,068; Artifact Registry 1.33 GiB-month Rp1,506 (Rp248 for 11-01..15, so about Rp1,258 in the second half, cause not shown by the CSV; guess: extra images across the three projects before pruning, unmeasured); Cloud Scheduler 108 jobs Rp880 (Rp0 in the 11-15 summary; earlier guess that the 4th job over the free 3 bills is unverified, 108 is more than one job explains); Cloud Run intercontinental egress Rp89; Jakarta bucket storage 0.17 GiB-month Rp72; other lines Rp46. Cloud Run CPU and memory (Rp15,619) are cancelled by "Other savings". The CSV has no project column, so this project's share is unknown except the Jakarta bucket (Rp72) and its 0.74 GB image of the 1.33 GiB registry average. Next: list Scheduler jobs and registry images per project (bps via `./gcloud.sh`; the other two with their own `CLOUDSDK_CONFIG`).

- 2026-12-01 (bps side of the November bill, read-only via `./gcloud.sh`): Cloud Scheduler has 1 job, `api-keep-warm` (every 5 min, enabled, last attempt 12-01 03:40 UTC). Artifact Registry repo `api` holds 1 image, `api:63a21e9` (created 11-22), 704.9 MB (0.66 GiB), unchanged since the 11-22 deploy pruned the old one. So bps is about half of the 1.33 GiB-month registry average on the bill and cannot explain the second-half rise (Rp248 for 11-01..15 to Rp1,506 for the month); by sizes the rest (about 0.67 GiB) is idx-sharia-lq45 (v3 to v8 images in November) and jabodetabek: inferred, those projects not checked. The 108 Scheduler jobs (Rp880) on the bill are the whole account; bps has 1, and whether the free tier of 3 jobs applies is unverified. Next: list jobs and images in idx-sharia-lq45 and jabodetabek-house-price (each with its own `CLOUDSDK_CONFIG`).

- 2026-12-01 (idx and jabodetabek side of the November bill, read-only via each project's `./gcloud.sh`; idx has no default project set, so `--project idx-sharia-lq45`): Cloud Scheduler: idx `weekly-report` (Sat 09:00), jabodetabek `weekly-pipeline` (Mon 02:00) and `monthly-pipeline` (1st 04:00), bps `api-keep-warm`: 4 jobs in the account. Cloud Run jobs: idx `weekly`; jabodetabek `weekly`, `monthly` and service `api`. Artifact Registry (repo sizes from the API): idx `jobs` 475.4 MiB (0.46 GiB; images `weekly` v7 11-19, v8 11-21, v9 11-29, sharing layers), jabodetabek `api` 297.4 MiB (0.29 GiB; 1 image `latest`, 11-16), bps 704.9 MB (0.66 GiB). Sum now about 1.41 GiB, which matches the 1.33 GiB-month average on the bill, so the registry rise is all three projects: bps about half, idx a third, jabodetabek a fifth, and not an extra hidden image. Over the 0.5 free: about 0.9 GiB; Rp1,506 / 1.33 GiB-month is about Rp1,130 per GiB-month. Scheduler: 4 jobs vs the free 3 is the likely reason it bills, but the 108 units on the bill (4 jobs x 30 days = 120 job-days) are not verified against the pricing page. Pruning idx v7 and v8 (after the 12-05 run) saves little since the layers are shared; the bps image is the largest piece. Not checked: Cloud Build source archives and the other buckets.
- 2026-12-07 (cutoff and floor judged on logged questions; decision: keep 0.7 and 0.3): since 11-07, 258 `search` events, 84 unique, 61 rewritten, 10 unique `no_match`; live 0.7 returned fewer than 5 results on 10 unique questions. 18 new questions since 11-22; of their 3 `no_match`, "naruto" and "ghpvh" are right, "infrastruktur papua" debatable. Local rerun of the 18: 0.8 drops 9 more results across 6 questions, mostly weak, a few relevant (Claude's reading, not pooled). Only 4 of 18 local lists matched live (cause unverified, Gemini rewrite differences suspected), so the evidence for the cutoff is thin. Weak spot: a bare place name ("depok", "papua", "bandar lampung") returns unrelated tables with no warning. Cloud Logging keeps 30 days, so counts are a rolling window; events saved to `data/logs/search_events_2026-11-07_2026-12-07.jsonl` (gitignored). The 8 `claude-logged` golden rows are still unconfirmed.
- 2026-12-07: the owner kept all 8 `claude-logged` golden rows (row "total penduduk ... per provinsi dan per kabupaten/kota" is lenient: tables covering one of the two levels count).
- 2026-12-08 (BPS outage recheck, read-only): Dalam Angka links still fail (national shows "Gagal Memuat Tabel (Error Unknown)" in the screenshot; Jawa Barat does not show its title, screenshot not read); glosarium endpoint HTTP 500 (one call through `src/values/bps.get`); kab/kota link format still untested. `node tests/e2e/live.mjs` passes on desktop and phone (87 numbers), so repointing it at a dynamic table is not needed. Next look about 2026-12-22.
- 2026-12-21 (Dalam Angka recheck, read-only; owner's rule: if still failed, drop it): `tests/e2e/links.mjs` on the first catalog Dalam Angka link of domain 0000 (`www.bps.go.id`) and 3200 (`jabar.bps.go.id`): both load the page shell, both screenshots show "Gagal Memuat Tabel (Error: Error Unknown)", no table title. Glosarium endpoint not retried this time (last: HTTP 500 on 12-08). Decision: the retry item is dropped from the board; no further rechecks scheduled. Unchanged: the 502 "Tabel Dalam Angka BPS sedang bermasalah" message, idea (10) glosarium stays blocked, kab/kota link format unverified.
