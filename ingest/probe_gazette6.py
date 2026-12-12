"""Gazette of India search: list the search options and the fields of each, run one search (Part I-Section 1 for a
past month) and check whether a gazette's PDF opens at an address made from its gazette ID."""
import re, time, urllib.request, ssl, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crawl_sites as C
from playwright.sync_api import sync_playwright
UA = C.UA

def clean(t):
    return re.sub(r"\s+", " ", t).strip()

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(user_agent=UA)
    pg.goto("https://egazette.gov.in/", timeout=120000)
    with pg.expect_navigation(timeout=120000):
        pg.click("#sgzt")
    time.sleep(2)
    print("== search menu", pg.url)
    for el in pg.query_selector_all("a, input[type=submit], input[type=image], button"):
        print("  OPT", el.get_attribute("id"), "|", clean(el.inner_text() or el.get_attribute("value") or el.get_attribute("alt") or "")[:60])
    ids = [el.get_attribute("id") for el in pg.query_selector_all("input[type=submit], input[type=image], a[id]") if el.get_attribute("id")]
    for i in ids:
        if not re.search(r"btn|lnk|img", i or "", re.I) or re.search(r"login|home|print", i, re.I):
            continue
        try:
            pg.goto("https://egazette.gov.in/SearchMenu.aspx", timeout=120000)
            with pg.expect_navigation(timeout=60000):
                pg.click("#" + i)
            time.sleep(2)
            print("\n== option", i, "->", pg.url, pg.title())
            for s in pg.query_selector_all("select"):
                opts = [clean(o.inner_text()) for o in s.query_selector_all("option")]
                print("  SELECT", s.get_attribute("name"), len(opts), opts[:25])
            print("  INPUTS", [(x.get_attribute("name"), x.get_attribute("type")) for x in pg.query_selector_all("input") if x.get_attribute("type") not in ("hidden",)][:20])
        except Exception as e:
            print("== option", i, "ERR", str(e)[:150])
    b.close()

s = C.Site({"id": "egazette", "url": "https://egazette.gov.in/"})
for u in ["https://egazette.gov.in/WriteReadData/2026/278682.pdf", "https://egazette.gov.in/WriteReadData/2026/278681.pdf"]:
    try:
        f, ct, data = s.fetch(u, want_bytes=True, timeout=120)
        print("== pdf", u, f, ct, len(data), data[:5])
    except Exception as e:
        print("== pdf", u, "ERR", e)
