"""Make the text inside published documents searchable.

For each listed document (hand-picked national documents first, then crawled policies, Acts and rules)
this downloads the confirmed file, extracts its text page by page, and stores it in policy_sections as
page-range sections ("pp. 3-4"). The site's search already looks inside policy_sections, so matches
inside a document then show up with the pages that mention the search words.

Polite and honest: same AskGovIndiaBot user agent and per-site delay as the crawler, robots.txt
respected, one file at a time. Scanned PDFs (no text layer) are skipped. Never fails the whole run
because of one bad file.

Usage: python3 -I ingest/extract_text.py [--source flagship|crawler] [--types Policy,Act,Rules]
                                          [--limit 200] [--max-pages 25] [--minutes 40] [--dry-run]
"""
import io, json, os, re, sys, time, urllib.parse, urllib.request, ssl

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crawl_sites as C          # Site (honest UA, delay, robots), safe_url
import load_indiacode as L       # env(), rpc()

CHUNK_CHARS = 2500        # about two pages of a typical policy
BODY_CAP = 8000           # longest stored chunk
MIN_TEXT = 300            # less than this in the pages read: a scanned PDF without a text layer
SKIP_FILE = os.environ.get("EXTRACT_SKIP_FILE", "")   # remembered between runs (GitHub Actions cache)
RETRY_FAILED_DAYS = 14    # failed downloads are tried again after this; scanned PDFs wait for OCR


def load_skip():
    try:
        with open(SKIP_FILE) as f:
            skip = json.load(f)
    except Exception:
        return {}
    cutoff = time.time() - RETRY_FAILED_DAYS * 86400
    return {k: v for k, v in skip.items() if v.get("why") == "scanned" or v.get("at", 0) > cutoff}


def save_skip(skip):
    if SKIP_FILE:
        with open(SKIP_FILE, "w") as f:
            json.dump(skip, f)


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def rest(path):
    """Read from the public API (same read access as the website)."""
    url = L.env("SUPABASE_URL").rstrip("/") + "/rest/v1/" + path
    key = L.env("SUPABASE_ANON_KEY")
    req = urllib.request.Request(url, headers={"apikey": key, "Authorization": f"Bearer {key}"})
    ctx = ssl.create_default_context(cafile=os.environ.get("CA_BUNDLE") or None)
    with urllib.request.urlopen(req, timeout=120, context=ctx) as r:
        return json.loads(r.read())


def already_done():
    done, offset = set(), 0
    while True:
        rows = rest(f"policy_sections?section_id=like.pt-*&sort_order=eq.0&select=policy_id&order=section_id&limit=1000&offset={offset}")
        done.update(r["policy_id"] for r in rows)
        if len(rows) < 1000:
            return done
        offset += 1000


def targets(source, types, limit, done):
    q = (f"policies?source_system=eq.{source}&trust_level=neq.hidden"
         "&select=policy_id,title,official_url,jurisdiction,instrument_type,verification")
    if types:
        q += "&instrument_type=in.(" + ",".join(types) + ")"
    out, offset = [], 0
    while len(out) < limit:
        rows = rest(q + f"&order=year.desc.nullslast&limit=500&offset={offset}")
        out += [r for r in rows if r["policy_id"] not in done and r.get("official_url")]
        if len(rows) < 500:
            break
        offset += 500
    return out[:limit]


def page_texts(data, max_pages):
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(data))
    pages = []
    for i, pg in enumerate(reader.pages[:max_pages]):
        try:
            t = pg.extract_text() or ""
        except Exception:
            t = ""
        t = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f￾￿]", " ", t)   # control characters the database rejects
        t = re.sub(r"[\ud800-\udfff]", "", t)                                   # broken surrogate pairs
        t = re.sub(r"[ \t ]+", " ", t)
        t = re.sub(r"\s*\n\s*", "\n", t).strip()
        pages.append(t)
    return pages


def chunks(pages):
    """Group pages into ~2-page chunks: (first_page, last_page, text)."""
    out, start, buf = [], None, []
    for i, t in enumerate(pages, 1):
        if not t:
            continue
        if start is None:
            start = i
        buf.append(t)
        if sum(len(b) for b in buf) >= CHUNK_CHARS:
            out.append((start, i, "\n".join(buf)[:BODY_CAP]))
            start, buf = None, []
    if buf:
        out.append((start, len(pages), "\n".join(buf)[:BODY_CAP]))
    return out


def fetch(sites, p):
    """The confirmed file: the official link, or the Internet Archive copy it was confirmed through."""
    url = (p.get("verification") or {}).get("archive_copy") or p["official_url"]
    host = urllib.parse.urlparse(url).hostname
    if host not in sites:
        s = C.Site({"id": host, "name": host, "url": f"https://{host}/"})
        if "archive.org" not in host:
            s.load_robots()
        sites[host] = s
    s = sites[host]
    if not s.allowed(url):
        raise RuntimeError("robots.txt disallows")
    _, ctype, data = s._fetch(C.safe_url(url), want_bytes=25_000_000, timeout=180)
    if data[:5] != b"%PDF-":
        raise RuntimeError(f"not a PDF ({ctype or 'unknown type'})")
    return data


class DatabaseFull(Exception):
    pass


def main():
    source = arg("--source", "flagship")
    types = [t for t in (arg("--types", "") or "").split(",") if t]
    limit = int(arg("--limit", "200"))
    max_pages = int(arg("--max-pages", "60" if source == "flagship" else "25"))
    deadline = time.time() + 60 * float(arg("--minutes", "40"))
    dry = "--dry-run" in sys.argv

    done = already_done()
    skip = load_skip()
    todo = targets(source, types, limit, done | set(skip))
    print(f"{len(done)} documents already searchable; {len(skip)} skipped (scanned or recently failed); "
          f"{len(todo)} to do from {source} {types or ''}", flush=True)
    sites, stats = {}, {"indexed": 0, "scanned": 0, "failed": 0, "sections": 0}
    for p in todo:
        if time.time() > deadline:
            print("time budget reached; the rest will be done next run", flush=True)
            break
        try:
            pages = page_texts(fetch(sites, p), max_pages)
            if sum(len(t) for t in pages) < MIN_TEXT:
                stats["scanned"] += 1
                skip[p["policy_id"]] = {"why": "scanned", "at": time.time()}
                print(f"   scanned (no text layer): {p['title'][:70]}", flush=True)
                continue
            rows = []
            for n, (a, b, text) in enumerate(chunks(pages)):
                rows.append({
                    "section_id": f"pt-{p['policy_id']}-{n}",
                    "policy_id": p["policy_id"],
                    "section_number": f"p. {a}" if a == b else f"pp. {a}–{b}",
                    "heading": None,
                    "body": text,
                    "sort_order": n,
                    "jurisdiction": p.get("jurisdiction") or "Central",
                    "official_url": p["official_url"].split("#")[0] + f"#page={a}",
                    "source_record_id": p["official_url"],
                })
            if not dry:
                try:
                    for i in range(0, len(rows), 40):
                        res = L.rpc("ingest_sections", {"token": L.env("INGEST_TOKEN"), "rows": rows[i:i + 40]}) or {}
                        if res.get("refused_db_full"):
                            raise DatabaseFull()
                except SystemExit as e:      # the database refused this document's text: skip it, keep going
                    if "unauthorized" in str(e) or "INGEST_TOKEN" in str(e):
                        raise
                    raise RuntimeError("database refused the text: " + str(e)[-160:])
            stats["indexed"] += 1
            stats["sections"] += len(rows)
            print(f"OK {len(pages):>3} pages {len(rows):>3} sections  {p['title'][:70]}", flush=True)
        except DatabaseFull:
            print("database is near the free 500 MB limit; stopping (nothing more will be added until space is freed)", flush=True)
            break
        except Exception as e:
            stats["failed"] += 1
            if "unauthorized" not in str(e):
                skip[p["policy_id"]] = {"why": "failed", "at": time.time()}
            print(f"-- {p['title'][:70]}: {str(e)[:120]}", flush=True)
    for s in sites.values():
        s.close()
    if not dry:
        save_skip(skip)
    print("TOTAL " + " ".join(f"{k}={v}" for k, v in stats.items()), flush=True)


if __name__ == "__main__":
    main()
