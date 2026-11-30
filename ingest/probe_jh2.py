"""Read-only: run the crawler's own link logic on the live Jharkhand State Policy page and print
why each document link is kept or dropped. Honest UA, retries, always exits 0."""
import os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import crawl_sites as c
    U = "https://www.jharkhand.gov.in/Home/StatePolicy"
    site = c.Site({"id": "jh-probe", "name": "probe", "url": U})
    site.load_robots()
    data = b""
    for i in range(3):
        try:
            final, ctype, data = site.fetch(U)
            break
        except Exception as e:
            print("retry", e); time.sleep(15)
    page = data.decode("utf-8", "replace")
    pt = c.text_of((re.search(r"<title[^>]*>(.*?)</title>", page, re.S | re.I) or [None, ""])[1])
    print("bytes", len(data), "page title:", repr(pt))
    print("robots allows ViewStatePolicyFile:", site.allowed(U.replace("StatePolicy", "ViewStatePolicyFile?file=x.pdf")),
          "| StatePolicyDownload:", site.allowed(U.replace("StatePolicy", "StatePolicyDownload?id=1")))
    print("ViewStatePolicyFile occurrences:", page.count("ViewStatePolicyFile"), "| <tr:", len(re.findall(r"<tr\b", page, re.I)))
    n = 0
    for link, lt, ctx, head in c.links_in(page, U):
        if "policy" not in link.lower():
            continue
        n += 1
        bt = c.best_title(lt, ctx, head)
        fn = c.title_from_filename(link) if c.DOC_EXT.search(link) else None
        print(f"--- {link[:140]}\n    doc_ext={bool(c.DOC_EXT.search(link))} same_site={site.same_site(link)} lt={lt!r} head={head!r}\n"
              f"    ctx={ctx[:120]!r}\n    best={bt!r} from_filename={fn!r}")
        if n >= 12:
            break
    site.close()
except Exception as e:
    import traceback; traceback.print_exc()
