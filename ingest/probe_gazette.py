"""Can GitHub's servers reach the official Gazette of India and other national publishing portals?"""
import time, urllib.request, ssl
UA = "Mozilla/5.0 (compatible; AskGovIndiaBot/1.0; public-interest policy index)"
CTX = ssl.create_default_context()
for u in ["https://egazette.gov.in/", "https://egazette.gov.in/robots.txt", "https://egazette.gov.in/(S(x))/default.aspx",
          "https://www.egazette.nic.in/", "https://indiacode.nic.in/", "https://pib.gov.in/", "https://www.india.gov.in/",
          "https://cdnbbsr.s3waas.gov.in/", "https://static.mygov.in/", "https://doc.ilo.org/"[:0] or "https://www.mygov.in/"]:
    t0 = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=40, context=CTX) as r:
            b = r.read(400000); print(f"{u}: {r.status} {len(b)}B {time.time()-t0:.1f}s final={r.geturl()[:90]} links={b.count(b'<a ')}")
            if u.endswith("robots.txt"): print(b[:600].decode("utf-8", "replace"))
    except Exception as e:
        print(f"{u}: ERR {str(e)[:120]} {time.time()-t0:.1f}s")
