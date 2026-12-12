"""Gazette of India: (1) can a Month/Year search run without choosing a ministry, and how many gazettes does one month
hold; (2) how far back the listing goes (Labour, Jan 2005 and Jan 2012); (3) how its result pages are paged."""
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

def search(pg, ministry, month, year):
    to_option(pg, "btnMinistry")
    if ministry:
        pg.select_option("#ddlMinistry", label=ministry); time.sleep(3)
    pg.check("#rdb_Option_0"); time.sleep(2)
    pg.select_option("#ddlmonth", label=month); pg.select_option("#ddlyear", label=year)
    try:
        with pg.expect_navigation(timeout=180000):
            pg.click("#ImgSubmitDetails")
    except Exception as e:
        print("  no navigation:", str(e)[:80])
    time.sleep(3)
    body = clean(pg.inner_text("body"))
    m = re.search(r"Total No\.? of Gazettes?\s*:?\s*\d+", body)
    rows = [clean(tr.inner_text()) for tr in pg.query_selector_all("tr")]
    rows = [r for r in rows if re.search(r"CG-[A-Z]{2}-[EW]-\d{8}-\d+", r) and len(r) < 900]
    print(f"== {ministry or '(no ministry)'} {month} {year}: {m.group(0) if m else 'no count'}; {len(rows)} rows on page 1")
    for r in rows[:4]:
        print("  R", r[:260])
    if not m:
        print("  msg:", body[body.find('Search Gazette'):][:400])
    links = [(a.get_attribute("href") or "")[:90] + " | " + clean(a.inner_text()) for a in pg.query_selector_all("a")]
    print("  pager-ish:", [l for l in links if "Page$" in l or re.search(r"\|\s*(\d+|\.\.\.|Next|>>)$", l)][:15])
    return pg

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(user_agent=C.UA)
    pg.on("dialog", lambda d: (print("  DIALOG", d.message), d.accept()))
    for args in [(None, "November", "2026"), ("Ministry of Labour and Employment", "January", "2012"),
                 ("Ministry of Labour and Employment", "January", "2005"), ("Ministry of Road Transport and Highways", "November", "2026"),
                 ("Ministry of Finance", "November", "2026")]:
        try:
            search(pg, *args)
        except Exception as e:
            print("== ERR", args, str(e)[:200])
    # paging: click page 2 if there is one
    try:
        a = next((a for a in pg.query_selector_all("a") if clean(a.inner_text()) == "2"), None)
        if a:
            with pg.expect_navigation(timeout=120000):
                a.click()
            time.sleep(3)
            rows = [clean(tr.inner_text()) for tr in pg.query_selector_all("tr") if re.search(r"CG-[A-Z]{2}-[EW]-\d{8}-\d+", tr.inner_text())]
            print("== page 2:", len(rows), rows[1][:200] if len(rows) > 1 else "")
    except Exception as e:
        print("== page 2 ERR", str(e)[:200])
    b.close()
