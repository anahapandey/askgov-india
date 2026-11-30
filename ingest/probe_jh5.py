"""Read-only: does a Jharkhand policy file download once the listing page's session cookie is kept
(as any browser does)? Honest UA; three requests; always exits 0."""
import ssl, time, urllib.request, http.cookiejar
UA = "Mozilla/5.0 (compatible; AskGovIndiaBot/1.0; public-interest policy index)"
PAGE = "https://www.jharkhand.gov.in/Home/StatePolicy"
jar = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar), urllib.request.HTTPSHandler(context=ssl.create_default_context()))
op.addheaders = [("User-Agent", UA), ("Accept-Language", "en")]
try:
    r = op.open(PAGE, timeout=45); r.read(); print("page", r.status, "cookies:", [c.name for c in jar], "| set-cookie:", r.headers.get_all("Set-Cookie"))
    for u in ["https://www.jharkhand.gov.in/Home/StatePolicyDownload?id=15",
              "https://www.jharkhand.gov.in/Home/ViewStatePolicyFile?file=8.%20Jharkhand%20Procurement%20Policy%202014.pdf"]:
        time.sleep(3)
        req = urllib.request.Request(u, headers={"Referer": PAGE})
        r = op.open(req, timeout=60); b = r.read(64)
        print("file", r.status, r.headers.get("Content-Type"), r.headers.get("Content-Length"), r.headers.get("Content-Disposition"), b[:40])
except Exception as e:
    print("ERR", repr(e)[:200])
