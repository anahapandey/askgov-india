"""Download central-government records from India Code (DSpace REST API) into JSONL.

Usage: python3 fetch_indiacode.py OUT_DIR [--since YYYY-MM-DD]
Only the metadata needed for listing is kept.
"""
import json, os, re, sys, time, urllib.request, urllib.parse, ssl

API = "https://indiacode.gov.in/server/api/discover/search/objects"
COLLECTIONS = {
    "ACT": "69a0c1fb-7b22-4481-b16a-1dc59b5d02e6",
    "RULE": "da7bfea8-3973-4961-b873-d99e9f48512f",
    "REGULATION": "a263e968-8733-4776-af8e-7aab521858e4",
    "NOTIFICATION": "2dc61937-74ce-4961-a098-7446a07d1063",
    "ORDER": "d146af66-cbea-460f-a32f-c68183142e25",
    "CIRCULAR": "f21fcf2d-39f9-4c81-99ce-f67e1fe59276",
    "ORDINANCE": "5d29c5ee-7656-4400-97bf-f4ef22ee2d97",
    "STATUTE": "e0de65c2-e02f-4a9f-b7b1-3aec12d416f1",
}
KEEP = {
    "dc.title", "dc.title.long_title", "dc.date.issued", "dc.date.act_year", "dc.date.enact_date",
    "dc.date.enforcement_date", "dc.date.last_modified", "dc.date.notification_year",
    "dc.identifier.act_id", "dc.identifier.act_name", "dc.identifier.act_number",
    "dc.identifier.ministry_name", "dc.identifier.department_name", "dc.identifier.repealed",
    "dc.identifier.act_repealed", "dc.identifier.notification_reference", "dc.identifier.id",
    "dc.identifier.rule_description", "dc.identifier.reference_sites", "dc.description.abstract",
    "dc.type", "dc.identifier.collection", "dc.identifier.state_name",
}
CTX = ssl.create_default_context(cafile=os.environ.get("CA_BUNDLE") or None)


def get(url, tries=5):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "policy-portal-indexer/1.0"})
            with urllib.request.urlopen(req, timeout=180, context=CTX) as r:
                return json.load(r)
        except Exception as e:  # slow government server: back off and retry
            print(f"  retry {i+1}: {e}", file=sys.stderr, flush=True)
            time.sleep(10 * (i + 1))
    raise RuntimeError("failed: " + url)


STATE_NAMES = {"Acts": "ACT", "Rule": "RULE", "Regulation": "REGULATION", "Notification": "NOTIFICATION",
               "Order": "ORDER", "Circular": "CIRCULAR", "Ordinance": "ORDINANCE"}


def scopes():
    """Central collections, plus every state's collections when STATES=1."""
    for name, uuid in COLLECTIONS.items():
        yield name, uuid, name
    if os.environ.get("STATES") == "1":
        cfg = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "indiacode_states.json")))
        for state, info in cfg.items():
            slug = re.sub(r"[^a-z0-9]+", "-", state.lower()).strip("-")
            for cname, uuid in info["collections"].items():
                if info["counts"].get(cname):
                    yield STATE_NAMES[cname], uuid, f"state-{slug}-{STATE_NAMES[cname]}"


def main():
    out_dir = sys.argv[1]
    os.makedirs(out_dir, exist_ok=True)
    only = os.environ.get("ONLY")
    for name, uuid, fname in scopes():
        if only and not any(o in fname for o in only.split(",")):
            continue
        path = os.path.join(out_dir, f"{fname}.jsonl")
        done = 0
        if os.path.exists(path):
            done = sum(1 for _ in open(path))
        page = done // 100
        with open(path, "a") as f:
            while True:
                q = urllib.parse.urlencode({"scope": uuid, "dsoType": "ITEM", "size": 100, "page": page, "sort": "dc.date.accessioned,ASC"})
                d = get(f"{API}?{q}")
                sr = d["_embedded"]["searchResult"]
                objs = sr["_embedded"]["objects"]
                for o in objs:
                    it = o["_embedded"]["indexableObject"]
                    md = {k: [x["value"] for x in v] for k, v in it["metadata"].items() if k in KEEP}
                    f.write(json.dumps({"uuid": it["uuid"], "handle": it["handle"], "collection": name, "md": md}) + "\n")
                f.flush()
                total = sr["page"]["totalElements"]
                print(f"{fname}: page {page+1}/{sr['page']['totalPages']} ({total} total)", flush=True)
                page += 1
                if page >= sr["page"]["totalPages"] or not objs:
                    break


if __name__ == "__main__":
    main()
