"""How much of each blocked ministry's material is reachable by public routes (no Indian server):
the Internet Archive's saved copies (recent PDFs), and the official Gazette site."""
import json, time, urllib.request, urllib.parse
UA = {"User-Agent": "Mozilla/5.0 (compatible; AskGovIndiaBot/1.0; public-interest policy index)"}
DOMAINS = """agriwelfare.gov.in dahd.gov.in dof.gov.in cooperation.gov.in cpcb.nic.in ddws.gov.in jalshakti-dowr.gov.in powermin.gov.in
dpiit.gov.in commerce.gov.in dgft.gov.in msme.gov.in texmin.nic.in fert.nic.in mca.gov.in cbic.gov.in labour.gov.in epfindia.gov.in
esic.gov.in msde.gov.in mohfw.gov.in cdsco.gov.in education.gov.in aicte.gov.in socialjustice.gov.in tribal.nic.in minorityaffairs.gov.in
rural.gov.in mohua.gov.in morth.nic.in civilaviation.gov.in dgca.gov.in meity.gov.in dot.gov.in dbtindia.gov.in legislative.gov.in
legalaffairs.gov.in dopt.gov.in mha.gov.in ndma.gov.in mea.gov.in indiaculture.gov.in tourism.gov.in yas.gov.in consumeraffairs.nic.in
irdai.gov.in pfrda.org.in peso.gov.in aerb.gov.in nabard.org""".split()

def get(url, t=90):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=t) as r:
        return r.read()

tot = {}
for d in DOMAINS:
    q = ("https://web.archive.org/cdx/search/cdx?" + urllib.parse.urlencode({
        "url": d, "matchType": "domain", "filter": "mimetype:application/pdf", "from": "2025",
        "collapse": "urlkey", "fl": "timestamp,original", "output": "json", "limit": "20000"}))
    try:
        rows = json.loads(get(q) or b"[]")[1:]
        ts = sorted(r[0] for r in rows)
        tot[d] = len(rows)
        print(f"{d:28} pdfs_since_2025={len(rows):6} newest={ts[-1][:8] if ts else '-'} 2026={sum(1 for t in ts if t>='2026')}", flush=True)
    except Exception as e:
        print(f"{d:28} error {e}", flush=True)
    time.sleep(2)
print("TOTAL recent archived PDFs:", sum(tot.values()))
for u in ["https://egazette.gov.in/", "https://www.egazette.gov.in/", "https://egazette.nic.in/"]:
    try:
        print("gazette", u, len(get(u, 40)))
    except Exception as e:
        print("gazette", u, "error", str(e)[:120])
