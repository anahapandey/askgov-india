"""For ministry sites built as JavaScript apps: what the saved home page loads, and what the Internet Archive holds for the site."""
import json, re, time, urllib.request, urllib.parse, ssl, collections
UA = "Mozilla/5.0 (compatible; AskGovIndiaBot/1.0; public-interest policy index)"
CTX = ssl.create_default_context()
def get(u, t=120):
    for a in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=t, context=CTX) as r:
                return r.geturl(), r.read(4_000_000)
        except Exception as e:
            print("   retry", a, str(e)[:80]); time.sleep(60 * (a + 1))
    return "", b""
for dom in ["labour.gov.in", "education.gov.in", "commerce.gov.in", "texmin.gov.in"]:
    print("=====", dom, flush=True)
    _, b = get("https://web.archive.org/cdx/search/cdx?" + urllib.parse.urlencode({"url": dom + "/", "filter": "statuscode:200", "from": "2025", "fl": "timestamp", "output": "json", "limit": "-1"}))
    rows = json.loads(b or b"[]")[1:]
    if rows:
        f, h = get(f"https://web.archive.org/web/{rows[-1][0]}id_/https://{dom}/")
        t = h.decode("utf-8", "replace")
        print("  shell", len(h), "scripts:", re.findall(r'<script[^>]+src="([^"]+)"', t)[:8])
        print("  urls in shell:", sorted(set(re.findall(r'https?://[a-z0-9.-]+\.(?:gov|nic)\.in[^"\'\s<>)]{0,60}', t)))[:15])
        print("  head:", re.sub(r"\s+", " ", t[:1500]))
    time.sleep(5)
    _, b = get("https://web.archive.org/cdx/search/cdx?" + urllib.parse.urlencode({"url": dom, "matchType": "domain", "filter": "statuscode:200", "from": "2025", "fl": "mimetype,original", "collapse": "urlkey", "output": "json", "limit": "20000"}), 300)
    rows = json.loads(b or b"[]")[1:]
    c = collections.Counter(r[0] for r in rows); print("  mimetypes:", c.most_common(8))
    hosts = collections.Counter(urllib.parse.urlparse(r[1]).hostname for r in rows); print("  hosts:", hosts.most_common(8))
    js = [r[1] for r in rows if "json" in r[0] or "/api" in r[1].lower()]; print("  api-like:", len(js), js[:15])
    pdf = [r[1] for r in rows if "pdf" in r[0]]; print("  pdfs:", len(pdf), pdf[:6])
    html = [r[1] for r in rows if "html" in r[0]]; print("  html pages:", len(html), html[:12])
    time.sleep(10)
