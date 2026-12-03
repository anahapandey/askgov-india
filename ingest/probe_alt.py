"""Read-only: test alternative official addresses for national policies whose usual links are dead or blocked abroad.
Reports HTTP status, content type, size and whether the file starts like a PDF."""
import ssl, urllib.request
UA = "Mozilla/5.0 (compatible; AskGovIndiaBot/1.0; public-interest policy index)"
URLS = [
    "https://www.mea.gov.in/Images/CPV/National-Geospatial-Policy-website-7.pdf",
    "https://www.mea.gov.in/Images/CPV/AMRUT-Operational-Guidelines-website-10.pdf",
    "https://yas.nic.in/sites/default/files/Khelo-Bharat-Niti-2025_0.pdf",
    "https://ncf.ncert.gov.in/",
    "https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/feb/doc2025227509401.pdf",
    "https://nrega.dord.gov.in/",
    "https://powermin.gov.in/",
    "https://cea.nic.in/",
    "https://www.dgft.gov.in/CP/?opt=ft-policy",
    "https://indbiz.gov.in/trade/foreign-trade-policy/",
] + [f"https://content.dgft.gov.in/Website/Chapter_{n}_Revised_FTP_v1.2.2.pdf" for n in range(1, 12)] + [
    "https://content.dgft.gov.in/Website/FTP2023_English.pdf",
    "https://content.dgft.gov.in/Website/Foreign_Trade_Policy_2023.pdf",
]
ctx = ssl.create_default_context()
for u in URLS:
    try:
        req = urllib.request.Request(u, headers={"User-Agent": UA, "Range": "bytes=0-2047"})
        with urllib.request.urlopen(req, timeout=25, context=ctx) as r:
            head = r.read(2048)
            print(f"{r.status} {r.headers.get('Content-Type','')[:30]:30} {r.headers.get('Content-Range') or r.headers.get('Content-Length') or '':>22} "
                  f"{'PDF' if head.startswith(b'%PDF') else '   '} {u} -> {r.geturl()}", flush=True)
    except Exception as e:
        print(f"--  {type(e).__name__}: {str(e)[:70]:70} {u}", flush=True)
