"""Turn downloaded India Code records into portal rows and upload them.

Usage: SUPABASE_URL=... SUPABASE_ANON_KEY=... INGEST_TOKEN=... python3 load_indiacode.py DATA_DIR [--dry-run]
"""
import json, os, re, ssl, sys, urllib.error, urllib.request
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from classify import sectors_for

TYPE = {"ACT": "Act", "RULE": "Rules", "REGULATION": "Regulations", "NOTIFICATION": "Notification",
        "ORDER": "Order", "CIRCULAR": "Circular", "ORDINANCE": "Ordinance", "STATUTE": "Other"}
BATCH = int(os.environ.get("BATCH", "150"))
# India Code spells a few state names inconsistently; use the canonical community names.
STATE_FIX = {n.lower(): n for n in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "indiacode_states.json")))}
AI_STYLE = re.compile(r"^summary of|\(refined|key provisions|^.{0,200}objective|not found in context|based on provided context|in the query", re.I | re.S)
FIX_MINISTRY = {"Ministry of Jal Shaktri": "Ministry of Jal Shakti"}


def first(md, k):
    v = md.get(k)
    return v[0].strip() if v and v[0] and v[0].strip() not in ("", "0", "NA", "null") else None


def parse_date(s):
    if not s:
        return None
    s = s.strip()
    for rx, order in ((r"^(\d{4})-(\d{2})-(\d{2})", "ymd"), (r"^(\d{2})[-./](\d{2})[-./](\d{4})", "dmy")):
        m = re.match(rx, s)
        if m:
            a, b, c = (int(x) for x in m.groups())
            y, mo, d = (a, b, c) if order == "ymd" else (c, b, a)
            try:
                return date(y, mo, d).isoformat()
            except ValueError:
                return None
    return None


def to_row(r):
    md, coll = r["md"], r["collection"]
    state = first(md, "dc.identifier.state_name") or "CENTRAL"
    jurisdiction = "Central" if state.upper() == "CENTRAL" else STATE_FIX.get(state.strip().lower(), state.strip())
    slug = "" if jurisdiction == "Central" else re.sub(r"[^a-z0-9]+", "-", jurisdiction.lower()).strip("-") + "-"
    title = first(md, "dc.title") or first(md, "dc.identifier.rule_description")
    if not title:
        return None
    ministry = first(md, "dc.identifier.ministry_name")
    ministry = FIX_MINISTRY.get(ministry, ministry)
    if ministry and ministry.strip().upper() in ("NO MINISTRY", "STATE GOVERNMENT", "NA", "N/A", "NONE"):
        ministry = None
    if not ministry and state.upper() != "CENTRAL":
        dept = first(md, "dc.identifier.department_name")
        ministry = dept if dept and dept.strip().upper() not in ("NO DEPARTMENT", "NA", "NONE") else f"Government of {state.strip()}"
    act_id = first(md, "dc.identifier.act_id")
    rec_id = first(md, "dc.identifier.id") or r["uuid"]
    itype = TYPE[coll]
    if coll in ("RULE", "REGULATION", "NOTIFICATION", "ORDER") and re.search(r"\bamend", title, re.I):
        itype = "Amendment"
    issued = parse_date(first(md, "dc.date.issued")) or parse_date(first(md, "dc.date.enact_date"))
    year = int(issued[:4]) if issued else None
    if not year:
        y = first(md, "dc.date.act_year")
        year = int(y) if y and y.isdigit() else None
    repealed = (first(md, "dc.identifier.repealed") or "").lower() == "true"
    if coll == "ACT":
        pid = "ic-act-" + (act_id or r["uuid"])
        num = first(md, "dc.identifier.act_number")
        gazette = f"Act No. {num} of {year}" if num and year else None
        status = "Repealed" if repealed else "In force"
        abstract = first(md, "dc.description.abstract")
        # India Code's abstracts are machine-generated and sometimes describe a different law;
        # prefer the enacted long title ("An Act to ...") and only fall back to an abstract that is not AI-style.
        if abstract and AI_STYLE.search(abstract):
            abstract = None
        summary = first(md, "dc.title.long_title") or abstract
        parent = None
    else:
        pid = f"ic-{slug}{coll.lower()}-{rec_id}"
        gazette = first(md, "dc.identifier.notification_reference")
        num = None
        status = "Repealed" if repealed else "Unknown"
        summary = None
        parent = ("ic-act-" + act_id) if act_id else None
    parent_name = first(md, "dc.identifier.act_name")
    if summary:
        summary = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", summary)).strip()[:1500]
    kw = [k for k in [parent_name, first(md, "dc.identifier.department_name"), first(md, "dc.type")] if k]
    return {
        "policy_id": pid[:200],
        "title": title[:500],
        "instrument_type": itype,
        "sector_ids": sectors_for(ministry or "", f"{title} {parent_name or ''}"),
        "ministry": ministry,
        "issuing_body": first(md, "dc.identifier.department_name") or ministry,
        "gazette_ref": gazette,
        "act_number": num,
        "year": year,
        "date_issued": issued,
        "effective_date": parse_date(first(md, "dc.date.enforcement_date")),
        "status": status,
        "parent_policy_id": parent,
        "summary": summary,
        "keywords": kw,
        "official_url": f"https://indiacode.gov.in/handle/{r['handle']}",
        "trust_level": "official_listing",
        "verification": {"source": "India Code (Legislative Department, Ministry of Law and Justice)",
                         "parent_act_id": None if coll == "ACT" else act_id, "parent_act_name": parent_name,
                         "indiacode_collection": coll},
        "source_system": "indiacode",
        "source_record_id": r["uuid"],
        "jurisdiction": jurisdiction,
    }


def env(name):
    # Secrets pasted into a settings page often pick up stray spaces or line breaks.
    v = (os.environ.get(name) or "").strip()
    if not v:
        sys.exit(f"Missing setting: {name}")
    return v


def rpc(name, payload):
    url = env("SUPABASE_URL").rstrip("/") + "/rest/v1/rpc/" + name
    key = env("SUPABASE_ANON_KEY")
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST", headers={
        "apikey": key, "Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    ctx = ssl.create_default_context(cafile=os.environ.get("CA_BUNDLE") or None)
    try:
        with urllib.request.urlopen(req, timeout=300, context=ctx) as r:
            t = r.read()
            return json.loads(t) if t else None
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")[:500]
        if "unauthorized" in detail:
            detail += "\n-> INGEST_TOKEN does not match the token stored in the database. Re-copy it into the GitHub secret."
        sys.exit(f"Database call {name} failed ({e.code}): {detail}")


def post(rows):
    return rpc("ingest_policies", {"token": env("INGEST_TOKEN"), "rows": rows, "source": "indiacode"})


def main():
    data_dir = sys.argv[1]
    dry = "--dry-run" in sys.argv
    order = ["ACT", "ORDINANCE", "RULE", "REGULATION", "NOTIFICATION", "ORDER", "CIRCULAR", "STATUTE"]
    files = sorted(f[:-6] for f in os.listdir(data_dir) if f.endswith(".jsonl"))
    # parents (Acts) first, central before states
    files.sort(key=lambda f: (order.index(f.split("-")[-1]) if f.split("-")[-1] in order else 99, f.startswith("state-"), f))
    total = {"received": 0, "added": 0, "updated": 0}
    start = os.environ.get("RESUME_FROM")  # skip files until this one (for resuming a stopped upload)
    if start and start in files:
        files = files[files.index(start):]
    for coll in files:
        path = os.path.join(data_dir, f"{coll}.jsonl")
        rows, seen = [], set()
        for line in open(path):
            row = to_row(json.loads(line))
            if row and row["policy_id"] not in seen:
                seen.add(row["policy_id"])
                rows.append(row)
        print(f"{coll}: {len(rows)} rows", flush=True)
        if dry:
            print(json.dumps(rows[:2], indent=1)[:2500])
            continue
        for i in range(0, len(rows), BATCH):
            res = post(rows[i:i + BATCH])
            for k in total:
                total[k] += res.get(k, 0)
        print(f"  uploaded; running totals {total}", flush=True)
    if not dry:
        try:
            linked = rpc("relink_parents", {"token": env("INGEST_TOKEN")})
        except SystemExit as e:
            print("warning: final parent relink skipped:", e)
            linked = "skipped"
        rpc("log_ingestion", {"token": env("INGEST_TOKEN"), "source": "indiacode", "n_found": total["received"],
                                  "n_added": total["added"], "n_updated": total["updated"], "n_flagged": 0,
                                  "notes": f"parents linked: {linked}"})
        print("done", total, "parents linked:", linked)


if __name__ == "__main__":
    main()
