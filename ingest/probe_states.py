"""Check which state policy sources our (honest, unchanged) crawler can read. Read-only check."""
import re, ssl, urllib.request, urllib.error, html
UA = "Mozilla/5.0 (compatible; AskGovIndiaBot/1.0; public-interest policy index)"
CTX = ssl.create_default_context()
URLS = ["https://www.tn.gov.in/", "https://industries.tn.gov.in/", "https://www.tn.gov.in/documents/dept/15",
        "https://kum.karnataka.gov.in/", "https://itbtst.karnataka.gov.in/", "https://invest.karnataka.gov.in/", "https://ebiz.karnataka.gov.in/",
        "https://ic.gujarat.gov.in/", "https://gidc.gujarat.gov.in/", "https://dst.gujarat.gov.in/", "https://gujaratindia.gov.in/",
        "https://industries.telangana.gov.in/", "https://it.telangana.gov.in/", "https://invest.telangana.gov.in/",
        "https://apindustries.gov.in/", "https://apedb.ap.gov.in/", "https://goir.ap.gov.in/",
        "https://invest.mp.gov.in/", "https://mpidc.mp.gov.in/", "https://industry.mp.gov.in/",
        "https://pbindustries.gov.in/", "https://investpunjab.gov.in/",
        "https://wbindustries.gov.in/", "https://wb.gov.in/", "https://wbidc.wb.gov.in/",
        "https://industries.assam.gov.in/", "https://jharkhandindustry.gov.in/", "https://industries.cg.gov.in/",
        "https://invest.cg.gov.in/", "https://investuttarakhand.uk.gov.in/", "https://emerginghimachal.hp.gov.in/",
        "https://himachal.nic.in/", "https://jkindustriescommerce.nic.in/", "https://www.goa.gov.in/", "https://goaidc.goa.gov.in/",
        "https://industries.rajasthan.gov.in/", "https://rajasthan.gov.in/", "https://maitri.maharashtra.gov.in/",
        "https://mahait.maharashtra.gov.in/", "https://kerala.gov.in/", "https://kerala.gov.in/policies",
        "https://startupmission.kerala.gov.in/", "https://industries.haryana.gov.in/", "https://investharyana.in/",
        "https://industries.bihar.gov.in/", "https://industries.up.gov.in/", "https://itpolicy.up.gov.in/",
        "https://odishait.gov.in/", "https://industries.odisha.gov.in/", "https://sikkim.gov.in/", "https://tripura.gov.in/",
        "https://meghalaya.gov.in/", "https://industries.meghalaya.gov.in/"]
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
