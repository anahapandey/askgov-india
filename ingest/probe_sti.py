"""Read-only check of candidate official pages for the STI Policy 2013 (honest crawler UA)."""
import re, ssl, urllib.request, html
UA = "Mozilla/5.0 (compatible; AskGovIndiaBot/1.0; public-interest policy index)"
for u in ["https://dst.gov.in/st-system-india/science-and-technology-policy-2013",
          "https://dst.gov.in/document/policy-documents/science-technology-innovation-policy-2013",
          "https://dst.gov.in/node/1603", "https://dst.gov.in/science-technology-and-innovation-policy-2013",
          "https://dst.gov.in/documents/policy-documents"]:
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=40, context=ssl.create_default_context()) as r:
            b = r.read(2_000_000).decode("utf-8", "replace")
            t = re.search(r"<title[^>]*>(.*?)</title>", b, re.S | re.I)
            low = html.unescape(re.sub(r"<[^>]+>", " ", b)).lower()
            pdfs = [p for p in re.findall(r'href="([^"]+\.pdf)"', b, re.I) if "2013" in p or "sti" in p.lower()][:5]
            print("OK", u, r.status, "|", (t.group(1).strip()[:70] if t else ""), "| innovation:", "innovation" in low, "2013:", "2013" in low, "| pdfs:", pdfs, flush=True)
    except Exception as e:
        print("--", u, str(e)[:80], flush=True)
