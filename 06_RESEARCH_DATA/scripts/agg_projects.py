import json, urllib.request, urllib.parse, time, os
BASE = "https://data.ny.gov/resource/w2zp-sf2x.json"
OUT = os.path.join(os.path.dirname(__file__), "..", "data")
os.makedirs(OUT, exist_ok=True)

def q(params, retries=3):
    url = BASE + "?" + urllib.parse.urlencode(params)
    for a in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "pw-research/1.0"})
            with urllib.request.urlopen(req, timeout=180) as r:
                return json.loads(r.read().decode())
        except Exception as e:
            if a == retries-1: raise
            time.sleep(4*(a+1))

print("Aggregating per (account, prc_number) project ...")
rows = []
offset = 0
PAGE = 50000
while True:
    batch = q({
        "$select": ("account, prc_number, project_status, "
                    "min(week_ending_date) as first_week, max(week_ending_date) as last_week, "
                    "min(project_start_date) as proj_start, max(project_end_date) as proj_end, "
                    "count(distinct week_ending_date) as weeks_reported, count(*) as records, "
                    "max(project_city) as city, max(department_of_jurisdiction) as jurisdiction"),
        "$group": "account, prc_number, project_status",
        "$order": "account, prc_number",
        "$limit": PAGE, "$offset": offset})
    rows.extend(batch)
    print(f"  offset {offset}: +{len(batch)} (total {len(rows)})")
    if len(batch) < PAGE: break
    offset += PAGE
    if offset > 400000: break

with open(os.path.join(OUT,"projects.json"),"w") as f:
    json.dump(rows,f)
print("TOTAL PROJECT GROUPS:", len(rows))
print("distinct accounts:", len({r['account'] for r in rows}))
