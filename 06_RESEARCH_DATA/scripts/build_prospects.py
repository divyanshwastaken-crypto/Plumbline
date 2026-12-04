"""
Join NYSDOL Contractor Registry (contact + compliance flags) to Certified Payroll
filings (activity + staleness) and produce a scored, tiered prospect list.

Both inputs are public NY Open Data. Output contains BUSINESS contact data only
(business name, business address, business phone) -- no personal data.

IMPORTANT INTERPRETATION NOTE
A "stale" project means: the state lists the project as Active, its own recorded
end date is still in the future, and the last certified-payroll week on file is
more than 44 days old. That is a RISK SIGNAL to verify, not a finding of
violation. Projects can be paused, closed late, or mis-dated in the state's own
records (the dataset explicitly warns project attributes may be inaccurate).
Outreach copy must never accuse a company of violating the law.
"""
import csv, json, os, re, datetime as dt
from collections import defaultdict

HERE = os.path.dirname(__file__)
DATA = os.path.join(HERE, "..", "data")
OUT = os.path.join(HERE, "..", "deliverables")
os.makedirs(OUT, exist_ok=True)
TODAY = dt.date(2026, 11, 11)

SUFFIX = r"\b(incorporated|inc|llc|l l c|ltd|limited|corp|corporation|co|company|lp|llp|pllc|pc)\b"


def norm(name: str) -> str:
    s = (name or "").lower().strip()
    s = s.replace("&", " and ")
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    s = re.sub(SUFFIX, " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


registry = json.load(open(os.path.join(DATA, "registry.json")))
leads = json.load(open(os.path.join(DATA, "leads.json")))
projects = json.load(open(os.path.join(DATA, "projects_enriched.json")))

lead_by_norm = {norm(l["account"]): l for l in leads}

# index projects by account for evidence strings
proj_by_acct = defaultdict(list)
for p in projects:
    proj_by_acct[p["account"]].append(p)

rows = []
matched = 0
for r in registry:
    name = r.get("business_name", "")
    key = norm(name)
    l = lead_by_norm.get(key)
    if l is None:
        # try DBA
        l = lead_by_norm.get(norm(r.get("dba_name", "")))
    if l:
        matched += 1

    debarred = r.get("business_has_been_debarred") == "Yes"
    wage_assess = r.get("business_has_outstanding_wage_assessments") == "Yes"
    labor_viol = r.get("business_has_final_determination_for_violation_of_labor_or_tax_law") == "Yes"
    apprentice_prog = r.get("business_is_associated_with_an_apprenticeship_program") == "Yes"

    running = l["running"] if l else 0
    stale = l["stale_projects"] if l else 0
    exposure = l["exposure"] if l else 0
    total_projects = l["projects"] if l else 0
    records = l["records"] if l else 0
    last_activity = l["last_activity"] if l else ""

    # ---- tiering ----
    if debarred:
        tier, why = "EXCLUDE", "Debarred — cannot bid public work; do not prospect."
    elif wage_assess or labor_viol:
        tier = "T1-acute"
        why = ("State records show an outstanding wage assessment"
               if wage_assess else "") + \
              (" / " if wage_assess and labor_viol else "") + \
              ("a final determination for a labor or tax law violation" if labor_viol else "")
        why += ". Already carries documented prevailing-wage cost."
    elif stale > 0:
        tier = "T1-acute"
        why = (f"{stale} project(s) listed Active with a future end date but no certified "
               f"payroll week on file for 45+ days. Verify before contacting.")
    elif running >= 10:
        tier = "T2-high-load"
        why = f"{running} concurrent active projects — highest weekly reporting toil."
    elif records > 0:
        tier = "T3-active-filer"
        why = f"Files certified payroll ({records} records, {total_projects} projects)."
    else:
        tier = "T4-registered-not-filing"
        why = ("Registered for public work but no certified payroll found in the 2026 "
               "portal data. Either not yet on covered work, or not yet filing.")

    # ---- score ----
    score = 0
    score += 40 if wage_assess else 0
    score += 30 if labor_viol else 0
    score += min(30, stale * 3)
    score += min(25, running)
    score += min(10, total_projects // 10)
    score += 5 if apprentice_prog else 0
    if debarred:
        score = 0

    # evidence: worst stale project
    ev = ""
    if l and l.get("stale_examples"):
        p = l["stale_examples"][0]
        ev = (f"PRC {p['prc']} ({p.get('city') or 'NY'}), state end date {p['proj_end']}, "
              f"last payroll week on file {p['last_week']} ({p['stale_days']} days)")

    rows.append({
        "tier": tier, "score": score,
        "business_name": name, "dba_name": r.get("dba_name", ""),
        "certificate_number": r.get("certificate_number", ""),
        "address": r.get("address", ""), "city": r.get("city", ""),
        "state": r.get("state", ""), "zip_code": r.get("zip_code", ""),
        "phone": r.get("phone", ""),
        "business_type": r.get("business_type", ""),
        "mwbe": r.get("business_is_mwbe_owned", ""),
        "registry_status": r.get("status", ""),
        "cert_expiration": (r.get("expiration_date") or "")[:10],
        "outstanding_wage_assessment": r.get("business_has_outstanding_wage_assessments", ""),
        "prior_labor_tax_determination": r.get("business_has_final_determination_for_violation_of_labor_or_tax_law", ""),
        "debarred": r.get("business_has_been_debarred", ""),
        "apprenticeship_program": r.get("business_is_associated_with_an_apprenticeship_program", ""),
        "matched_filing_account": l["account"] if l else "",
        "active_projects": running, "total_projects": total_projects,
        "stale_projects": stale, "payroll_records_2026": records,
        "last_filing_week": last_activity,
        "estimated_filing_penalty_exposure": exposure,
        "tier_rationale": why, "evidence_example": ev,
        "data_as_of": TODAY.isoformat(),
    })

rows.sort(key=lambda x: (-x["score"], -x["stale_projects"], -x["active_projects"]))
path = os.path.join(OUT, "prospects.csv")
with open(path, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)

counts = defaultdict(int)
for r in rows:
    counts[r["tier"]] += 1
print(f"registry rows           : {len(registry):,}")
print(f"matched to filing data  : {matched:,}")
print(f"prospects written       : {len(rows):,} -> {path}")
print("\nTIER COUNTS")
for k in sorted(counts):
    print(f"  {k:28} {counts[k]:>7,}")
print("\nTOP 25 PROSPECTS")
for r in rows[:25]:
    print(f"  {r['score']:>3} {r['tier']:26} {r['business_name'][:44]:46} "
          f"run={r['active_projects']:>4} stale={r['stale_projects']:>3} {r['city'][:18]}")

json.dump({"tiers": dict(counts), "matched": matched, "total": len(rows)},
          open(os.path.join(DATA, "prospect_summary.json"), "w"), indent=1)
