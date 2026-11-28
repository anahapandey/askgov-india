"""Diagnose WHY sites refuse us: is it our crawler's name, or where our servers are?
Same request with (a) our honest bot name and (b) a plain tool default name. Diagnosis only."""
import ssl, urllib.request, urllib.error
CTX = ssl.create_default_context()
SITES = ["https://pib.gov.in/allRel.aspx", "https://agriwelfare.gov.in/", "https://labour.gov.in/", "https://mohfw.gov.in/",
         "https://www.education.gov.in/", "https://www.meity.gov.in/", "https://www.mha.gov.in/", "https://dpiit.gov.in/",
         "https://tourism.gov.in/", "https://www.dgft.gov.in/"]
AGENTS = {"our bot name": "Mozilla/5.0 (compatible; AskGovIndiaBot/1.0; public-interest policy index)",
          "plain tool default": None,
          "new honest name": "AskGovIndia/1.0 (+https://askgov-india.netlify.app/#/about; public-interest policy index)"}
for u in SITES:
    out = []
    for label, ua in AGENTS.items():
        h = {"User-Agent": ua} if ua else {}
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=h), timeout=40, context=CTX) as r:
                out.append(f"{label}: {r.status}")
        except urllib.error.HTTPError as e:
            out.append(f"{label}: {e.code}")
        except Exception as e:
            out.append(f"{label}: {type(e).__name__}")
    print(f"{u:40} | " + " | ".join(out), flush=True)
