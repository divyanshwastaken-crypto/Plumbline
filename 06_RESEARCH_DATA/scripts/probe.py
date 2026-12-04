import json, urllib.request, urllib.parse, sys

BASE = "https://data.ny.gov/resource/w2zp-sf2x.json"

def q(params):
    url = BASE + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "research/1.0", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())

if __name__ == "__main__":
    print("=== SAMPLE ROWS ===")
    rows = q({"$limit": 3})
    print(json.dumps(rows, indent=2)[:4000])
    print("\n=== TOTAL COUNT ===")
    print(q({"$select": "count(*) as n"}))
    print("\n=== DISTINCT ACCOUNTS ===")
    print(q({"$select": "count(distinct account) as accounts"}))
    print("\n=== DATE RANGE ===")
    print(q({"$select": "min(week_ending_date) as mn, max(week_ending_date) as mx"}))
