"""Read-only: dry-run the real crawler on the Jharkhand portal (no upload) and print candidates,
file checks and the crawl log. Honest UA; always exits 0."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import crawl_sites as c
    src = next(s for s in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "sources.json")))["sources"] if s["id"] == "jh-portal")
    site = c.Site(src); site.load_robots()
    try:
        _, pages, docs, verified = c._crawl(site, src, True)
    finally:
        site.close()
    print("pages", len(pages), "candidates", len(docs), "verified", len(verified))
    for l in site.log[-15:]:
        print("LOG", l[:300])
    for d in list(docs.values())[:12]:
        print("CAND", d["title"][:90], "|", d["url"][:120])
    for d in verified[:12]:
        print("OK  ", d["title"][:90], "|", d["url"][:120])
    for d in list(docs.values())[:3]:
        for u in [d["url"]]:
            try:
                f, ct, head = site.fetch(u, want_bytes=64, timeout=45)
                print("HEAD", u[:100], ct, head[:64])
            except Exception as e:
                print("HEADERR", u[:100], repr(e)[:200])
except Exception:
    import traceback; traceback.print_exc()
