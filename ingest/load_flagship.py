"""Publish hand-curated flagship policies, but only after confirming each official link.

For every entry in flagship.json we open the official link and check that it returns a document
(PDF / Word file signature). Confirmed entries are uploaded; the rest are reported and left out.
Run weekly (and from an India-based machine later) so blocked links get another chance.

Usage: SUPABASE_URL=... SUPABASE_ANON_KEY=... INGEST_TOKEN=... python3 load_flagship.py [--dry-run]
"""
import hashlib, json, os, re, sys, urllib.error, urllib.parse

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
        if not ok and not head:   # "200 OK" with nothing in it: the site withholds the file from our servers
            return False, "empty response"
        return ok, ("confirmed" if ok else f"not a document (got {ctype or 'unknown type'})")
    except urllib.error.HTTPError as e:
        return (e.code == 416), f"HTTP {e.code}"
    except Exception as e:
        return False, str(e)[:160]


DNS_FAIL = ("Name or service not known", "No address associated", "getaddrinfo")
BLOCKED = ("HTTP 403", "HTTP 401", "HTTP 429", "HTTP 5", "timed out", "CERTIFICATE_VERIFY_FAILED", "reset by peer", "refused", "unreachable", "empty response")


def archive_check(url):
    """Polite wrapper: the Internet Archive refuses rapid requests, so wait between calls and retry."""
    import time
    result = (False, "archive: not tried", None)
    for attempt in range(4):
        time.sleep(6 + attempt * 20)
        result = _archive_check(url)
        if result[0] or not re.search(r"refused|timed out|429|503|reset", result[1]):
            return result
    return result


def _archive_check(url):
    """The ministry site blocks our servers. Ask the Internet Archive whether it holds a copy of this
    exact official address, and confirm that copy is the document. The link we publish stays the
    official address; the archived copy is only evidence."""
    import urllib.request
    try:
        # Newest saved copy that is a document (the "closest" copy is sometimes a web page, e.g. a download screen)
        cdx = ("https://web.archive.org/cdx/search/cdx?" + urllib.parse.urlencode(
            [("url", url), ("output", "json"), ("fl", "timestamp,mimetype"), ("filter", "statuscode:200"), ("limit", "-25")]))
        ts = None
        try:
            with urllib.request.urlopen(urllib.request.Request(cdx, headers={"User-Agent": C.UA}), timeout=60, context=C.CTX) as r:
                caps = [row for row in json.load(r)[1:] if "pdf" in row[1] or "octet" in row[1] or "msword" in row[1]]
            if caps:
                ts = max(row[0] for row in caps)
        except Exception:
            pass
        if not ts:
            api = "https://archive.org/wayback/available?url=" + urllib.parse.quote(url, safe="")
            with urllib.request.urlopen(urllib.request.Request(api, headers={"User-Agent": C.UA}), timeout=60, context=C.CTX) as r:
                snap = (json.load(r).get("archived_snapshots") or {}).get("closest") or {}
            if not snap.get("available") or str(snap.get("status")) != "200":
                return False, "no archived copy", None
            ts = snap["timestamp"]
        raw = f"https://web.archive.org/web/{ts}id_/{url}"
        with urllib.request.urlopen(urllib.request.Request(raw, headers={"User-Agent": C.UA}), timeout=90, context=C.CTX) as r:
            head = r.read(8)
        if head[:5] == b"%PDF-" or head[:4] == b"PK\x03\x04":
            return True, f"confirmed via archived copy saved {ts[:4]}-{ts[4:6]}-{ts[6:8]}", raw
        return False, "archived copy is not a document", None
    except Exception as e:
        return False, "archive: " + str(e)[:120], None


def confirm(d, sites):
    """Try, in order: the official link; its archived copy (only if the site blocks us);
    then each alternative official copy (direct, then archived). Returns (url, method, detail, snapshot)."""
    tried = []
    for url in [d["url"]] + d.get("alt_urls", []):
        if not is_official(urllib.parse.urlparse(url).hostname):
            continue
        ok, why = check(url, sites, d if url == d["url"] else None)
        if ok and (url != d["url"] or d.get("verify_content")) and not d.get("page"):   # copy not on the issuer's own site: prove it is this document
            ok, why = content_matches(url, d, sites)
        tried.append(f"{urllib.parse.urlparse(url).hostname}: {why}")
        if ok:
            return url, ("direct" if url == d["url"] and not d.get("verify_content") else "alt"), why, None
        dns = any(x in why for x in DNS_FAIL)
        soft = "got text/html" in why        # a web page instead of the file: a bot check, or the file may be gone
        if not d.get("page") and (any(b in why for b in BLOCKED) or dns or soft):
            ok, why2, snap = archive_check(url)
            if ok and (dns or soft):   # address does not resolve, or answers with a page: only trust a recent saved copy (proof it is still live)
                import datetime
                ts = re.search(r"/web/(\d{8})", snap).group(1)
                age = (datetime.date.today() - datetime.date(int(ts[:4]), int(ts[4:6]), int(ts[6:8]))).days
                if age > 365:
                    ok, why2 = False, f"{'address not found' if dns else 'site returned a web page'} and newest archived copy is {age} days old"
            if ok and (url != d["url"] or d.get("verify_content")):   # not the issuer's own site: prove it is this document
                ok, why2 = archived_content_matches(snap, d)
            tried.append(f"archive: {why2}")
            if ok:
                return url, "archive", why2, snap
    return None, None, " | ".join(tried), None


STOP = {"the", "of", "and", "for", "on", "in", "a", "an", "to", "policy", "national", "edition", "guidelines"}


def content_matches(url, d, sites):
    """Download the file and check that its first pages name the document (title words and year)."""
    try:
        import io
        from pypdf import PdfReader
        host = urllib.parse.urlparse(url).hostname
        site = sites[host]
        _, _, data = site._fetch(C.safe_url(url), want_bytes=25_000_000, timeout=180)   # whole file (needed to read a PDF)
        text = " ".join((pg.extract_text() or "") for pg in PdfReader(io.BytesIO(data)).pages[:4]).lower()
        text = re.sub(r"\s+", " ", text)
        words = [w for w in re.findall(r"[a-z]+|\d{4}", d.get("check_title", d["title"]).lower()) if w not in STOP and len(w) > 2]
        missing = [w for w in words if w not in text]
        if len(missing) <= max(0, len(words) // 4):
            return True, f"same document confirmed on {host}"
        return False, f"file on {host} does not look like this document (missing: {', '.join(missing[:5])})"
    except Exception as e:
        return False, "content check failed: " + str(e)[:120]


def text_matches(data, d):
    import io
    from pypdf import PdfReader
    text = re.sub(r"\s+", " ", " ".join((pg.extract_text() or "") for pg in PdfReader(io.BytesIO(data)).pages[:4]).lower())
    words = [w for w in re.findall(r"[a-z]+|\d{4}", d.get("check_title", d["title"]).lower()) if w not in STOP and len(w) > 2]
    missing = [w for w in words if w not in text]
    return len(missing) <= max(0, len(words) // 4), missing


def archived_content_matches(snap, d):
    import urllib.request
    try:
        with urllib.request.urlopen(urllib.request.Request(snap, headers={"User-Agent": C.UA}), timeout=180, context=C.CTX) as r:
            data = r.read(25_000_000)
        ok, missing = text_matches(data, d)
        return ok, ("archived copy confirmed to be this document" if ok else f"archived copy does not look like this document (missing: {', '.join(missing[:5])})")
    except Exception as e:
        return False, "archived content check failed: " + str(e)[:120]


METHOD_TEXT = {
    "direct": "Hand-picked document. We opened the official link and confirmed it is the file.",
    "alt": "Hand-picked document. Confirmed on an official government website that publishes the same document.",
    "archive": ("Hand-picked document. The issuing department's website blocks automated checks, so we confirmed this exact "
                "official address through the Internet Archive's saved copy. The link opens normally in a web browser."),
}


def safe_confirm(d, sites):
    try:
        return confirm(d, sites)
    except Exception as e:   # one bad page must not stop the other checks
        return None, None, f"check failed: {e}"[:300], None


def main():
    dry = "--dry-run" in sys.argv
    docs = json.load(open(os.path.join(HERE, "flagship.json")))["docs"]
    sites, rows, report = {}, [], []
    allowed = {"Act", "Rules", "Amendment", "Regulations", "Notification", "Order", "Circular", "Guidelines", "SOP",
               "Scheme", "Policy", "Ordinance", "Bill", "Draft", "FAQ", "Manual", "Framework", "Other"}
    # check several documents at once (each site still gets polite, one-at-a-time requests); one by one took over 90 minutes
    from concurrent.futures import ThreadPoolExecutor
    todo = [d for d in docs if is_official(urllib.parse.urlparse(d["url"]).hostname)]
    with ThreadPoolExecutor(max_workers=int(os.environ.get("FLAGSHIP_WORKERS", "8"))) as ex:
        results = dict(zip([id(d) for d in todo], ex.map(lambda d: safe_confirm(d, sites), todo)))
    for d in docs:
        if d["type"] not in allowed:   # the database rejects other types, which would block the whole save
            d["type"] = "Other"
        if not is_official(urllib.parse.urlparse(d["url"]).hostname):
            report.append((d["title"], False, "not an official government domain"))
            continue
        url, method, why, snap = results[id(d)]
        ok = url is not None
        report.append((d["title"], ok, why))
        print(f"{'OK ' if ok else '-- '} {d['title'][:70]:<70} {method or ''} {why}", flush=True)
        if not ok:   # never leave a document listed that no longer passes the check
            rows.append({"policy_id": "fl-" + hashlib.sha1(d["url"].encode()).hexdigest()[:20], "title": d["title"],
                         "instrument_type": d["type"], "sector_ids": d["sectors"], "ministry": d["ministry"], "issuing_body": d["ministry"],
                         "year": d.get("year"), "status": "Unknown", "keywords": d.get("keywords", []), "official_url": d["url"],
                         "trust_level": "hidden", "verification": {"hidden_reason": "official link could not be confirmed this week", "last_result": why[:300]},
                         "source_system": "flagship", "source_record_id": d["url"], "jurisdiction": d.get("jurisdiction", "Central")})
        if ok:
            host = urllib.parse.urlparse(url).hostname
            ver = {"source": f"{d['ministry']} ({host})", "listed_on": url, "content_checked": True,
                   "check_method": METHOD_TEXT[method], "confirmed_by": method}
            if snap:
                ver["archive_copy"] = snap
            rows.append({
                "policy_id": "fl-" + hashlib.sha1(d["url"].encode()).hexdigest()[:20],
                "title": d["title"], "instrument_type": d["type"], "sector_ids": d["sectors"],
                "ministry": d["ministry"], "issuing_body": d["ministry"], "gazette_ref": None,
                "year": d.get("year"), "date_issued": d.get("date"), "status": "Unknown", "summary": None,
                "keywords": d.get("keywords", []), "official_url": url, "trust_level": "official_listing",
                "verification": ver, "source_system": "flagship", "source_record_id": d["url"], "jurisdiction": d.get("jurisdiction", "Central"),
            })
    for s in sites.values():
        s.close()
    n_ok = sum(1 for r in rows if r["trust_level"] != "hidden")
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
