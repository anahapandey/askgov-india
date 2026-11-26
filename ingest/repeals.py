"""Find Acts that have been repealed, using the repeal sections of in-force central Acts.

A document is marked "Repealed" only when BOTH are true:
  1. an in-force central Act names it in a section whose text says it is "hereby repealed", and
  2. India Code no longer lists it as an in-force central Act.
The repealing Act and section are recorded on the document so visitors can check.

Usage: SUPABASE_URL=... SUPABASE_ANON_KEY=... INGEST_TOKEN=... python3 repeals.py
"""
import json, os, re, ssl, sys, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import load_indiacode as L

CTX = ssl.create_default_context(cafile=os.environ.get("CA_BUNDLE") or None)
NAME = re.compile(r"\b(?:the\s+)?([A-Z][A-Za-z().,'’&\- ]{3,140}?(?:Act|Code|Ordinance|Regulation)s?,?\s*(?:\(\d+ of \d{4}\)\s*)?\d{4})")
REPEAL = re.compile(r"hereby repealed|are repealed|is repealed|shall stand repealed", re.I)


def norm(t):
    return re.sub(r"[^a-z0-9]+", "", re.sub(r"^\s*the\s+", "", (t or "").lower()))


def fetch(path):
    url = L.env("SUPABASE_URL").rstrip("/") + "/rest/v1/" + path
    req = urllib.request.Request(url, headers={"apikey": L.env("SUPABASE_ANON_KEY"), "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=300, context=CTX) as r:
        return json.load(r)


def main():
    secs = fetch("policy_sections?select=policy_id,section_number,body,official_url&heading=ilike.*repeal*&jurisdiction=eq.Central&limit=5000")
    acts = fetch("policies?select=policy_id,title,status&jurisdiction=eq.Central&instrument_type=eq.Act&limit=5000")
    titles = {a["policy_id"]: a["title"] for a in acts}
    in_force = {norm(a["title"]) for a in acts if a["status"] != "Repealed"}
    rows = {}
    for s in secs:
        body = s.get("body") or ""
        if not REPEAL.search(body):
            continue
        for m in NAME.finditer(body):
            n = re.sub(r"^(?:and|or|of|namely|the|following)\s+", "", re.sub(r"\s+", " ", m.group(1)).strip(" ,."), flags=re.I)
            k = norm(n)
            if len(k) < 10 or k in in_force:
                continue  # still in force centrally (e.g. General Clauses Act cited in savings clauses)
            rows.setdefault(k, {"repealed_name": n, "repealed_by_id": s["policy_id"], "repealed_by_title": titles.get(s["policy_id"], s["policy_id"]),
                                "section_number": s["section_number"], "section_url": s["official_url"]})
    print("repealed names found:", len(rows))
    rows = list(rows.values())
    for i in range(0, len(rows), 200):
        L.rpc("ingest_repeal_rows", {"token": L.env("INGEST_TOKEN"), "rows": rows[i:i + 200]})
    print("documents newly marked repealed:", L.rpc("apply_repeals", {"token": L.env("INGEST_TOKEN")}))


if __name__ == "__main__":
    main()
