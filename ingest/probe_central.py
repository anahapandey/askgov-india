"""Read-only: central ministries and bodies not yet crawled. Can our honest crawler read them, and which of their
pages list policies, Acts, rules or guidelines? Prints candidate listing pages for each site."""
import re, ssl, time, html, urllib.request, urllib.parse
UA = "Mozilla/5.0 (compatible; AskGovIndiaBot/1.0; public-interest policy index)"
URLS = ["https://www.mod.gov.in/", "https://indianrailways.gov.in/", "https://www.isro.gov.in/", "https://dae.gov.in/",
        "https://moes.gov.in/", "https://mospi.gov.in/", "https://www.niti.gov.in/", "https://dpe.gov.in/", "https://dipam.gov.in/",
        "https://cvc.gov.in/", "https://cea.nic.in/", "https://www.pngrb.gov.in/", "https://aera.gov.in/", "https://doj.gov.in/",
        "https://darpg.gov.in/", "https://mdoner.gov.in/", "https://dhr.gov.in/", "https://dsel.education.gov.in/",
        "https://www.education.gov.in/", "https://mopa.gov.in/", "https://www.inspace.gov.in/", "https://dopt.gov.in/",
        "https://www.dot.gov.in/", "https://www.indiapost.gov.in/", "https://dor.gov.in/", "https://ncw.nic.in/",
        "https://www.nhrc.nic.in/", "https://www.cercind.gov.in/", "https://www.mha.gov.in/", "https://dahd.gov.in/"]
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
