"""Read-only: map each document link on CERC's draft-regulations page to the regulation named in its table row."""
import re, ssl, json, urllib.request, html, urllib.parse
UA = "Mozilla/5.0 (compatible; AskGovIndiaBot/1.0; public-interest policy index)"
U = "https://cercind.gov.in/Draft_reg.html"
import time
for i in range(5):
    try:
        b = urllib.request.urlopen(urllib.request.Request(U, headers={"User-Agent": UA}), timeout=90, context=ssl.create_default_context()).read().decode("utf-8", "replace"); break
    except Exception as e:
        print("retry", i, e, flush=True); time.sleep(20 * (i + 1))
print("bytes", len(b), "rows", b.lower().count("<tr"))
def txt(s): return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()
out = {}
for row in re.findall(r"<tr[^>]*>(.*?)</tr>", b, re.S | re.I):
    cells = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S | re.I)
    if not cells: continue
    links = re.findall(r'href="([^"]+)"', row, re.I)
    if not links: continue
    texts = [txt(c) for c in cells]
    # the subject is usually the longest cell without the numbered link list
    subj = max(texts, key=lambda t: (("regulation" in t.lower() or "amendment" in t.lower() or "guideline" in t.lower()) and not re.match(r"^\d+\s*\.", t), len(t) if not re.match(r"^\d+\s*\.", t) else 0))
    for l in links:
        full = urllib.parse.urljoin(U, html.unescape(l))
        out[full] = subj[:300]
print("links", len(out))
print("JSONSTART" + json.dumps(out, ensure_ascii=False) + "JSONEND")
