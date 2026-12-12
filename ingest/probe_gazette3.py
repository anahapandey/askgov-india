"""Gazette of India: try its pages with long waits, to see whether its listing of published notifications can be read."""
import sys, re, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crawl_sites as C
s = C.Site({"id": "egazette", "url": "https://egazette.gov.in/"})
for u in ["https://egazette.gov.in/", "https://egazette.gov.in/default.aspx", "https://egazette.gov.in/SearchMenu.aspx",
          "https://egazette.gov.in/RecentUploads.aspx", "https://egazette.gov.in/WriteReadData/2024/"]:
    t0 = time.time()
    try:
        f, ct, b = s.fetch(u, timeout=240)
        t = b.decode("utf-8", "replace")
        print("==", u, "->", f, ct, len(b), f"{time.time()-t0:.0f}s")
        print("  title:", re.findall(r"<title>(.*?)</title>", t, re.S)[:1])
        for m in list(re.finditer(r'<a [^>]*href="([^"]+)"[^>]*>(.*?)</a>', t, re.S | re.I))[:60]:
            print("  A", m.group(1)[:110], "|", re.sub(r"<[^>]+>|\s+", " ", m.group(2)).strip()[:70])
        print("  inputs:", re.findall(r'<(?:input|select)[^>]*name="([^"]+)"', t)[:40])
    except Exception as e:
        print("==", u, "ERR", f"{time.time()-t0:.0f}s", e, s.log[-3:])
