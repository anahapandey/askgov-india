"""Probe: click the Download button on several older gazettes and record which WriteReadData address the site opens,
to learn whether the folder is the issue year or the publish year."""
import os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crawl_gazette as G

g = G.Gazette()
urls = []
g.page.context.on("request", lambda rq: urls.append(rq.url) if "WriteReadData" in rq.url else None)
for ministry, year in [("Ministry of Labour and Employment", 2005), ("Ministry of Labour and Employment", 2012),
                       ("Ministry of Labour and Employment", 2019), ("Ministry of Finance", 2010)]:
    try:
        g.search_year(ministry, year, time.time() + 60)
        for i in range(3):
            tr = g.page.query_selector_all("#gvGazetteList tr")[1 + i]
            cells = [G.clean(td.inner_text()) for td in tr.query_selector_all("td")]
            urls.clear()
            try:
                with g.page.context.expect_page(timeout=30000) as pop:
                    g.page.click(f"#gvGazetteList_imgbtndownload_{i}")
                pg = pop.value
                pg.wait_for_load_state(timeout=30000)
                time.sleep(4)
                pg.close()
            except Exception as e:
                print("   no popup", e, flush=True)
            print(f"== {ministry} {year} issued {cells[7]} published {cells[8]} id {cells[9]} -> {urls[:2]}", flush=True)
            time.sleep(G.PAUSE)
    except Exception as e:
        print("== error", ministry, year, e, flush=True)
g.close()
