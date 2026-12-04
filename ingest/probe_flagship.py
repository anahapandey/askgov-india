"""Dry check of selected flagship entries with the current flagship.json (no database writes)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import load_flagship as L

KEYS = ["NREGA", "Digital Communications", "Science, Technology", "Wildlife", "Tourism Policy", "AMRUT", "Electric Mobility",
        "Farmers", "Aggregator Guidelines 2025", "Drone Rules, 2021", "Civil Aviation Policy", "Fasal Bima", "Agroforestry",
        "Financial Inclusion", "Geospatial", "Electricity Policy", "NDSAP", "Pharma", "HELP", "Mineral Exploration",
        "Preference to Make in India", "Cooperation Policy", "Quantum", "Swachh Bharat"]
docs = json.load(open(os.path.join(L.HERE, "flagship.json")))["docs"]
sites, ok = {}, 0
todo = [d for d in docs if any(k in d["title"] for k in KEYS)]
for d in todo:
    url, method, why = L.confirm(d, sites)[:3]
    ok += url is not None
    print(f"{'OK ' if url else '-- '} {d['title'][:60]:<60} {method or ''} {why[:220]}", flush=True)
print(f"confirmed {ok} of {len(todo)}")
