"""Gazette of India in a real headless browser: its lists are ASP.NET postbacks, so click 'View All' for the recent
Extraordinary gazettes and open the 'Bills & Acts' list, then print the rows (ministry, subject, date, gazette ID)."""
import re, time
from playwright.sync_api import sync_playwright
UA = "Mozilla/5.0 (compatible; AskGovIndiaBot/1.0; public-interest policy index)"

def rows(page, n=40):
    out = []
    for tr in page.query_selector_all("tr")[:400]:
        t = re.sub(r"\s+", " ", tr.inner_text()).strip()
        if re.search(r"CG-[A-Z]{2}-[EW]-\d{8}-\d+", t):
            out.append(t[:230])
    print(f"  {len(out)} gazette rows")
    for t in out[:n]:
        print("  R", t)

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(user_agent=UA, ignore_https_errors=False)
    pg.goto("https://egazette.gov.in/", timeout=120000)
    print("== home", pg.url); rows(pg, 10)
    for label, sel in [("extraordinary all", "#lnk_Extra_All"), ("weekly all", "#lnk_Week_All")]:
        try:
            pg.goto("https://egazette.gov.in/", timeout=120000)
            with pg.expect_navigation(timeout=120000):
                pg.click(sel)
            time.sleep(3)
            print("==", label, pg.url, pg.title()); rows(pg)
            print("  pager/links:", [re.sub(r"\s+", " ", a.inner_text()).strip()[:30] for a in pg.query_selector_all("a")][-40:])
            print("  inputs:", [i.get_attribute("name") for i in pg.query_selector_all("input,select")][:40])
        except Exception as e:
            print("==", label, "ERR", e)
    try:
        pg.goto("https://egazette.gov.in/", timeout=120000)
        with pg.expect_navigation(timeout=120000):
            pg.click("text=Bills & Acts")
        time.sleep(3)
        print("== bills & acts", pg.url, pg.title()); rows(pg)
        print("  body:", re.sub(r"\s+", " ", pg.inner_text("body"))[:1500])
    except Exception as e:
        print("== bills ERR", e)
    try:
        pg.goto("https://egazette.gov.in/", timeout=120000)
        with pg.expect_navigation(timeout=120000):
            pg.click("#sgzt")
        time.sleep(3)
        print("== search", pg.url, pg.title())
        print("  body:", re.sub(r"\s+", " ", pg.inner_text("body"))[:1500])
        print("  inputs:", [(i.get_attribute("name"), i.get_attribute("type")) for i in pg.query_selector_all("input,select")][:50])
    except Exception as e:
        print("== search ERR", e)
    b.close()
