"""What the document feeds behind JavaScript-built ministry sites look like in the Internet Archive."""
import json, re, time, gzip, urllib.request, urllib.parse, ssl, collections
UA = "Mozilla/5.0 (compatible; AskGovIndiaBot/1.0; public-interest policy index)"
CTX = ssl.create_default_context()
def get(u, t=150):
    for a in range(3):
        try:
            time.sleep(4.5)
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=t, context=CTX) as r:
                b = r.read(6_000_000)
                return r.geturl(), (gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b)
        except Exception as e:
            print("   retry", a, str(e)[:80], flush=True); time.sleep(90 * (a + 1))
    return "", b""
def cdx(**kw):
    _, b = get("https://web.archive.org/cdx/search/cdx?" + urllib.parse.urlencode(dict(kw, output="json"), doseq=True), 300)
    try: return json.loads(b or b"[]")[1:]
    except Exception: return []
first = True
for dom in ["labour.gov.in", "texmin.gov.in", "education.gov.in", "commerce.gov.in", "dof.gov.in", "msme.gov.in", "rural.gov.in", "legalaffairs.gov.in"]:
    print("=====", dom, flush=True)
    rows = cdx(url=dom, matchType="domain", filter=["statuscode:200", "original:.*(wp-json|/api/).*"], fl="timestamp,original,mimetype", collapse="urlkey", limit="5000")
    kinds = collections.Counter(re.sub(r"\?.*", "", r[1].split("wp-json/")[-1] if "wp-json" in r[1] else r[1].split("/api/")[-1]) for r in rows)
    print("  feeds:", len(rows), kinds.most_common(25))
    docs = [r for r in rows if re.search(r"document|notification|circular|act|polic|rule|guideline|order|publication", r[1], re.I)]
    print("  doc-like:", len(docs), [d[1][-120:] for d in docs[:12]])
    if docs:
        f, b = get(f"https://web.archive.org/web/{docs[0][0]}id_/{docs[0][1]}")
        print("  sample", f[-120:], len(b)); print("  ", b[:2500].decode("utf-8", "replace"))
    if first:
        pg = cdx(url=dom + "/", matchType="prefix", filter=["statuscode:200", "mimetype:text/html", "original:.*(act|polic|notification|circular|rule).*"], fl="timestamp,original", collapse="urlkey", limit="50")
        print("  html doc pages:", [p[1] for p in pg[:10]])
        if pg:
            f, b = get(f"https://web.archive.org/web/{pg[0][0]}id_/{pg[0][1]}")
            t = b.decode("utf-8", "replace"); m = re.search(r'id="__NEXT_DATA__"[^>]*>(.*?)</script>', t, re.S)
            print("  page", f[-100:], len(b), "links", t.count("<a "), "next_data", len(m.group(1)) if m else None, "pdfs in page", len(re.findall(r"\.pdf", t, re.I)))
            if m: print("  ", m.group(1)[:1500])
        first = False
