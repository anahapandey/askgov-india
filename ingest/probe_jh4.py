"""Read-only: how do Jharkhand policy files answer? Tries the view and download links with and without
a Range header and with the listing page as Referer. Honest UA; a few small requests; always exits 0."""
import ssl, time, urllib.request, urllib.parse
UA = "Mozilla/5.0 (compatible; AskGovIndiaBot/1.0; public-interest policy index)"
PAGE = "https://www.jharkhand.gov.in/Home/StatePolicy"
urls = ["https://www.jharkhand.gov.in/Home/StatePolicyDownload?id=15",
        "https://www.jharkhand.gov.in/Home/ViewStatePolicyFile?file=" + urllib.parse.quote("8. Jharkhand Procurement Policy 2014.pdf")]
ctx = ssl.create_default_context()
for u in urls:
    for name, h in [("range", {"Range": "bytes=0-63"}), ("plain", {}), ("referer", {"Referer": PAGE}), ("referer+range", {"Referer": PAGE, "Range": "bytes=0-63"})]:
        time.sleep(3)
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers=dict({"User-Agent": UA, "Accept-Language": "en"}, **h)), timeout=45, context=ctx)
            b = r.read(64)
            print(name.ljust(14), r.status, r.geturl()[-60:], "|", r.headers.get("Content-Type"), "| len", r.headers.get("Content-Length"),
                  "| disp", r.headers.get("Content-Disposition"), "|", b[:40])
        except urllib.error.HTTPError as e:
            print(name.ljust(14), "HTTP", e.code, e.headers.get("Location"))
        except Exception as e:
            print(name.ljust(14), "ERR", repr(e)[:150])
    print("----", u[-60:])
