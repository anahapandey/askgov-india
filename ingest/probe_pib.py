"""One-off exploration of PIB page structure (run in GitHub Actions; prints findings only)."""
import re, sys, urllib.request, ssl, html
UA = "AskGovIndia/1.0 (+https://askgov-india.netlify.app/#/about; public-interest policy index)"
CTX = ssl.create_default_context()

def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=60, context=CTX) as r:
            return r.status, r.headers.get("Content-Type", ""), r.read(2_000_000).decode("utf-8", "replace")
    except Exception as e:
        return None, "", f"ERROR {e}"

for u in ["https://pib.gov.in/PressReleasePage.aspx?PRID=2287677",
          "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=3",
          "https://pib.gov.in/ViewRss.aspx", "https://pib.gov.in/allRel.aspx",
          "https://pib.gov.in/PressReleseDetailm.aspx?PRID=2287677"]:
    st, ct, body = get(u)
    print("=" * 100); print(u, st, ct, len(body))
    if st is None: print(body); continue
    t = re.search(r"<title[^>]*>(.*?)</title>", body, re.S | re.I)
    print("TITLE:", html.unescape(t.group(1)).strip()[:200] if t else None)
    for pat in [r"MinistryName|ministry[^\"']{0,30}[\"'][^>]*>([^<]{3,120})", r"<h2[^>]*>(.*?)</h2>", r"<h3[^>]*>(.*?)</h3>",
                r"Posted On:?\s*([^<]{5,60})", r"ReleaseDateSubHeaddateTime[^>]*>([^<]+)"]:
        for m in re.finditer(pat, body, re.S | re.I):
            print("  ", pat[:30], "->", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m.group(1) or ""))[:150]); break
    for m in list(re.finditer(r"href=[\"']([^\"']+\.(?:pdf|PDF)[^\"']*)[\"'][^>]*>(.*?)</a>", body, re.S))[:10]:
        print("  PDF:", m.group(1)[:150], "|", re.sub(r"<[^>]+>|\s+", " ", m.group(2))[:80])
    for m in list(re.finditer(r"<item>(.*?)</item>", body, re.S))[:3]:
        print("  ITEM:", re.sub(r"\s+", " ", m.group(1))[:300])
    rss = set(re.findall(r"RssMain\.aspx\?[^\"'<> ]+", body))
    if rss: print("  RSS LINKS:", list(rss)[:15])
    idx = body.find("Ministry")
    if idx > 0: print("  CONTEXT:", re.sub(r"\s+", " ", body[idx-300:idx+300])[:600])
