"""Read-only: fetch a few official pages/files and print status plus a short text excerpt, to set content checks."""
import re, ssl, urllib.request
UA = "Mozilla/5.0 (compatible; AskGovIndiaBot/1.0; public-interest policy index)"
URLS = [
    "https://pharma-dept.gov.in/important-document/gazette-notification-regarding-national-policy-research-development-and",
    "https://mopng.gov.in/exp-and-prod/help",
    "https://mopng.gov.in/files/TableManagements/EP_Inv_HELP.pdf",
    "https://mopng.gov.in/files/ExpAndProd/RSC/5.Modalitiesforoperationalizationofopenacreagelicensingpolicy(OALP)underHELP.pdf",
    "https://dst.gov.in/science-technology-and-innovation-policy-2013",
    "https://dst.gov.in/sites/default/files/STI%20Policy%202013-English.pdf",
]
ctx = ssl.create_default_context()
for u in URLS:
    try:
        req = urllib.request.Request(u, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=40, context=ctx) as r:
            data = r.read(3_000_000)
            ct = r.headers.get("Content-Type", "")
            print(f"{r.status} {ct[:30]} {len(data)} {'PDF' if data.startswith(b'%PDF') else ''} {u}", flush=True)
            if "html" in ct:
                t = re.sub(r"<script.*?</script>|<style.*?</style>", " ", data.decode("utf-8", "replace"), flags=re.S | re.I)
                t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t))
                for kw in ("research", "hydrocarbon", "help", "innovation policy"):
                    for m in list(re.finditer(kw, t, re.I))[:3]:
                        print("   ..", t[max(0, m.start()-80):m.start()+120])
                for m in re.finditer(r'href="([^"]+\.pdf)"', data.decode("utf-8", "replace"), re.I):
                    print("   pdf:", m.group(1)[:160])
    except Exception as e:
        print(f"--  {type(e).__name__}: {str(e)[:80]} {u}", flush=True)
