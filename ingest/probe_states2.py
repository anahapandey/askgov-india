"""Read-only: can our servers reach these state policy-listing pages, and how many document links does each have?
Uses the crawler's own fetch (honest UA, polite delay). One page per site; always exits 0."""
import os, sys, re, concurrent.futures as cf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crawl_sites as c
PAGES = [
 ("West Bengal", "https://industry.wb.gov.in/policy&scheme.html"),
 ("Madhya Pradesh", "https://invest.mp.gov.in/?p=15759"),
 ("Madhya Pradesh", "https://invest.mp.gov.in/?p=14030"),
 ("Assam", "https://aiidc.assam.gov.in/portlets/policies"),
 ("Assam", "https://assam.gov.in/node/441"),
 ("Punjab", "https://stidataportal.punjab.gov.in/policies"),
 ("Andhra Pradesh", "https://apmsmeone.ap.gov.in/Public/Policies.aspx"),
 ("Andhra Pradesh", "https://apmsmeone.ap.gov.in/Public/GOandCirculars.aspx"),
 ("Uttarakhand", "https://uhuda.uk.gov.in/document-category/policies-guidelines"),
 ("Uttarakhand", "https://tcp.uk.gov.in/dpages/policies"),
 ("Uttarakhand", "https://pwd.uk.gov.in/document-category/act-notification-policy/"),
 ("Jammu and Kashmir", "https://singlewindow.jk.gov.in/information_wizard/acts_policies"),
 ("Jammu and Kashmir", "https://industriescommerce.jk.gov.in/Schemes%20and%20Policies.html"),
 ("Tamil Nadu", "https://spc.tn.gov.in/policy/tamil-nadu-industrial-policy-2021"),
 ("Tamil Nadu", "https://spc.tn.gov.in/policies/"),
 ("Tripura", "https://industries.tripura.gov.in/state-industrial-policy"),
]
def one(item):
    st, u = item
    out = []
    try:
        s = c.Site({"id": u, "name": st, "url": u}); s.load_robots()
        if not s.allowed(u):
            return f"{st:18} ROBOTS-DISALLOWED {u}"
        final, ctype, data = s.fetch(u, timeout=45)
        page = data.decode("utf-8", "replace")
        docs = [(l, lt) for l, lt, ctx, h in c.links_in(page, final) if c.DOC_EXT.search(l)]
        js = data.count(b"<a ") < 10
        out.append(f"{st:18} OK bytes={len(data)} links={data.count(b'<a ')} doclinks={len(docs)} js_suspect={js} {u}")
        for l, lt in docs[:5]:
            out.append(f"      - {(lt or '')[:70]!r} {l[-70:]}")
        s.close()
    except Exception as e:
        out.append(f"{st:18} FAIL {repr(e)[:140]} {u}")
    return "\n".join(out)
with cf.ThreadPoolExecutor(6) as ex:
    for r in ex.map(one, PAGES):
        print(r, flush=True)
