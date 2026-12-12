"""Gazette of India: run a Ministry search (Labour, November 2026) and an Act search (2025), filling every field the
form asks for, and print the result count, the first rows and any message the form shows."""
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

def results(pg, n=12):
    body = clean(pg.inner_text("body"))
    m = re.search(r"Total No\.? of Gazettes?\s*:?\s*\d+", body)
    print("  COUNT", m.group(0) if m else "(none)")
    k = 0
    for tr in pg.query_selector_all("tr"):
        t = clean(tr.inner_text())
        if re.search(r"CG-[A-Z]{2}-[EW]-\d{8}-\d+", t) and len(t) < 700:
            print("  R", t[:320]); k += 1
            if k >= n:
                break
    if not k:
        i = body.find("Ministry of Youth")
        print("  BODY tail:", body[-1200:])
    print("  pager:", [clean(a.inner_text()) for a in pg.query_selector_all("a") if re.fullmatch(r"\d+|\.\.\.|Next|Last", clean(a.inner_text()))][:30])

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(user_agent=C.UA)
    pg.on("dialog", lambda d: (print("  DIALOG", d.message), d.accept()))
    try:
        to_option(pg, "btnMinistry")
        sel = pg.query_selector("#ddlMinistry")
        opts = [(o.get_attribute("value"), clean(o.inner_text())) for o in sel.query_selector_all("option")]
        print("  labour options:", [t for v, t in opts if "Labour" in t])
        v = next(v for v, t in opts if t == "Ministry of Labour and Employment")
        pg.select_option("#ddlMinistry", v); time.sleep(4)
        print("  selects now:", [(s.get_attribute("id"), len(s.query_selector_all("option"))) for s in pg.query_selector_all("select")])
        print("  radio labels:", [clean(l.inner_text()) for l in pg.query_selector_all("label")][:10])
        pg.check("#rdb_Option_0"); time.sleep(3)
        print("  after radio, selects:", [(s.get_attribute("id"), s.is_visible()) for s in pg.query_selector_all("select")],
              "inputs:", [(x.get_attribute("id"), x.is_visible()) for x in pg.query_selector_all("input[type=text]")])
        if pg.query_selector("#ddlmonth") and pg.is_visible("#ddlmonth"):
            pg.select_option("#ddlmonth", label="November"); pg.select_option("#ddlyear", label="2026")
        try:
            with pg.expect_navigation(timeout=180000):
                pg.click("#ImgSubmitDetails")
        except Exception as e:
            print("  no navigation:", str(e)[:100])
        time.sleep(4)
        print("== ministry search ->", pg.url); results(pg)
    except Exception as e:
        print("== ministry search ERR", str(e)[:300])
    try:
        to_option(pg, "btnBill")
        pg.select_option("#ddlreftype", label="Act"); time.sleep(3)
        pg.fill("#txtDateFrom", "01-Jan-2025"); pg.fill("#txtDateTo", "31-Dec-2025")
        try:
            with pg.expect_navigation(timeout=180000):
                pg.click("#ImgSubmitDetails")
        except Exception as e:
            print("  no navigation:", str(e)[:100])
        time.sleep(4)
        print("== act search ->", pg.url); results(pg, 40)
    except Exception as e:
        print("== act search ERR", str(e)[:300])
    b.close()
