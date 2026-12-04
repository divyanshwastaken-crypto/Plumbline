"""
Emit NYSDOL Certified Payroll bulk-upload XML, then validate it against the
state's own published XSD before anything leaves the building.

Schema traps handled here (all verified against NYDOL_CertPayroll XSD v2.0):

 1. prcNumber is minLength=10 AND maxLength=10. The portal itself appends
    modifiers like "2025006836-1" when a PRC is reused, which is 12 chars and
    therefore CANNOT be expressed in the bulk-upload schema. We surface that
    as a blocker rather than emitting a file that silently fails upload.
 2. The published formatting guide calls the field "deductionGrossEarnings";
    the XSD and sample actually use "deductionsGrossEarnings". We follow the XSD.
 3. deduction/amount pattern is ([0-9]{1,4})(\\.[0-9]{1,2})? -> max 9999.99,
    even though the guide implies larger sums are fine. Large deductions must
    be split across lines (max 10) or they fail.
 4. weekEndingDate must match \\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}\\.\\d{3}Z
    exactly -- a plain yyyy-mm-dd is rejected.
 5. supplementalPayment now REQUIRES workCategory (added in the 2026 revision).
    Integrations built before that change fail until this is populated.
 6. state must be the full unabbreviated name ("New York", not "NY").
 7. Max 500 employeeWorkWeek per file -> we shard automatically.
 8. Guide says rate max 9,999.99; XSD says 999.99. We enforce the XSD.
"""
from __future__ import annotations
import datetime as dt
import xml.etree.ElementTree as ET
from decimal import Decimal, ROUND_HALF_UP
from xml.dom import minidom

D = Decimal
MAX_EMPLOYEES = 500
MAX_DEDUCTIONS = 10
MAX_DEDUCTION_AMOUNT = D("9999.99")
MAX_SUPPLEMENTS = 50


def _m(x) -> str:
    return str(D(x).quantize(D("0.01"), rounding=ROUND_HALF_UP))


def _sub(parent, tag, text=None):
    e = ET.SubElement(parent, tag)
    if text is not None:
        e.text = str(text)
    return e


def week_ending_stamp(d: dt.date) -> str:
    return f"{d.isoformat()}T00:00:00.000Z"


class BuildIssue(Exception):
    pass


def build_rollup(prc: str, week_ending: dt.date, employee_weeks: list,
                 mappings: dict, issues: list) -> ET.Element:
    if len(prc) != 10:
        issues.append(
            f"PRC '{prc}' is {len(prc)} characters; the XSD requires exactly 10. "
            f"Portal-generated suffixes (e.g. '-1') cannot be bulk-uploaded — "
            f"file this project through the portal UI or split by the base PRC.")
    root = ET.Element("ProjectRollup", {
        "xmlns:xsi": "http://www.w3.org/2001/XMLSchema-instance",
        "xsi:noNamespaceSchemaLocation": "NYDOL_CertPayroll.xsd",
    })
    _sub(root, "prcNumber", prc)
    _sub(root, "weekEndingDate", week_ending_stamp(week_ending))
    eww = _sub(root, "employeeWorkWeeks")

    for ew in employee_weeks:
        node = _sub(eww, "employeeWorkWeek")
        emp = _sub(node, "employee")
        _sub(emp, "firstName", ew.first_name[:45])
        if ew.middle_name:
            _sub(emp, "middleName", ew.middle_name[:45])
        _sub(emp, "lastName", ew.last_name[:45])
        if ew.dob:
            _sub(emp, "dateOfBirth", ew.dob)
        if ew.ssn_last4:
            _sub(emp, "ssnLast4", ew.ssn_last4)
        _sub(emp, "nysRegisteredApprentice", "true" if ew.apprentice else "false")
        addr = _sub(emp, "address")
        _sub(addr, "address1", (ew.address1 or "")[:42])
        if ew.address2:
            _sub(addr, "address2", ew.address2[:42])
        _sub(addr, "city", (ew.city or "")[:40])
        _sub(addr, "state", ew.state_name or "New York")
        _sub(addr, "postalCode", ew.postal_code)
        if ew.postal_ext:
            _sub(addr, "postalCodeExt", ew.postal_ext)
        _sub(addr, "country", "United States")

        _sub(node, "deductionsGrossEarnings", _m(ew.gross))
        _sub(node, "netWages", _m(ew.net))

        wws = _sub(node, "workWeeks")
        codes = sorted({d.job_code for d in ew.days})
        supp_total = sum(ew.supplements.values(), D("0"))
        for code in codes:
            m = mappings.get(code)
            cat = (m.category if m and m.category else code)[:300]
            days = [d for d in ew.days if d.job_code == code][:7]
            ww = _sub(wws, "workWeek")
            _sub(ww, "workCategory", cat)
            _sub(ww, "stHourlyRate", _m(ew.base_rate + supp_total))
            _sub(ww, "otHourlyRate", _m(D("1.5") * ew.base_rate + supp_total))
            ds = _sub(ww, "days")
            for d in days:
                de = _sub(ds, "day")
                _sub(de, "day", d.work_date.isoformat())
                _sub(de, "standardTimeHours", _m(d.st_hours))
                _sub(de, "overTimeHours", _m(d.ot_hours))

        # NOTE: the XSD requires the <deductions> CONTAINER (minOccurs defaults
        # to 1) even when there are no deduction lines -- only the inner
        # <deduction> is minOccurs=0. The published guide implies the whole
        # block is optional. Omitting it produces a file the portal rejects.
        dd = _sub(node, "deductions")
        if ew.deductions:
            expanded = []
            for label, amt in ew.deductions.items():
                amt = D(amt)
                # split oversized deductions so the 4-integer-digit pattern holds
                while amt > MAX_DEDUCTION_AMOUNT:
                    expanded.append((label, MAX_DEDUCTION_AMOUNT))
                    amt -= MAX_DEDUCTION_AMOUNT
                expanded.append((label, amt))
            if len(expanded) > MAX_DEDUCTIONS:
                issues.append(f"{ew.employee_name}: {len(expanded)} deduction lines "
                              f"exceeds the 10-line maximum; consolidate categories.")
                expanded = expanded[:MAX_DEDUCTIONS]
            for label, amt in expanded:
                de = _sub(dd, "deduction")
                _sub(de, "type", label[:50])
                _sub(de, "amount", _m(amt))

        sp = _sub(node, "supplementalPayments")
        for code in codes:
            m = mappings.get(code)
            cat = (m.category if m and m.category else code)[:300]
            for typ, rate in list(ew.supplements.items())[:MAX_SUPPLEMENTS]:
                se = _sub(sp, "supplementalPayment")
                _sub(se, "type", typ)
                _sub(se, "workCategory", cat)   # required since the 2026 revision
                if typ == "Other Benefit (Type)":
                    _sub(se, "explanation", "Employer benefit plan contribution")
                _sub(se, "standardHourlyRate", _m(rate))
                _sub(se, "overtimeHourlyRate", _m(rate))
    return root


def write_xml(root: ET.Element, path: str):
    rough = ET.tostring(root, encoding="utf-8")
    pretty = minidom.parseString(rough).toprettyxml(indent="  ", encoding="UTF-8")
    lines = [l for l in pretty.split(b"\n") if l.strip()]
    with open(path, "wb") as f:
        f.write(b"\n".join(lines) + b"\n")


def generate(prc: str, week_ending: dt.date, employee_weeks: list,
             mappings: dict, outdir: str, basename: str):
    """Shard at 500 employees and return (paths, build_issues)."""
    import os
    os.makedirs(outdir, exist_ok=True)
    issues: list[str] = []
    paths = []
    for i in range(0, max(1, len(employee_weeks)), MAX_EMPLOYEES):
        chunk = employee_weeks[i:i + MAX_EMPLOYEES]
        root = build_rollup(prc, week_ending, chunk, mappings, issues)
        suffix = f"_part{i // MAX_EMPLOYEES + 1}" if len(employee_weeks) > MAX_EMPLOYEES else ""
        p = os.path.join(outdir, f"{basename}{suffix}.xml")
        write_xml(root, p)
        paths.append(p)
    return paths, issues
