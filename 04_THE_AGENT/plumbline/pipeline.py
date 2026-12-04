"""
Plumbline agent pipeline.

    ingest -> classify -> validate -> deadline -> emit -> schema-gate -> attest

Hard guarantees:
  * No file is released while any BLOCKER or ERROR finding is open.
  * Every emitted XML is validated against NYSDOL's own published XSD.
  * Nothing is ever auto-certified. The Statement of Compliance is sworn under
    penalty of perjury by a human; the agent prepares it and stops.
"""
from __future__ import annotations
import json, os, datetime as dt
from collections import Counter, defaultdict
from decimal import Decimal

from . import ingest, nyxml, deadlines
from .classify import Classifier, llm_from_env
from .wages import WageRule, check_employee_week, AnnualizationInput

HERE = os.path.dirname(__file__)
ROOT = os.path.dirname(HERE)


def find_data(filename: str) -> str:
    """Locate a reference data file across the repo and bundled layouts."""
    candidates = [
        os.path.join(ROOT, "..", "data", filename),               # repo layout
        os.path.join(ROOT, "..", "06_RESEARCH_DATA", filename),   # bundle layout
        os.path.join(ROOT, "data", filename),                     # self-contained
    ]
    for c in candidates:
        if os.path.exists(c):
            return os.path.abspath(c)
    return os.path.abspath(candidates[0])


DEFAULT_TAXONOMY = find_data("work_categories.json")
DEFAULT_BANDS = find_data("rate_bands.json")
DEFAULT_XSD = os.path.join(ROOT, "schema", "extracted", "NYDOL_CertPayroll UPDATED.xsd")


def _dec_default(o):
    if isinstance(o, Decimal):
        return str(o)
    if isinstance(o, (dt.date, dt.datetime)):
        return o.isoformat()
    raise TypeError(str(type(o)))


def load_schedule(path: str) -> dict:
    raw = json.load(open(path))
    out = {}
    for cat, v in raw.items():
        out[cat] = WageRule(category=cat, base=Decimal(str(v["base"])),
                            supplement=Decimal(str(v["supplement"])),
                            county=v.get("county", ""),
                            project_type=v.get("project_type", "Building"))
    return out


def run(timesheet: str, register: str, projects_path: str, schedule_path: str,
        outdir: str, today: dt.date | None = None,
        taxonomy: str = DEFAULT_TAXONOMY, bands: str = DEFAULT_BANDS,
        xsd_path: str = DEFAULT_XSD, use_llm: bool = False) -> dict:
    today = today or dt.date.today()
    os.makedirs(outdir, exist_ok=True)

    projects = json.load(open(projects_path))
    pby = {p["prc"]: p for p in projects}
    schedule = load_schedule(schedule_path)
    rate_bands = {}
    if os.path.exists(bands):
        for r in json.load(open(bands)):
            if r.get("work_category"):
                rate_bands[r["work_category"]] = {
                    "n": int(r["n"]), "avg_st": r["avg_st"]}

    # 1. INGEST
    weeks, meta = ingest.load(timesheet, register)

    # 2. CLASSIFY (project-type aware)
    clf = Classifier(taxonomy)
    llm = llm_from_env() if use_llm else None
    mappings, mapping_log = {}, []
    codes = sorted({d.job_code for w in weeks for d in w.days})
    for code in codes:
        prcs = {d.prc for w in weeks for d in w.days if d.job_code == code}
        ptype = "Building"
        for prc in prcs:
            if prc in pby:
                ptype = pby[prc].get("type", "Building")
                break
        m = clf.map(code, project_type=ptype, llm=llm)
        mappings[code] = m
        mapping_log.append({"code": code, "project_type": ptype, "category": m.category,
                            "confidence": m.confidence, "status": m.status,
                            "rationale": m.rationale, "alternates": m.alternates})

    # 3. VALIDATE
    findings = []
    for w in weeks:
        findings.extend(check_employee_week(w, mappings, schedule, rate_bands))

    # 4. DEADLINES
    dprojects = []
    for p in projects:
        dprojects.append({
            "prc": p["prc"], "name": p.get("name", p["prc"]),
            "start": dt.date.fromisoformat(p["start"]),
            "end": dt.date.fromisoformat(p["end"]) if p.get("end") else None,
            "last_filed_week": (dt.date.fromisoformat(p["last_filed_week"])
                                if p.get("last_filed_week") else None),
            "weekly_contract": p.get("weekly_contract", False)})
    dstatus = deadlines.portfolio(dprojects, today)

    # 5. EMIT + 6. SCHEMA GATE
    from .xsd import Schema
    schema = Schema(xsd_path) if os.path.exists(xsd_path) else None
    emitted, schema_results, build_issues = [], [], []
    groups = defaultdict(list)
    for w in weeks:
        prcs = sorted({d.prc for d in w.days}) or ["UNKNOWN"]
        groups[(prcs[0], w.week_ending)].append(w)

    blockers = [f for f in findings if f.severity == "blocker"]
    for (prc, we), ws in sorted(groups.items()):
        basename = f"{prc}_WE_{we.isoformat()}"
        paths, issues = nyxml.generate(prc, we, ws, mappings, outdir, basename)
        build_issues.extend(issues)
        for p in paths:
            errs = schema.validate(p) if schema else ["schema file unavailable"]
            schema_results.append({"file": os.path.basename(p), "errors": errs,
                                   "valid": not errs})
            emitted.append(p)

    counts = Counter(f.severity for f in findings)
    back_wages = sum((f.dollars for f in findings if f.dollars), Decimal("0"))
    exposure = sum((d.exposure for d in dstatus), Decimal("0"))
    # Errors (underpayment, gross/hours mismatch, deduction math) hold the release
    # exactly like blockers: they are things a human must fix before certifying.
    released = (counts.get("blocker", 0) == 0
                and counts.get("error", 0) == 0
                and all(s["valid"] for s in schema_results)
                and not build_issues)

    result = {
        "generated_at": today.isoformat(),
        "contractor_weeks": len(weeks),
        "employees": len(weeks),
        "classification_mappings": mapping_log,
        "findings": [f.__dict__ for f in findings],
        "finding_counts": dict(counts),
        "back_wage_exposure": back_wages,
        "deadline_status": [d.__dict__ for d in dstatus],
        "filing_penalty_exposure": exposure,
        "emitted_files": [os.path.basename(p) for p in emitted],
        "schema_validation": schema_results,
        "build_issues": build_issues,
        "ingest_meta": {k: v for k, v in meta.items() if k != "issues"},
        "ingest_issues": meta["issues"],
        "release_gate": "RELEASED_FOR_HUMAN_ATTESTATION" if released else "HELD",
        "attestation_required": True,
        "note": ("Agent prepares and pre-flights. A human must sign the Statement of "
                 "Compliance under penalty of perjury. Nothing is auto-submitted."),
    }
    with open(os.path.join(outdir, "preflight.json"), "w") as f:
        json.dump(result, f, indent=1, default=_dec_default)
    return result
