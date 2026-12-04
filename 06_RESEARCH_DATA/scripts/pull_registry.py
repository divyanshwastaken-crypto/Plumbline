import json, urllib.request, urllib.parse, time, os
OUT = os.path.join(os.path.dirname(__file__), "..", "data")
os.makedirs(OUT, exist_ok=True)

def q(ds, p, retries=3):
    u = f"https://data.ny.gov/resource/{ds}.json?" + urllib.parse.urlencode(p)
    for a in range(retries):
        try:
            return json.loads(urllib.request.urlopen(
                urllib.request.Request(u, headers={"User-Agent": "pw-research/1.0"}),
                timeout=180).read())
        except Exception:
            if a == retries-1: raise
            time.sleep(4*(a+1))

DS = "i4jv-zkey"
print("Pulling full contractor registry ...")
rows, off, PAGE = [], 0, 5000
while True:
    b = q(DS, {"$limit": PAGE, "$offset": off, "$order": "certificate_number"})
    rows.extend(b)
    print(f"  +{len(b)} (total {len(rows)})")
    if len(b) < PAGE: break
    off += PAGE
json.dump(rows, open(os.path.join(OUT, "registry.json"), "w"))
print("TOTAL:", len(rows))

print("\n--- risk flags across the registry ---")
flags = [
    ("outstanding wage assessments", "business_has_outstanding_wage_assessments"),
    ("debarred", "business_has_been_debarred"),
    ("final determination: labor/tax law violation", "business_has_final_determination_for_violation_of_labor_or_tax_law"),
    ("final determination: safety violation", "business_has_final_determination_safety_standard_violations"),
    ("associated with apprenticeship program", "business_is_associated_with_an_apprenticeship_program"),
    ("MWBE owned", "business_is_mwbe_owned"),
]
summary = {}
for lbl, f in flags:
    n = q(DS, {"$select": "count(*) as n", "$where": f"{f} = 'Yes'"})[0]["n"]
    summary[lbl] = int(n)
    print(f"  {lbl:48} {int(n):>7,}")
json.dump(summary, open(os.path.join(OUT, "registry_flags.json"), "w"), indent=1)

print("\n--- status ---")
print(q(DS, {"$select": "status, count(*) as n", "$group": "status", "$order": "n DESC"}))
print("\n--- top cities ---")
for r in q(DS, {"$select": "city, count(*) as n", "$group": "city", "$order": "n DESC", "$limit": 12}):
    print(f"  {r['n']:>6}  {r.get('city')}")
