"""Probe: for older gazettes listed as 'NOT available ( N )', which PDF address works: the issue year or the publish year?
Also print the Download cell's HTML."""
import os, re, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crawl_gazette as G
import crawl_sites as C


def ok(url):
    try:
        req = urllib.request.Request(url, method="GET", headers={"User-Agent": C.UA, "Range": "bytes=0-1023"})
        with urllib.request.urlopen(req, timeout=60) as r:
            head = r.read(8)
            return f"{r.status} {r.headers.get('Content-Type')} {head[:5]!r}"
    except Exception as e:
        return f"fail {e}"


g = G.Gazette()
for ministry, year in [("Ministry of Labour and Employment", 2005), ("Ministry of Labour and Employment", 2012),
                       ("Ministry of Environment, Forest and Climate Change", 2016)]:
    g.search_year(ministry, year, time.time() + 60)
    trs = g.page.query_selector_all("#gvGazetteList tr")[1:4]
    for tr in trs:
        tds = tr.query_selector_all("td")
        cells = [G.clean(td.inner_text()) for td in tds]
        if len(cells) < 9:
            continue
        print("==", ministry, year, cells[7], cells[8], cells[9], flush=True)
        print("   DL", tds[-1].inner_html()[:300], flush=True)
        m = re.search(r"\(\s*(\d+)\s*\)", cells[9])
        if m:
            n = m.group(1)
            for y in sorted({cells[7][-4:], cells[8][-4:]}):
                u = f"https://egazette.gov.in/WriteReadData/{y}/{n}.pdf"
                print("  ", u, ok(u), flush=True)
                time.sleep(2)
g.close()
