# AskGov India — handoff

Last updated: 2026-12-19.

## Goal and scope
- A free index where anyone can find official Government of India policy: **national and state** policies,
  Acts, rules, regulations, guidelines. Official sources only. Schemes are deferred.
- **No personal names anywhere**: no officers, appointees, awardees, MPs, obituaries, ex-gratia beneficiaries,
  or people named in orders against them.
- Gazette of India is low priority. Existing Gazette policy entries stay; the Gazette workflow stays disabled.
- The site is shared as **Beta, for review**.

## Standing rules
- Never put secrets in chat or in the repo. The ingest token lives in GitHub Secrets only.
- Crawler: honest user agent "AskGovIndiaBot", follow robots.txt, pause between requests,
  never get around a block or login, and never extract API keys.
- Keep everything free: no paid cloud servers or self-hosted runners.
- Use gh REST, not GraphQL. Commit and push code changes; keep Netlify deploys to a minimum.
- Don't make up titles. Validate data before writing.
- Confirm destructive steps, and ask before running bulk SQL.

## Systems
- Site: https://askgov-india.netlify.app (Netlify). Static files in `site/`; Netlify builds when `site/` changes on main.
- Database: Supabase, table `policies`.
  - Hide a row with trust_level='hidden' and verification.hidden_reason.
  - Visible trust levels include official_listing.
  - `policies.parent_policy_id` references policies (indexed). Clear references before deleting rows.
- Crawling runs in GitHub Actions.

## Current state (2026-12-19)
- **Site:** public, Beta. Shows the Beta label, a "not affiliated with the Government of India" notice,
  a `#/privacy` "Privacy and terms" page and a footer link to it.
- **Coverage page:** says what is coming later (schemes, older documents, more state policies) and that the
  Gazette is only partly included.
- **Workflows:** 6 active (Internet Archive copies, sites crawl, extract text, keep database awake, sync reports,
  update data). "Read the Gazette of India" and "Probe a source" are disabled.
- **No-names rule:** `names_person()` in `ingest/crawl_sites.py` and `ingest/crawl_gazette.py`.
  - A title is a candidate if it has an honorific + name (Shri, Sh, Smt, Kumari, Mr, Mrs, Dr, Prof; Ms not
    followed by "No"; Late only before Shri/Smt; Justice only before an initial) or a person-event phrase.
  - It is kept if it is named after a person (temple Acts, universities, sanctuaries, commemorative-coin Rules),
    or if it names a law or institution and has no person context (appointment, nomination, term, director,
    against, in respect of, competent authority, alias, and similar).
- **Cleanup done:** hidden Gazette rows and two sweeps of rows naming people were deleted from the database
  (the second sweep: 409 rows, including COFEPOSA/PITNDPS orders against named people).

## Next steps
1. Version 1 scope:
   - India Code central and state Acts and Rules: done.
   - Major national policies (flagship list): mostly done.
   - State policies from state government websites: partial, since many state sites block servers abroad.
2. Optional: a short method summary for a lawyer's review.
3. Watch the first scheduled crawl runs for new rows that name people, and tune `names_person()` if needed.

## Useful files
- `ingest/crawl_sites.py`: ministry and state website crawler (SKIP_WORDS, NOT_POLICY_HARD, names_person).
- `ingest/load_indiacode.py`, `ingest/sections_indiacode.py`: India Code import.
- `ingest/crawl_gazette.py`: Gazette importer (disabled; ROUTINE/ROUTINE2 filters, names_person).
- `ingest/probe_gazette15.py`: shows how to verify the Gazette TLS chain by adding the Let's Encrypt intermediate.
- `site/app.js`, `site/index.html`, `site/styles.css`: front end.
