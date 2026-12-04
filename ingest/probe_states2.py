"""Read-only: state government department sites not yet crawled. Can our honest crawler read them, and which of their
pages list policies, Acts, rules or guidelines? Prints candidate listing pages for each site."""
import re, ssl, time, html, urllib.request, urllib.parse
UA = "Mozilla/5.0 (compatible; AskGovIndiaBot/1.0; public-interest policy index)"
URLS = ["https://goir.ap.gov.in/",
        "https://appcb.ap.gov.in/",
        "https://it.ap.gov.in/",
        "https://goir.telangana.gov.in/",
        "https://invest.telangana.gov.in/",
        "https://it.telangana.gov.in/",
        "https://tgpcb.cgg.gov.in/",
        "https://www.telangana.gov.in/",
        "https://gr.maharashtra.gov.in/",
        "https://www.maharashtra.gov.in/",
        "https://www.mpcb.gov.in/",
        "https://maitri.maharashtra.gov.in/",
        "https://di.maharashtra.gov.in/",
        "https://kerala.gov.in/",
        "https://industry.kerala.gov.in/",
        "https://keralapcb.nic.in/",
        "https://finance.kerala.gov.in/",
        "https://startupmission.kerala.gov.in/",
        "https://kspcb.karnataka.gov.in/",
        "https://dpar.karnataka.gov.in/",
        "https://finance.karnataka.gov.in/",
        "https://www.wbpcb.gov.in/",
        "https://itewb.gov.in/",
        "https://finance.wb.gov.in/",
        "https://ppcb.punjab.gov.in/",
        "https://finance.punjab.gov.in/",
        "https://dgrpg.punjab.gov.in/",
        "https://hspcb.gov.in/",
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
    for i in range(2):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=25, context=ctx) as r:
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
            if i == 1:
                print(f"--  {u:40} {type(e).__name__}: {str(e)[:80]}", flush=True)
            else:
                time.sleep(4)
