"""
Generate DEMO fixtures for a fictional subcontractor.

All names, SSN fragments and addresses here are invented. Wage schedule lines
are ILLUSTRATIVE placeholders, not an official PRC schedule -- in production the
schedule is loaded from the project's actual prevailing-rate case.
"""
import csv, json, os, datetime as dt
from decimal import Decimal as D

HERE = os.path.dirname(__file__)
FX = os.path.join(HERE, "fixtures")
os.makedirs(FX, exist_ok=True)

WE = dt.date(2026, 11, 8)               # Sunday
DAYS = [WE - dt.timedelta(days=i) for i in range(6, -1, -1)]  # Mon..Sun

PROJECTS = [
    {"prc": "2026001234", "name": "Bronx HS Boiler Replacement", "type": "Building",
     "county": "Bronx", "start": "2026-08-03", "end": "2026-12-18",
     "awarding_body": "NYC School Construction Authority", "weekly_contract": True,
     "last_filed_week": "2026-10-11"},
    {"prc": "2026005678", "name": "Route 9 Culvert Rehabilitation", "type": "Heavy & Highway",
     "county": "Dutchess", "start": "2026-06-15", "end": "2026-11-30",
     "awarding_body": "NYS DOT Region 8", "weekly_contract": False,
     "last_filed_week": "2026-08-30"},
    {"prc": "2026009012", "name": "Yonkers Library ADA Upgrade", "type": "Building",
     "county": "Westchester", "start": "2026-10-05", "end": "2027-02-26",
     "awarding_body": "City of Yonkers", "weekly_contract": False,
     "last_filed_week": "2026-11-01"},
]

# ILLUSTRATIVE schedule (placeholder rates for demo only)
SCHEDULE = {
    "Electrician":                          {"base": "41.75", "supplement": "26.10"},
    "Electrician - Teledata":               {"base": "35.20", "supplement": "21.40"},
    "Laborer - Building":                   {"base": "33.50", "supplement": "22.80"},
    "Carpenter - Building":                 {"base": "38.60", "supplement": "25.15"},
    "Sheetmetal - Building":                {"base": "39.10", "supplement": "27.30"},
    "Operating Engineer - Heavy & Highway": {"base": "47.90", "supplement": "29.60"},
    "Laborer - Heavy & Highway":            {"base": "34.10", "supplement": "23.40"},
}

EMP = [
    # id, name, code(s), base, health, pension, vac, apprentice, ssn4, addr, city, zip
    dict(id="E001", name="Marcus D Whitfield", codes=["ELEC-3"], base="42.00",
         health="12.50", pension="9.80", vac="4.20", app=False, ssn="4417",
         addr="1184 Tremont Ave", city="Bronx", zip="10460", pattern=[8,8,8,8,8,0,0],
         ot=[0,0,0,0,0,4,0], prc="2026001234"),
    dict(id="E002", name="Luis A Ramirez", codes=["LAB", "LAB", "LAB", "CARP", "CARP", "", ""],
         base="32.00", health="11.00", pension="8.25", vac="3.75", app=False, ssn="9082",
         addr="77 Alexander St", city="Yonkers", zip="10701", pattern=[8,8,8,8,8,0,0],
         ot=[0,0,0,0,0,0,0], prc="2026001234"),
    dict(id="E003", name="Dana R Okafor", codes=["SM-SHOP"], base="39.10",
         health="14.10", pension="10.20", vac="3.00", app=True, ssn="",
         addr="2 Canarsie Rd", city="Brooklyn", zip="1123", pattern=[8,8,8,8,8,0,0],
         ot=[0,0,2,0,0,0,0], prc="2026001234", dob="1999-04-12"),
    dict(id="E004", name="Peter S Kowalski", codes=["OPER"], base="48.00",
         health="16.00", pension="11.60", vac="2.00", app=False, ssn="3356",
         addr="412 Salt Point Tpke", city="Poughkeepsie", zip="12601",
         pattern=[10,10,10,10,0,0,0], ot=[2,2,2,2,0,0,0], prc="2026005678"),
    dict(id="E005", name="Ana M Ferreira", codes=["LV-DATA"], base="36.00",
         health="12.00", pension="8.40", vac="2.60", app=False, ssn="7741",
         addr="95 Huguenot Ave", city="New Rochelle", zip="10801",
         pattern=[8,8,8,8,8,0,0], ot=[0,0,0,0,0,0,0], prc="2026001234"),
]

ts_rows, rg_rows = [], []
expected = {}
for e in EMP:
    supp = D(e["health"]) + D(e["pension"]) + D(e["vac"])
    st_rate = D(e["base"]) + supp
    ot_rate = D("1.5") * D(e["base"]) + supp
    st_h = ot_h = D("0")
    codes = e["codes"] if isinstance(e["codes"], list) and len(e["codes"]) == 7 else [e["codes"][0]] * 7
    for i, day in enumerate(DAYS):
        code = codes[i]
        if not code:
            continue
        s, o = D(str(e["pattern"][i])), D(str(e["ot"][i]))
        if s == 0 and o == 0:
            continue
        ts_rows.append({"Employee": e["name"], "Emp ID": e["id"], "Work Date": day.strftime("%m/%d/%Y"),
                        "Job Cost Code": code, "Reg Hrs": f"{s:.2f}", "OT Hrs": f"{o:.2f}",
                        "PRC #": e["prc"]})
        st_h += s; ot_h += o
    gross = (st_h * st_rate + ot_h * ot_rate).quantize(D("0.01"))
    fed = (gross * D("0.145")).quantize(D("0.01"))
    state = (gross * D("0.052")).quantize(D("0.01"))
    fica = (gross * D("0.0765")).quantize(D("0.01"))
    net = gross - fed - state - fica
    expected[e["id"]] = {"st": str(st_h), "ot": str(ot_h), "st_rate": str(st_rate),
                         "ot_rate": str(ot_rate), "gross": str(gross), "net": str(net)}
    rg_rows.append({"Employee Name": e["name"], "Emp ID": e["id"],
                    "Week Ending": WE.strftime("%m/%d/%Y"),
                    "SSN (last 4)": e["ssn"], "DOB": e.get("dob", ""),
                    "Registered Apprentice": "Y" if e["app"] else "N",
                    "Address": e["addr"], "City": e["city"], "State": "NY", "Zip": e["zip"],
                    "Base Rate": e["base"], "Health/Welfare": e["health"],
                    "Pension": e["pension"], "Vacation/Holiday": e["vac"],
                    "Gross Earnings": f"{gross:.2f}", "Federal Tax": f"{fed:.2f}",
                    "State Tax": f"{state:.2f}", "FICA": f"{fica:.2f}",
                    "Net Pay": f"{net:.2f}"})

# --- deliberate, realistic defects (this is what the agent should catch) ---
# E002: paid below the Laborer - Building schedule base (33.50 vs 32.00) -> back wages
# E003: missing SSN last-4 AND a 4-digit zip -> upload blockers
# E004: register gross keyed $400 too high -> hours/rates vs register tie-out failure
for r in rg_rows:
    if r["Emp ID"] == "E004":
        r["Gross Earnings"] = f"{D(r['Gross Earnings']) + D('400.00'):.2f}"
# E005: net pay doesn't reconcile (missing deduction line)
for r in rg_rows:
    if r["Emp ID"] == "E005":
        r["Net Pay"] = f"{D(r['Net Pay']) + D('85.00'):.2f}"

with open(os.path.join(FX, "timesheets.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(ts_rows[0].keys())); w.writeheader(); w.writerows(ts_rows)
with open(os.path.join(FX, "payroll_register.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rg_rows[0].keys())); w.writeheader(); w.writerows(rg_rows)
json.dump(PROJECTS, open(os.path.join(FX, "projects.json"), "w"), indent=1)
json.dump(SCHEDULE, open(os.path.join(FX, "wage_schedule.json"), "w"), indent=1)
json.dump(expected, open(os.path.join(FX, "expected.json"), "w"), indent=1)

print("fixtures written:", os.listdir(FX))
print(json.dumps(expected, indent=1))
