"""Check which state policy sources our (honest, unchanged) crawler can read. Read-only check."""
import re, ssl, urllib.request, urllib.error, html
UA = "Mozilla/5.0 (compatible; AskGovIndiaBot/1.0; public-interest policy index)"
CTX = ssl.create_default_context()
URLS = ["https://www.investindia.gov.in/state-policies", "https://www.investindia.gov.in/state-policy",
        "https://www.investindia.gov.in/policies", "https://static.investindia.gov.in/",
        "https://industry.maharashtra.gov.in/", "https://maitri.maharashtra.gov.in/", "https://ic.gujarat.gov.in/",
        "https://kum.karnataka.gov.in/", "https://www.tn.gov.in/", "https://industries.telangana.gov.in/",
        "https://industry.kerala.gov.in/", "https://invest.up.gov.in/", "https://industries.rajasthan.gov.in/",
        "https://invest.mp.gov.in/", "https://pbindustries.gov.in/", "https://haryanaindustries.gov.in/",
        "https://state.bihar.gov.in/industries/", "https://apindustries.gov.in/", "https://transport.delhi.gov.in/",
        "https://investodisha.gov.in/", "https://wb.gov.in/", "https://itbt.karnataka.gov.in/", "https://doitc.rajasthan.gov.in/"]
for u in URLS:
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=40, context=CTX) as r:
            body = r.read(1_500_000).decode("utf-8", "replace")
            t = re.search(r"<title[^>]*>(.*?)</title>", body, re.S | re.I)
            pdfs = len(re.findall(r"\.pdf", body, re.I)); pol = len(re.findall(r"polic", body, re.I))
            print(f"OK  {u:52} {r.status} links={body.count('<a ')} pdf={pdfs} 'polic'={pol} title={html.unescape(t.group(1)).strip()[:60] if t else ''}", flush=True)
    except urllib.error.HTTPError as e:
        print(f"--  {u:52} HTTP {e.code}", flush=True)
    except Exception as e:
        print(f"--  {u:52} {type(e).__name__}: {str(e)[:60]}", flush=True)
