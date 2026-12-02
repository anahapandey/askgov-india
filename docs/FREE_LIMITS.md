# Running AskGov India on free plans

Everything runs on free tiers. This page lists each limit, where we stand, and what to watch.
Figures were measured on 27 Nov 2026; check each dashboard for current numbers.

## At a glance

| Service | What it does | Free limit | Where we are | Main risk |
|---|---|---|---|---|
| **Supabase** (database + search) | Stores all documents and answers every search | 500 MB database; 5 GB/month data out; pauses after 7 days with no activity | **289 MB** (policies 118 MB, law sections and document text 154 MB) | Database size |
| **Netlify** (website) | Serves the website files | Monthly credit allowance; each deploy uses credits; billing month runs 6th to 5th | One deploy per batch of website changes | Too many deploys |
| **GitHub Actions** (automation) | Weekly India Code update, weekly crawl, daily report sync, daily keep-alive | 2,000 minutes/month on a private repo; **unlimited on a public repo** | Weekly crawl and checks take several hours | Minutes, while the repo is private |

## Supabase: watch the database size

* About **210 MB is left** (December 2026). India Code grows slowly (a few MB a month).
* **Search inside documents** stores PDF text page by page in `policy_sections` (section ids start
  with `pt-`). Hand-picked national documents keep up to 60 pages; crawled documents only their
  first 10 pages (about 50 KB each in the database). All crawled policies, Acts and rules at 10 pages
  is roughly 80 MB more. Full texts of everything would not fit: if that is wanted, build a static
  search index (Pagefind) during the weekly GitHub run and publish it with the site, or use a second
  free database (Turso or Cloudflare D1, 5 GB each).
* **December 2026 clean-up (freed 86 MB):** removed the unused `policies.search` column and its index
  (the live search uses `search_w` and section text; the index had never been used), then compacted
  both tables with `VACUUM FULL`. The migration `remove_unused_policies_search_column` contains the
  exact statements to restore the column if it is ever needed. Run `VACUUM FULL` again after very
  large re-imports; it takes seconds and briefly locks the table.
* **Traffic:** a search sends back about **3 KB** (compressed). A typical visit (home page plus a few
  searches and a document page) is roughly **30–60 KB** of database traffic. The 5 GB monthly
  allowance therefore covers very roughly **80,000–150,000 visits a month**.
* **Pausing:** free projects pause after 7 days with no activity. The daily keep-alive job prevents
  this. If the site ever shows errors for everyone, check that the project is not paused
  (Supabase dashboard → project → Restore).
* **Speed:** the free database has little memory. The first search for new words can take
  6–8 seconds; repeated searches take about a second.

## Netlify: deploys cost credits

* Netlify counts usage in credits. **Each website deploy uses credits**, and so does traffic.
  Most of what we have used so far came from deploys.
* We only deploy when files in `site/` change (the `ignore` rule in `netlify.toml`). Data updates,
  crawls and new documents **never need a deploy**: the site reads them live from the database.
* Good habit: batch website changes into one push.
* The billing month runs from the 6th to the 5th (it is set by when the Netlify team was created).
  Netlify emails at 50% and near 100%. If credits run out, the site may be paused until the next month.
* Free fallbacks if Netlify ever becomes a problem: **Cloudflare Pages** or **GitHub Pages**. The
  site is plain files, so moving takes about 15 minutes.

## GitHub Actions: make the repo public

| Job | When | Roughly how long |
|---|---|---|
| Update data from India Code | Tuesdays | 1–5 hours |
| Crawl ministry websites + check key national policies | Saturdays | 3–6 hours |
| Sync website reports to GitHub issues | Daily | under 1 minute |
| Keep-alive | Daily | under 1 minute |

On a private repo this can approach the 2,000 free minutes a month. **Making the repo public
removes the limit.** The history has been checked and contains no secrets. The one key in
`site/config.js` is a public read-only key that is meant to be visible.

## If traffic grows

1. Watch Supabase → Reports → *Egress* and Netlify → *Usage* weekly after a big share.
2. If Supabase egress nears 5 GB: cache popular searches, or lower the page size from 25 to 20.
3. If the database nears 500 MB: compact with `VACUUM FULL`, lower the page cap for crawled
   documents in `extract-text.yml`, or move document text to a static Pagefind index or a separate free database.
4. If someone offers support, the first paid step that helps most is Supabase Pro (more memory
   means faster searches, 8 GB storage, no pausing).
