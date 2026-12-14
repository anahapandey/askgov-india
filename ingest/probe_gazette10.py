"""Gazette of India: what the 'Gazette Category' search asks for once a category is chosen, and whether it lists all
ministries' gazettes for a date range; also the Ministry search in 'Date Wise' mode over a whole year."""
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
        print("  SELECT", s.get_attribute("id"), len(opts), opts[:30], "visible" if s.is_visible() else "hidden")
    print("  INPUTS", [(x.get_attribute("id"), x.get_attribute("type"), x.is_visible()) for x in pg.query_selector_all("input") if x.get_attribute("type") != "hidden"][:25])

def results(pg, n=6):
    body = clean(pg.inner_text("body"))
    m = re.search(r"Total No\.? of Gazettes?\s*:?\s*\d+", body)
    print("  COUNT", m.group(0) if m else "(none)")
    rows = [clean(tr.inner_text()) for tr in pg.query_selector_all("tr")]
    rows = [r for r in rows if re.match(r"^\d+\.\s", r) and len(r) < 900]
    for r in rows[:n]:
        print("  R", r[:300])
    return m

def submit(pg, sel):
    try:
        with pg.expect_navigation(timeout=240000):
            pg.click(sel)
    except Exception as e:
        print("  no navigation:", str(e)[:80])
    time.sleep(3)

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(user_agent=C.UA)
    pg.on("dialog", lambda d: (print("  DIALOG", d.message), d.accept()))
    try:
        to_option(pg, "btnCategory")
        try:
            with pg.expect_navigation(timeout=60000):
                pg.select_option("#ddlGazetteCategory", label="Extra Ordinary")
        except Exception:
            pass
        time.sleep(3)
        print("== category after choosing Extra Ordinary", pg.url); fields(pg)
        for x in pg.query_selector_all("input[type=text]"):
            print("  text input", x.get_attribute("id"), x.get_attribute("readonly"))
        ids = [x.get_attribute("id") for x in pg.query_selector_all("input[type=text]") if x.is_visible()]
        if len(ids) >= 2:
            pg.evaluate("([a,b]) => {document.getElementById(a).value='01-Nov-2026'; document.getElementById(b).value='07-Nov-2026';}", ids[:2])
        rad = pg.query_selector("input[type=radio]")
        btn = next((x.get_attribute("id") for x in pg.query_selector_all("input[type=image], input[type=submit]") if re.search(r"submit", x.get_attribute("id") or "", re.I)), None)
        print("  submit button:", btn)
        if btn:
            submit(pg, "#" + btn)
            print("== category search ->", pg.url); results(pg)
    except Exception as e:
        print("== category ERR", str(e)[:300])
    try:
        to_option(pg, "btnMinistry")
        pg.select_option("#ddlMinistry", label="Ministry of Labour and Employment"); time.sleep(3)
        pg.check("#rdb_Option_1"); time.sleep(3)
        print("== ministry date-wise fields"); fields(pg)
        ids = [x.get_attribute("id") for x in pg.query_selector_all("input[type=text]") if x.is_visible()]
        print("  date inputs:", ids, [pg.get_attribute("#" + i, "readonly") for i in ids])
        if len(ids) >= 2:
            pg.evaluate("([a,b]) => {document.getElementById(a).value='01-Jan-2025'; document.getElementById(b).value='31-Dec-2025';}", ids[:2])
        submit(pg, "#ImgSubmitDetails")
        print("== Labour 2025 date-wise ->", pg.url); results(pg)
    except Exception as e:
        print("== date-wise ERR", str(e)[:300])
    b.close()
