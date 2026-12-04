import json, urllib.request, urllib.parse, time, os

BASE = "https://data.ny.gov/resource/w2zp-sf2x.json"
OUT = os.path.join(os.path.dirname(__file__), "..", "data")
os.makedirs(OUT, exist_ok=True)

def q(params, retries=3):
    url = BASE + "?" + urllib.parse.urlencode(params)
    for a in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "pw-research/1.0", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read().decode())
        except Exception as e:
            if a == retries - 1:
                raise
            time.sleep(3 * (a + 1))

def save(name, obj):
    p = os.path.join(OUT, name)
    with open(p, "w") as f:
        json.dump(obj, f, indent=1)
    print(f"  saved {name} ({len(obj) if isinstance(obj,list) else 'obj'})")

print("1. Top accounts by filing volume")
top = q({"$select": "account, count(*) as records, count(distinct prc_number) as projects",
         "$group": "account", "$order": "records DESC", "$limit": 300})
save("top_accounts.json", top)
for r in top[:15]:
    print(f"   {r['records']:>7}  proj={r['projects']:>3}  {r['account']}")

print("\n2. Records with missing core fields (incomplete filings)")
for label, where in [
    ("no work_category", "work_category is null"),
    ("no st_hours", "st_total_hours is null"),
    ("no wages", "wages is null"),
    ("zero wages", "wages = 0"),
    ("no ot_rate", "ot_hourly_rate is null"),
]:
    n = q({"$select": "count(*) as n", "$where": where})
    print(f"   {label:<20} {n[0]['n']:>10}")

print("\n3. Monthly filing volume 2026")
monthly = q({"$select": "date_extract_y(week_ending_date) as yr, date_extract_m(week_ending_date) as mo, count(*) as n",
             "$group": "yr, mo", "$order": "yr, mo", "$limit": 50})
save("monthly.json", monthly)
for r in monthly:
    print(f"   {r['yr']}-{int(r['mo']):02d}  {r['n']:>9}")

print("\n4. Jurisdiction distribution (top awarding bodies)")
jur = q({"$select": "department_of_jurisdiction, count(*) as n, count(distinct account) as contractors",
         "$group": "department_of_jurisdiction", "$order": "n DESC", "$limit": 40})
save("jurisdictions.json", jur)
for r in jur[:15]:
    print(f"   {r['n']:>8} rows / {r['contractors']:>5} contractors  {r['department_of_jurisdiction']}")

print("\n5. City distribution")
cities = q({"$select": "project_city, count(*) as n, count(distinct account) as contractors",
            "$group": "project_city", "$order": "n DESC", "$limit": 40})
save("cities.json", cities)
for r in cities[:12]:
    print(f"   {r['n']:>8} rows / {r['contractors']:>5} contractors  {r['project_city']}")
