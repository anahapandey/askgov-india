"""Check which state policy sources our (honest, unchanged) crawler can read. Read-only check."""
import re, ssl, urllib.request, urllib.error, html
UA = "Mozilla/5.0 (compatible; AskGovIndiaBot/1.0; public-interest policy index)"
CTX = ssl.create_default_context()
URLS = ['https://guidance.tn.gov.in/', 'https://www.tn.gov.in/policy_notes', 'https://tnindustries.gov.in/', 'https://sipcot.tn.gov.in/', 'https://kiadb.karnataka.gov.in/', 'https://karnatakaindustry.gov.in/', 'https://investkarnataka.karnataka.gov.in/', 'https://itbt.karnataka.gov.in/', 'https://investinap.ap.gov.in/', 'https://apiic.ap.gov.in/', 'https://industries.ap.gov.in/', 'https://investpunjab.gov.in/', 'https://pbindustries.gov.in/', 'https://wbidc.wb.gov.in/', 'https://wbiic.wb.gov.in/', 'https://silpasathi.wb.gov.in/', 'https://investassam.gov.in/', 'https://industries.assam.gov.in/', 'https://invest.jharkhand.gov.in/', 'https://jharkhandindustry.gov.in/', 'https://investuttarakhand.uk.gov.in/', 'https://doiuk.uk.gov.in/', 'https://invest.mp.gov.in/', 'https://mpidc.mp.gov.in/', 'https://industry.mp.gov.in/', 'https://emerginghimachal.hp.gov.in/', 'https://himachal.nic.in/en-IN/policies.html', 'https://hpsidc.nic.in/', 'https://invest.jk.gov.in/', 'https://industries.jk.gov.in/', 'https://investtripura.gov.in/', 'https://industries.mizoram.gov.in/', 'https://industries.nagaland.gov.in/', 'https://manipur.gov.in/', 'https://industries.sikkim.gov.in/', 'https://investmeghalaya.gov.in/', 'https://industries.arunachal.gov.in/', 'https://investbihar.gov.in/', 'https://state.bihar.gov.in/industries/', 'https://haryanaindustries.gov.in/policies', 'https://dot.kerala.gov.in/', 'https://sports.kerala.gov.in/', 'https://tourism.gov.in/policies']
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
