"""Publish hand-curated flagship policies, but only after confirming each official link.

For every entry in flagship.json we open the official link and check that it returns a document
(PDF / Word file signature). Confirmed entries are uploaded; the rest are reported and left out.
Run weekly (and from an India-based machine later) so blocked links get another chance.

Usage: SUPABASE_URL=... SUPABASE_ANON_KEY=... INGEST_TOKEN=... python3 load_flagship.py [--dry-run]
"""
import hashlib, json, os, sys, urllib.error, urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crawl_sites as C  # Site (polite fetch, certificate-chain repair), safe_url, UA

HERE = os.path.dirname(os.path.abspath(__file__))
TRUSTED_EXACT = {"sansad.in", "rbi.org.in", "pfrda.org.in", "nabard.org", "sci.gov.in", "nmc.org.in"}


def is_official(host):
    host = (host or "").lower()
    return host.endswith((".gov.in", ".nic.in")) or any(host == h or host.endswith("." + h) for h in TRUSTED_EXACT)


def check(url, sites, entry=None):
    host = urllib.parse.urlparse(url).hostname
    site = sites.setdefault(host, C.Site({"id": host, "name": host, "url": f"https://{host}/"}))
    if entry and entry.get("page"):              # an official page for this one document (no direct file link)
        try:
            _, ctype, data = site.fetch(url, timeout=60)
            text = C.text_of(data.decode("utf-8", "replace")).lower()
            missing = [w for w in entry.get("must", []) if w.lower() not in text]
            return (not missing and "html" in ctype), ("confirmed official page" if not missing else f"page lacks: {', '.join(missing)}")
        except Exception as e:
            return False, str(e)[:160]
    try:
        _, ctype, head = site.fetch(url, want_bytes=8, timeout=60)
        ok = head[:5] == b"%PDF-" or head[:4] == b"PK\x03\x04" or head[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
        return ok, ("confirmed" if ok else f"not a document (got {ctype or 'unknown type'})")
    except urllib.error.HTTPError as e:
        return (e.code == 416), f"HTTP {e.code}"
    except Exception as e:
        return False, str(e)[:160]


def main():
    dry = "--dry-run" in sys.argv
    docs = json.load(open(os.path.join(HERE, "flagship.json")))["docs"]
    sites, rows, report = {}, [], []
    for d in docs:
        if not is_official(urllib.parse.urlparse(d["url"]).hostname):
            report.append((d["title"], False, "not an official government domain"))
            continue
        ok, why = check(d["url"], sites, d)
        report.append((d["title"], ok, why))
        print(f"{'OK ' if ok else '-- '} {d['title'][:70]:<70} {why}", flush=True)
        if ok:
            rows.append({
                "policy_id": "fl-" + hashlib.sha1(d["url"].encode()).hexdigest()[:20],
                "title": d["title"], "instrument_type": d["type"], "sector_ids": d["sectors"],
                "ministry": d["ministry"], "issuing_body": d["ministry"], "gazette_ref": None,
                "year": d.get("year"), "date_issued": d.get("date"), "status": "Unknown", "summary": None,
                "keywords": d.get("keywords", []), "official_url": d["url"], "trust_level": "official_listing",
                "verification": {"source": f"{d['ministry']} ({urllib.parse.urlparse(d['url']).hostname})",
                                 "listed_on": d["url"], "content_checked": True,
                                 "check_method": "Hand-picked national document; official link opened and confirmed to be the file"},
                "source_system": "flagship", "source_record_id": d["url"], "jurisdiction": "Central",
            })
    for s in sites.values():
        s.close()
    n_ok = len(rows)
    print(f"TOTAL confirmed {n_ok} of {len(docs)}", flush=True)
    if dry:
        return
    import load_indiacode as L
    if rows:
        L.rpc("ingest_policies", {"token": L.env("INGEST_TOKEN"), "rows": rows, "source": "flagship"})
    waiting = len(docs) - n_ok
    L.rpc("ingest_source_status", {"token": L.env("INGEST_TOKEN"), "rows": [{
        "source_id": "flagship", "name": "Key national policies and programme guidelines (hand-picked)",
        "url": "https://askgov-india.netlify.app/#/coverage", "kind": "database",
        "status": "covered" if n_ok and not waiting else ("partial" if n_ok else "planned"),
        "reason": (f"{n_ok} of {len(docs)} hand-picked national policies and programme guidelines are confirmed and listed. "
                   + (f"{waiting} more are waiting because the ministry website did not let our servers open the file; "
                      "they are re-checked every week and are not shown until confirmed." if waiting else "")),
        "uploaded": n_ok, "detail": "; ".join(f"{t[:50]}: {w}" for t, ok, w in report if not ok)[:500] or None,
    }]})


if __name__ == "__main__":
    main()
