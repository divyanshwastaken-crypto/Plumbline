import json, urllib.request, urllib.parse, time, os
BASE = "https://data.ny.gov/resource/w2zp-sf2x.json"
def q(params, retries=3):
    url = BASE + "?" + urllib.parse.urlencode(params)
    for a in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "pw-research/1.0"})
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read().decode())
        except Exception:
            if a == retries-1: raise
            time.sleep(3*(a+1))

print("A. Full field list on a row that HAS work_category")
r = q({"$limit":1, "$where":"work_category is not null"})
print(json.dumps(r, indent=1))

print("\nB. Rows with NULL work_category - do they have employee_id?")
r = q({"$limit":4, "$where":"work_category is null"})
print(json.dumps(r, indent=1))

print("\nC. Cross-tab: null work_category vs null employee_id")
for lbl, w in [("wc null & emp null","work_category is null and employee_id is null"),
               ("wc null & emp present","work_category is null and employee_id is not null"),
               ("wc present & emp present","work_category is not null and employee_id is not null"),
               ("wc present & emp null","work_category is not null and employee_id is null")]:
    try:
        print(f"   {lbl:<28}", q({"$select":"count(*) as n","$where":w})[0]['n'])
    except Exception as e:
        print(f"   {lbl:<28} ERR {e}")

print("\nD. Distinct project_status values")
print(q({"$select":"project_status, count(*) as n","$group":"project_status","$order":"n DESC","$limit":10}))

print("\nE. Distinct job_title values")
print(q({"$select":"job_title, count(*) as n","$group":"job_title","$order":"n DESC","$limit":10}))

print("\nF. Top work categories")
wc = q({"$select":"work_category, count(*) as n","$group":"work_category","$order":"n DESC","$limit":25})
for x in wc: print(f"   {x['n']:>8}  {x['work_category']}")
