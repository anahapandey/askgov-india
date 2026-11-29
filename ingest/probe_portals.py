"""Read-only: can our (honest, unchanged) crawler read main state portals' policy pages? Small list, retries, short timeouts."""
import re, ssl, time, html, urllib.request
UA = "Mozilla/5.0 (compatible; AskGovIndiaBot/1.0; public-interest policy index)"
URLS = ["https://www.jharkhand.gov.in/Home/StatePolicy", "https://www.karnataka.gov.in/", "https://www.punjab.gov.in/",
        "https://haryana.gov.in/", "https://wb.gov.in/", "https://assam.gov.in/", "https://uk.gov.in/", "https://www.ap.gov.in/",
        "https://mp.gov.in/", "https://arunachalpradesh.gov.in/", "https://nagaland.gov.in/", "https://tripura.gov.in/"]
for u in URLS:
    for i in range(2):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=25, context=ssl.create_default_context()) as r:
                b = r.read(1_500_000).decode("utf-8", "replace")
                t = re.search(r"<title[^>]*>(.*?)</title>", b, re.S | re.I)
                print(f"OK  {u:48} {r.status} links={b.count('<a ')} pdf={len(re.findall(r'.pdf', b, re.I))} polic={len(re.findall('polic', b, re.I))} title={html.unescape(t.group(1)).strip()[:50] if t else ''}", flush=True)
            break
        except Exception as e:
            if i == 1: print(f"--  {u:48} {type(e).__name__}: {str(e)[:70]}", flush=True)
            else: time.sleep(5)
