"""Download the section-level text of Acts from India Code and upload it to the portal.

Each section is linked to its Act (policy_id = "ic-act-<act_id>") so search can match the
actual legal text (definitions, duties, schemes) and show which section matched.

Usage:
  SUPABASE_URL=... SUPABASE_ANON_KEY=... INGEST_TOKEN=... python3 sections_indiacode.py OUT_DIR [SCOPE_UUID ...]
Environment: WORKERS (default 3), CA_BUNDLE (optional).
"""
import html, json, os, re, ssl, sys, threading, time, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import load_indiacode as L  # reuse env() and rpc()

API = "https://indiacode.gov.in/server/api/discover/search/objects"
CENTRAL_SECTIONS = "9a5b5f4a-4ccf-4cef-9820-0d33f8a6707f"
CTX = ssl.create_default_context(cafile=os.environ.get("CA_BUNDLE") or None)
PAGE = 100


def get(url, tries=6):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "policy-portal-indexer/1.0"})
            with urllib.request.urlopen(req, timeout=240, context=CTX) as r:
                return json.load(r)
        except Exception as e:
            print(f"  retry {i + 1}: {e}", file=sys.stderr, flush=True)
            time.sleep(10 * (i + 1))
    raise RuntimeError("failed: " + url)


def clean(s):
    if not s:
        return None
    s = re.sub(r"<br\s*/?>|</p>|</div>", "\n", s, flags=re.I)
    s = html.unescape(re.sub(r"<[^>]+>", " ", s))
    s = re.sub(r"[ \t ]+", " ", s)
    s = re.sub(r"\s*\n\s*", "\n", s).strip()
    return s[:20000]


def first(md, k):
    v = md.get(k)
    return v[0]["value"].strip() if v and v[0].get("value") and v[0]["value"].strip() else None


def to_row(it):
    md = it["metadata"]
    act_id = first(md, "dc.identifier.act_id")
    if not act_id:
        return None
    state = first(md, "dc.identifier.state_name") or "CENTRAL"
    jur = "Central" if state.upper() == "CENTRAL" else L.STATE_FIX.get(state.lower(), state)
    num = first(md, "dc.identifier.section_number")
    order = first(md, "dc.identifier.order_number")
    return {
        "section_id": "ics-" + (first(md, "dc.identifier.section_id") or it["uuid"]),
        "policy_id": "ic-act-" + act_id,
        "section_number": num,
        "heading": clean(first(md, "dc.title")),
        "body": clean(first(md, "dc.identifier.section_page_note")),
        "sort_order": int(order) if order and order.isdigit() else None,
        "jurisdiction": jur,
        "official_url": f"https://indiacode.gov.in/handle/{it['handle']}",
        "source_record_id": it["uuid"],
    }


def worker(scope, pages, out_path, lock, stats):
    for page in pages:
        q = urllib.parse.urlencode({"scope": scope, "dsoType": "ITEM", "size": PAGE, "page": page, "sort": "dc.date.accessioned,ASC"})
        d = get(f"{API}?{q}")
        objs = d["_embedded"]["searchResult"]["_embedded"]["objects"]
        rows = [r for r in (to_row(o["_embedded"]["indexableObject"]) for o in objs) if r]
        for i in range(0, len(rows), 50):
            L.rpc("ingest_sections", {"token": L.env("INGEST_TOKEN"), "rows": rows[i:i + 50]})
        with lock:
            with open(out_path, "a") as f:
                for r in rows:
                    f.write(json.dumps(r) + "\n")
            stats["pages"] += 1
            stats["rows"] += len(rows)
            print(f"{scope[:8]} page {page + 1}: {stats['rows']} sections so far", flush=True)


def run_scope(scope, out_dir):
    first_page = get(f"{API}?" + urllib.parse.urlencode({"scope": scope, "dsoType": "ITEM", "size": 1}))
    total = first_page["_embedded"]["searchResult"]["page"]["totalElements"]
    pages = list(range((total + PAGE - 1) // PAGE))
    done_file = os.path.join(out_dir, f"sections-{scope}.done")
    done = set(int(x) for x in open(done_file).read().split()) if os.path.exists(done_file) else set()
    todo = [p for p in pages if p not in done]
    print(f"scope {scope}: {total} sections, {len(todo)} pages to fetch", flush=True)
    n = int(os.environ.get("WORKERS", "3"))
    lock, stats = threading.Lock(), {"pages": 0, "rows": 0}
    out_path = os.path.join(out_dir, f"sections-{scope}.jsonl")

    def tracked(pp):
        for p in pp:
            worker(scope, [p], out_path, lock, stats)
            with lock:
                with open(done_file, "a") as f:
                    f.write(f"{p}\n")

    threads = [threading.Thread(target=tracked, args=(todo[i::n],)) for i in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return stats


def main():
    out_dir = sys.argv[1]
    os.makedirs(out_dir, exist_ok=True)
    scopes = sys.argv[2:] or [CENTRAL_SECTIONS]
    if not sys.argv[2:] and os.environ.get("STATES") == "1":
        cfg = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "indiacode_state_sections.json")))
        scopes += [v["uuid"] for v in cfg.values()]
    for s in scopes:
        print(run_scope(s, out_dir), flush=True)


if __name__ == "__main__":
    main()
