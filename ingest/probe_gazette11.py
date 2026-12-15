"""Probe: do older Gazette years (2005-2019) list rows the importer can parse? Prints raw cells of the first rows."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crawl_gazette as G

g = G.Gazette()
for ministry, year in [("Ministry of Labour and Employment", 2019), ("Ministry of Labour and Employment", 2012),
                       ("Ministry of Environment, Forest and Climate Change", 2016), ("Ministry of Labour and Employment", 2005)]:
    try:
        total, rows = g.search_year(ministry, year, time.time() + 300)
        print(f"== {ministry} {year}: total {total}, parsed {len(rows)}", flush=True)
        for tr in g.page.query_selector_all("#gvGazetteList tr")[1:4]:
            print("   RAW", [G.clean(td.inner_text())[:60] for td in tr.query_selector_all("td")], flush=True)
        for r in rows[:3]:
            print("   ROW", r["gid"], r["part"], r["published"], G.pdf_url(r["gid"], r["published"]), r["title"][:80], flush=True)
        if not total:
            print("   BODY", G.clean(g.page.inner_text("body"))[-400:], flush=True)
    except Exception as e:
        print(f"== {ministry} {year}: error {e}", flush=True)
g.close()
