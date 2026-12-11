"""Time Internet Archive lookups for blocked ministry home pages: index query vs. reading the copy."""
import json, time, urllib.request, urllib.parse, ssl
UA = "Mozilla/5.0 (compatible; AskGovIndiaBot/1.0; public-interest policy index)"
CTX = ssl.create_default_context()
def get(u, t=120):
    t0 = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=t, context=CTX) as r:
            b = r.read(3_000_000); return f"{r.status} {len(b)}B {time.time()-t0:.1f}s final={r.geturl()[:110]}", b
    except Exception as e:
        return f"ERR {str(e)[:120]} {time.time()-t0:.1f}s", b""
for u in ["https://dgft.gov.in/", "https://agriwelfare.gov.in/", "https://www.civilaviation.gov.in/", "https://mohfw.gov.in/", "https://www.mea.gov.in/", "https://dahd.gov.in/"]:
    print("==", u, flush=True)
    q = "https://web.archive.org/cdx/search/cdx?" + urllib.parse.urlencode({"url": u, "from": "2025", "fl": "timestamp,statuscode,length", "output": "json", "limit": "-5"})
    s, b = get(q); print("  cdx:", s); 
    try: rows = json.loads(b or b"[]")[1:]; print("  last:", rows)
    except Exception as e: rows = []; print("  cdx parse", e)
    good = [r for r in rows if r[1] == "200"]
    if good:
        s, b = get(f"https://web.archive.org/web/{good[-1][0]}id_/{u}"); print("  exact:", s, "links", b.count(b"<a "))
    s, b = get(f"https://web.archive.org/web/2026id_/{u}"); print("  year:", s)
    time.sleep(5)
