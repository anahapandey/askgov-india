"""Gazette of India: robots.txt, home page links and forms (read with the crawler's own certificate repair)."""
import sys, re, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crawl_sites as C
s = C.Site({"id": "egazette", "url": "https://egazette.gov.in/"})
for u in ["https://egazette.gov.in/robots.txt", "https://egazette.gov.in/"]:
    try:
        f, ct, b = s.fetch(u)
        print("==", u, "->", f, ct, len(b), "\n".join(s.log))
        t = b.decode("utf-8", "replace")
        if "robots" in u:
            print(t[:800])
        else:
            for m in re.finditer(r'<a [^>]*href="([^"]+)"[^>]*>(.*?)</a>', t, re.S | re.I):
                print("  A", m.group(1)[:100], "|", re.sub(r"<[^>]+>|\s+", " ", m.group(2)).strip()[:60])
            print("  forms:", re.findall(r'<form[^>]*>', t)[:3])
            print("  inputs:", [x[:80] for x in re.findall(r'<(?:input|select)[^>]*name="([^"]+)"', t)][:40])
    except Exception as e:
        print("==", u, "ERR", e, s.log)
