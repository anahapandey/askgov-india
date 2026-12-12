"""Gazette of India search, reached the way a person does (home -> Search -> option): show each option's fields, then
run a Ministry search and a Publish-date search and print the first rows and the result count."""
import re, time, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crawl_sites as C
from playwright.sync_api import sync_playwright

def clean(t):
    return re.sub(r"\s+", " ", t or "").strip()

def to_option(pg, i):
    pg.goto("https://egazette.gov.in/", timeout=120000)
    with pg.expect_navigation(timeout=120000):
        pg.click("#sgzt")
    time.sleep(2)
    with pg.expect_navigation(timeout=120000):
        pg.click("#" + i)
    time.sleep(2)

def fields(pg):
    for s in pg.query_selector_all("select"):
        opts = [clean(o.inner_text()) for o in s.query_selector_all("option")]
        print("  SELECT", s.get_attribute("id"), len(opts), opts[:60])
    print("  INPUTS", [(x.get_attribute("id"), x.get_attribute("type"), x.get_attribute("value")) for x in pg.query_selector_all("input") if x.get_attribute("type") != "hidden"][:25])

def results(pg, n=15):
    body = clean(pg.inner_text("body"))
    m = re.search(r"Total No\.? of Gazettes?\s*:?\s*\d+", body)
    print("  COUNT", m.group(0) if m else body[:300])
    k = 0
    for tr in pg.query_selector_all("tr"):
        t = clean(tr.inner_text())
        if re.search(r"CG-[A-Z]{2}-[EW]-\d{8}-\d+", t) and len(t) < 600:
            print("  R", t[:300]); k += 1
            if k >= n:
                break

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(user_agent=C.UA)
    for i in ["btnMinistry", "btnCategory", "btnBill", "btnPublish"]:
        try:
            to_option(pg, i)
            print("\n== option", i, "->", pg.url, pg.title())
            fields(pg)
        except Exception as e:
            print("== option", i, "ERR", str(e)[:200])
    # a Ministry search: first ministry in the list that mentions Labour
    try:
        to_option(pg, "btnMinistry")
        sel = pg.query_selector_all("select")[0]
        opts = [(o.get_attribute("value"), clean(o.inner_text())) for o in sel.query_selector_all("option")]
        lab = next(v for v, t in opts if "Labour" in t)
        sel.select_option(lab); time.sleep(3)
        fields(pg)
        btn = pg.query_selector("input[type=submit][value*=Submit], input[type=submit][value*=Search], input[id*=Submit], input[id*=Search]")
        print("  pressing", btn.get_attribute("id") if btn else None)
        with pg.expect_navigation(timeout=180000):
            btn.click()
        time.sleep(3)
        print("== ministry search ->", pg.url); results(pg)
        print("  pager:", [clean(a.inner_text()) for a in pg.query_selector_all("a")][-30:])
    except Exception as e:
        print("== ministry search ERR", str(e)[:300])
    b.close()
