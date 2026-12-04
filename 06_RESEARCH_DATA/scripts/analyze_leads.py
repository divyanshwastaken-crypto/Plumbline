import json, os, datetime as dt
from collections import defaultdict

HERE = os.path.dirname(__file__)
OUT = os.path.join(HERE, "..", "data")
TODAY = dt.date(2026, 11, 11)
GRACE = 14
CADENCE = 30
PENALTY_PER_DAY = 100

def d(s):
    if not s or s == "None": return None
    return dt.date.fromisoformat(s[:10])

rows = json.load(open(os.path.join(OUT, "projects.json")))
print("project groups:", len(rows))

projects = []
for r in rows:
    lw, ps, pe = d(r.get("last_week")), d(r.get("proj_start")), d(r.get("proj_end"))
    if not lw: continue
    stale = (TODAY - lw).days
    running = (pe is not None and pe >= TODAY)
    # overdue only counted for projects that are still running per their own end date
    overdue_days = max(0, stale - CADENCE - GRACE) if running else 0
    projects.append({
        "account": r["account"], "prc": r["prc_number"], "status": r.get("project_status"),
        "first_week": str(d(r.get("first_week"))), "last_week": str(lw),
        "proj_start": str(ps), "proj_end": str(pe),
        "weeks_reported": int(r["weeks_reported"]), "records": int(r["records"]),
        "city": r.get("city"), "jurisdiction": r.get("jurisdiction"),
        "stale_days": stale, "running": running, "overdue_days": overdue_days,
        "exposure": overdue_days * PENALTY_PER_DAY,
    })

json.dump(projects, open(os.path.join(OUT, "projects_enriched.json"), "w"))

running = [p for p in projects if p["running"] and p["status"] == "Active"]
print("active & still-running projects:", len(running))
tiers = {">44d stale": 0, ">60d stale": 0, ">90d stale": 0, ">180d stale": 0}
for p in running:
    for k, thr in [(">44d stale",44),(">60d stale",60),(">90d stale",90),(">180d stale",180)]:
        if p["stale_days"] > thr: tiers[k] += 1
print("staleness distribution (active, still-running):", tiers)
print("total theoretical exposure:", f"${sum(p['exposure'] for p in running):,}")

# ---- roll up to contractor level ----
acct = defaultdict(lambda: {"projects":0,"running":0,"stale_projects":0,"records":0,
                            "exposure":0,"worst_stale":0,"cities":set(),"jurs":set(),
                            "last_activity":None,"stale_examples":[]})
for p in projects:
    a = acct[p["account"]]
    a["projects"] += 1
    a["records"] += p["records"]
    if p["city"] and p["city"] != "None": a["cities"].add(p["city"])
    if p["jurisdiction"] and p["jurisdiction"] != "None": a["jurs"].add(p["jurisdiction"])
    if a["last_activity"] is None or p["last_week"] > a["last_activity"]:
        a["last_activity"] = p["last_week"]
    if p["running"] and p["status"] == "Active":
        a["running"] += 1
        if p["stale_days"] > 44:
            a["stale_projects"] += 1
            a["exposure"] += p["exposure"]
            a["worst_stale"] = max(a["worst_stale"], p["stale_days"])
            a["stale_examples"].append(p)

leads = []
for name, a in acct.items():
    a["stale_examples"] = sorted(a["stale_examples"], key=lambda x: -x["exposure"])[:4]
    leads.append({"account": name, **{k:(sorted(v) if isinstance(v,set) else v) for k,v in a.items()}})

leads.sort(key=lambda x: (-x["exposure"], -x["stale_projects"], -x["records"]))
json.dump(leads, open(os.path.join(OUT, "leads.json"), "w"), indent=1)

qualified = [l for l in leads if l["stale_projects"] > 0]
print("\n=== QUALIFIED LEADS (>=1 stale running project) ===", len(qualified))
print(f"{'exposure':>12} {'stale':>6} {'run':>5} {'proj':>6} {'recs':>8}  account")
for l in leads[:30]:
    print(f"${l['exposure']:>11,} {l['stale_projects']:>6} {l['running']:>5} {l['projects']:>6} {l['records']:>8}  {l['account'][:52]}")

print("\n=== MULTI-PROJECT / HIGH-COMPLEXITY (many concurrent projects) ===")
complex_leads = sorted([l for l in leads if l["running"]>=10], key=lambda x:-x["running"])
for l in complex_leads[:20]:
    print(f"  running={l['running']:>4} total={l['projects']:>5} stale={l['stale_projects']:>3}  {l['account'][:55]}")
print("\ncount with >=10 running projects:", len(complex_leads))
print("count with >=3 running projects:", len([l for l in leads if l['running']>=3]))
