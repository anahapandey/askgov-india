# AskGov India

A free, open index of official Government of India policies (Acts, Rules, Regulations,
Notifications, Orders, Circulars, Guidelines), sorted into sectors and linked to the
official government source. Built as a digital public good.

**Not a government website.** Every listing points to the official source; the site is an
index, not legal advice.

## What's here

| Path | What it is |
|---|---|
| `site/` | The website: plain HTML, CSS and JavaScript, no build step. Reads public data from Supabase. |
| `ingest/fetch_indiacode.py` | Downloads central-government listings from India Code's public API. |
| `ingest/classify.py` | Transparent rules that place each document into sectors (by ministry, then title keywords). |
| `ingest/load_indiacode.py` | Converts the listings to portal rows and uploads them through a protected database function. |
| `.github/workflows/update-data.yml` | Refreshes the data automatically twice a week. |
| `.github/workflows/keep-alive.yml` | Daily ping so the free database doesn't pause. |
| `netlify.toml` | Hosting settings and security headers. |

The previous waste-management pilot (React app) is preserved on the `legacy-waste-pilot` branch.

## Trust rules

1. **Government sources only.** Links must be on `.gov.in`, `.nic.in` or a short named list
   (`trusted_domains` table). Anything else is marked *Being verified* and never linked.
2. **The exact document.** A link must open the named document, not an FAQ, press release or homepage.
3. **Visible status.** In force, amended, superseded, repealed, or "not yet confirmed".
4. **Public corrections** through the *Report an issue* form (`issue_reports` table).

Badges: **Verified copy** (official file checked and saved), **Official source** (listed from an
official database such as India Code), **Being verified** (exists, exact official link not yet confirmed).

## Data sources

- India Code (`indiacode.gov.in`, DSpace REST API): central Acts, Rules, Regulations,
  Notifications, Orders, Circulars, Ordinances, Statutes.
- Waste-management pilot: documents researched by hand from MoEFCC, CPCB and state boards.
- Planned: Gazette of India, PIB, myScheme, regulator websites, state legislation.

## Running the data update by hand

```bash
python3 -I ingest/fetch_indiacode.py data/indiacode
```

```bash
SUPABASE_URL=... SUPABASE_ANON_KEY=... INGEST_TOKEN=... python3 -I ingest/load_indiacode.py data/indiacode
```

The GitHub Actions workflow needs three repository secrets: `SUPABASE_URL`, `SUPABASE_ANON_KEY`
and `INGEST_TOKEN` (the token stored in the database's `app_secrets` table).

## Licence

Code: MIT. Index data: CC BY 4.0. The underlying official documents belong to the Government of India.
