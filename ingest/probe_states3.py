"""Read-only: state government department sites not yet crawled. Can our honest crawler read them, and which of their
pages list policies, Acts, rules or guidelines? Prints candidate listing pages for each site."""
import re, ssl, time, html, urllib.request, urllib.parse
UA = "Mozilla/5.0 (compatible; AskGovIndiaBot/1.0; public-interest policy index)"
URLS = ["https://hspcb.gov.in/",
        "https://finhry.gov.in/",
        "https://bspcb.bihar.gov.in/",
        "https://industries.bihar.gov.in/",
        "https://jkspcb.nic.in/",
        "https://jkgad.nic.in/",
        "https://industries.cg.gov.in/",
        "https://cgstate.gov.in/",
        "https://enviscecb.org/",
        "https://jspcb.nic.in/",
        "https://finance.assam.gov.in/",
        "https://chandigarh.gov.in/",
        "https://ddd.gov.in/"]
KEY = re.compile(r"polic|acts?\b|rules|guideline|notification|circular|order|regulation|legislation|document|publication|framework", re.I)
ctx = ssl.create_default_context()
for u in URLS:
    for i in range(1):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=12, context=ctx) as r:
                b = r.read(2_000_000).decode("utf-8", "replace")
                final = r.geturl()
            links = {}
            for href, text in re.findall(r'<a[^>]+href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', b, re.S | re.I):
                text = html.unescape(re.sub(r"<[^>]+>|\s+", " ", text)).strip()
                if text and len(text) < 60 and KEY.search(text) and not re.search(r"\.(pdf|jpe?g|png)$", href, re.I):
                    links.setdefault(urllib.parse.urljoin(final, href), text)
            print(f"OK  {u} -> {final}  links={b.count('<a ')}", flush=True)
            for h, t in list(links.items())[:14]:
                print(f"      {t[:40]:40} {h}", flush=True)
            break
        except Exception as e:
            if i == 0:
                print(f"--  {u:40} {type(e).__name__}: {str(e)[:80]}", flush=True)
            else:
                time.sleep(4)
