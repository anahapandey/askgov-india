"""Probe: for older gazettes listed as 'NOT available ( N )', which PDF address works: the issue year or the publish year?
Also print the Download cell's HTML."""
import os, re, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crawl_gazette as G
import crawl_sites as C


g = G.Gazette()


def ok(url):
    try:
        r = g.page.context.request.get(url, timeout=60000)
        return f"{r.status} {r.headers.get('content-type')} {r.body()[:5]!r}"
    except Exception as e:
        return f"fail {e}"


urls = []
g.page.context.on("request", lambda rq: urls.append(rq.url) if "WriteReadData" in rq.url or ".pdf" in rq.url.lower() else None)
g.page.context.on("page", lambda pg: urls.append("POPUP " + pg.url))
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
# click the first Download button of the last search and see where it goes
try:
    urls.clear()
    with g.page.context.expect_page(timeout=30000) as pop:
        g.page.click("#gvGazetteList_imgbtndownload_0")
    pg = pop.value
    pg.wait_for_load_state(timeout=30000)
    print("   CLICK popup", pg.url, flush=True)
except Exception as e:
    print("   CLICK no popup", e, flush=True)
time.sleep(5)
print("   CLICK urls", urls[:5], g.page.url, flush=True)
g.close()
