"""
Ingest messy payroll / timesheet exports and normalize them.

Reality this models: contractors keep HOURS in one system (field time app,
Excel, Procore, Busybusy) and MONEY in another (QBO, ADP, Paychex, Gusto).
Certified payroll requires them joined, per employee, per classification,
per day. Doing that join by hand every week is the toil we remove.
"""
from __future__ import annotations
import csv, re, datetime as dt
from dataclasses import dataclass, field
from decimal import Decimal

D = Decimal


_ABBREV = {
    "hrs": "hours", "hr": "hours", "h": "hours",
    "amt": "amount", "no": "number", "num": "number",
    "wk": "week", "wkd": "week", "end": "ending",
    "reg": "regular", "ot": "overtime", "st": "standard",
    "emp": "employee", "ss": "socialsecurity",
    "addr": "address", "qty": "quantity",
}


def _norm(s: str) -> str:
    """Normalize a header: lowercase, expand domain abbreviations, strip punctuation.

    'Reg Hrs' and 'Regular Hours' must collapse to the same key -- missing this
    is the classic silent-failure mode where hours ingest as zero.
    """
    s = (s or "").lower()
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    toks = [_ABBREV.get(t, t) for t in s.split()]
    return "".join(toks)


# Synonym table: every header we've seen in the wild -> canonical field.
HEADER_ALIASES = {
    "employee": "employee_name", "employeename": "employee_name", "name": "employee_name",
    "worker": "employee_name", "fullname": "employee_name", "empname": "employee_name",
    "empid": "employee_id", "employeeid": "employee_id", "id": "employee_id",
    "employee": "employee_name", "payrollid": "employee_id", "empno": "employee_id",
    "workdate": "work_date", "date": "work_date", "day": "work_date",
    "labordate": "work_date", "entrydate": "work_date",
    "jobcode": "job_code", "class": "job_code", "classification": "job_code",
    "tradecode": "job_code", "costcode": "job_code", "workclass": "job_code",
    "payclass": "job_code", "craft": "job_code",
    "reghours": "st_hours", "regularhours": "st_hours",
    "sthours": "st_hours", "standardtimehours": "st_hours", "standard": "st_hours",
    "reg": "st_hours", "regular": "st_hours", "straighttime": "st_hours",
    "hours": "st_hours",
    "othours": "ot_hours", "overtime": "ot_hours",
    "overtimehours": "ot_hours", "ovrtime": "ot_hours",
    "overtimerate": "ot_rate", "overtimehourlyrate": "ot_rate",
    "overtimepayrate": "ot_rate",
    "prc": "prc", "prcnumber": "prc", "prcno": "prc", "project": "prc",
    "projectnumber": "prc", "casenumber": "prc", "prevailingratecase": "prc",
    "weekending": "week_ending", "weekendingdate": "week_ending",
    "periodend": "week_ending", "payperiodend": "week_ending", "we": "week_ending",
    "gross": "gross", "grosstotal": "gross", "grossearnings": "gross",
    "totalgross": "gross", "grosspay": "gross",
    "net": "net", "netpay": "net", "netwages": "net", "takehome": "net",
    "fedtax": "fed_tax", "federal": "fed_tax", "federalincometax": "fed_tax",
    "fit": "fed_tax", "federalwithholding": "fed_tax",
    "statetax": "state_tax", "statetaxes": "state_tax", "sit": "state_tax",
    "statewithholding": "state_tax", "nytax": "state_tax",
    "fica": "fica", "socialsecurity": "fica_ss", "medicare": "fica_med",
    "sdi": "ded_sdi", "disability": "ded_sdi", "pfl": "ded_pfl",
    "uniondues": "ded_union", "dues": "ded_union",
    "401k": "ded_401k", "retirementdeduction": "ded_401k",
    "garnishment": "ded_garnish", "childsupport": "ded_garnish",
    "healthdeduction": "ded_health", "dental": "ded_dental",
    "vision": "ded_vision", "lifeinsurance": "ded_life",
    "other": "ded_other", "miscdeduction": "ded_other",
    "baserate": "base_rate", "rate": "base_rate", "hourlyrate": "base_rate",
    "payrate": "base_rate", "basehourlyrate": "base_rate",
    "health": "health_rate", "healthrate": "health_rate", "hw": "health_rate",
    "healthwelfare": "health_rate", "medical": "health_rate",
    "pension": "pension_rate", "pensionrate": "pension_rate", "retirement": "pension_rate",
    "vacation": "vacation_rate", "vacationrate": "vacation_rate",
    "vac": "vacation_rate", "vacationholiday": "vacation_rate",
    "training": "training_rate", "apprenticeship": "training_rate",
    "apprenticetraining": "training_rate", "trainingrate": "training_rate",
    "apprentice": "apprentice", "registeredapprentice": "apprentice",
    "nysapprentice": "apprentice", "isapprentice": "apprentice",
    "ssn4": "ssn_last4", "ssnlast4": "ssn_last4", "last4": "ssn_last4",
    "ssn": "ssn_last4", "ssnlastfour": "ssn_last4",
    "dob": "dob", "dateofbirth": "dob", "birthdate": "dob",
    "address": "address1", "addr": "address1", "street": "address1",
    "address1": "address1", "streetaddress": "address1",
    "address2": "address2", "addr2": "address2", "apt": "address2", "unit": "address2",
    "city": "city", "town": "city",
    "stateabbr": "state_name", "employeestate": "state_name", "state": "state_name",
    "workerstate": "state_name", "residentstate": "state_name",
    "zip": "postal_code", "zipcode": "postal_code", "postal": "postal_code",
    "postalcode": "postal_code", "zip4": "postal_ext",
}

STATE_NAMES = {
    "NY": "New York", "NJ": "New Jersey", "CT": "Connecticut", "PA": "Pennsylvania",
    "MA": "Massachusetts", "VT": "Vermont", "NH": "New Hampshire", "RI": "Rhode Island",
    "ME": "Maine", "DE": "Delaware", "MD": "Maryland", "OH": "Ohio", "FL": "Florida",
    "CA": "California", "TX": "Texas", "IL": "Illinois", "GA": "Georgia", "NC": "North Carolina",
}


def map_headers(headers: list[str]) -> tuple[dict, list]:
    """Return {original_header: canonical}, plus unmapped headers."""
    mapping, unmapped = {}, []
    for h in headers:
        key = _norm(h)
        if key in HEADER_ALIASES:
            mapping[h] = HEADER_ALIASES[key]
        else:
            # fuzzy: token containment against alias keys
            best = None
            for alias, canon in HEADER_ALIASES.items():
                if len(alias) >= 4 and (alias in key or key in alias):
                    # A rate/amount column must never be read as hours: "Overtime
                    # Rate" contains the alias "overtime" but is not hours.
                    if (("rate" in key or "amount" in key)
                            and "rate" not in alias and "amount" not in alias):
                        continue
                    if best is None or len(alias) > len(best[0]):
                        best = (alias, canon)
            if best:
                mapping[h] = best[1]
            else:
                unmapped.append(h)
    return mapping, unmapped


def parse_date(s: str) -> dt.date | None:
    s = (s or "").strip()
    if not s:
        return None
    s = s.split("T")[0].split(" ")[0]
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%d-%b-%Y", "%m-%d-%Y", "%Y/%m/%d"):
        try:
            return dt.datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def parse_num(s) -> Decimal:
    if s is None:
        return D("0")
    s = str(s).strip().replace("$", "").replace(",", "")
    if s in ("", "-", "None", "null", "N/A", "n/a"):
        return D("0")
    neg = s.startswith("(") and s.endswith(")")
    if neg:
        s = s[1:-1]
    try:
        v = D(s)
    except Exception:
        return D("0")
    return -v if neg else v


def parse_bool(s) -> bool:
    return str(s).strip().lower() in ("y", "yes", "true", "1", "t", "apprentice", "a")


def read_csv(path: str) -> tuple[list[dict], dict, list]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        rdr = csv.DictReader(f)
        headers = rdr.fieldnames or []
        mapping, unmapped = map_headers(headers)
        rows = []
        for raw in rdr:
            row = {}
            for orig, val in raw.items():
                if orig in mapping:
                    row[mapping[orig]] = (val or "").strip()
            if any(v for v in row.values()):
                rows.append(row)
    return rows, mapping, unmapped


@dataclass
class DayEntry:
    work_date: dt.date
    job_code: str
    st_hours: Decimal
    ot_hours: Decimal
    prc: str


@dataclass
class EmployeeWeek:
    employee_id: str
    employee_name: str
    week_ending: dt.date
    ssn_last4: str = ""
    dob: str = ""
    apprentice: bool = False
    address1: str = ""
    address2: str = ""
    city: str = ""
    state_name: str = "New York"
    postal_code: str = ""
    postal_ext: str = ""
    base_rate: Decimal = D("0")
    ot_rate: Decimal | None = None   # actual overtime rate, only if the register has one
    gross: Decimal = D("0")
    net: Decimal = D("0")
    deductions: dict = field(default_factory=dict)
    supplements: dict = field(default_factory=dict)  # canonical type -> hourly rate
    days: list[DayEntry] = field(default_factory=list)
    source_rows: list = field(default_factory=list)

    @property
    def first_name(self):
        p = self.employee_name.replace(",", " ").split()
        return p[0] if p else ""

    @property
    def middle_name(self):
        p = self.employee_name.replace(",", " ").split()
        return " ".join(p[1:-1]) if len(p) > 2 else ""

    @property
    def last_name(self):
        p = self.employee_name.replace(",", " ").split()
        return p[-1] if len(p) > 1 else ""

    def total_hours(self):
        st = sum((d.st_hours for d in self.days), D("0"))
        ot = sum((d.ot_hours for d in self.days), D("0"))
        return st, ot


SUPP_CANON = {
    "health_rate": "Health/Welfare",
    "pension_rate": "Pension",
    "vacation_rate": "Vacation/Holiday",
    "training_rate": "Apprenticeship/Training",
}

# Every withholding column we recognize -> the label printed on the certified
# payroll. Capturing ALL of them (not just fed/state) is what makes the
# gross - deductions = net tie-out actually reconcile.
DEDUCTION_LABELS = {
    "fed_tax": "Federal Tax",
    "state_tax": "State Tax",
    "fica": "FICA",
    "fica_ss": "Social Security",
    "fica_med": "Medicare",
    "ded_sdi": "State Disability",
    "ded_pfl": "Paid Family Leave",
    "ded_union": "Union Dues",
    "ded_401k": "401(k)",
    "ded_garnish": "Garnishment",
    "ded_health": "Health Insurance (employee share)",
    "ded_dental": "Dental",
    "ded_vision": "Vision",
    "ded_life": "Life Insurance",
    "ded_other": "Other Deduction",
}


def load(timesheet_path: str, register_path: str):
    """Join timesheets (hours) to payroll register (money) into EmployeeWeeks."""
    ts, ts_map, ts_unmapped = read_csv(timesheet_path)
    rg, rg_map, rg_unmapped = read_csv(register_path)

    weeks: dict[tuple, EmployeeWeek] = {}
    issues = []

    for r in rg:
        we = parse_date(r.get("week_ending", ""))
        eid = r.get("employee_id", "")
        if not we or not eid:
            issues.append(f"Register row skipped (missing employee_id or week_ending): {r}")
            continue
        k = (eid, we)
        ew = EmployeeWeek(
            employee_id=eid, employee_name=r.get("employee_name", ""), week_ending=we,
            ssn_last4=re.sub(r"\D", "", r.get("ssn_last4", ""))[-4:],
            dob=r.get("dob", ""), apprentice=parse_bool(r.get("apprentice", "")),
            address1=r.get("address1", ""), address2=r.get("address2", ""),
            city=r.get("city", ""),
            state_name=STATE_NAMES.get(r.get("state_name", "").upper(),
                                       r.get("state_name", "") or "New York"),
            postal_code=re.sub(r"\D", "", r.get("postal_code", ""))[:5],
            postal_ext=re.sub(r"\D", "", r.get("postal_ext", ""))[:4],
            base_rate=parse_num(r.get("base_rate")),
            ot_rate=(parse_num(r.get("ot_rate")) if (r.get("ot_rate") or "").strip() else None),
            gross=parse_num(r.get("gross")), net=parse_num(r.get("net")),
        )
        for f_, label in DEDUCTION_LABELS.items():
            v = parse_num(r.get(f_))
            if v:
                ew.deductions[label] = ew.deductions.get(label, D("0")) + v
        for f_, canon in SUPP_CANON.items():
            v = parse_num(r.get(f_))
            if v:
                ew.supplements[canon] = v
        weeks[k] = ew

    orphan_hours = []
    for r in ts:
        eid = r.get("employee_id", "")
        wd = parse_date(r.get("work_date", ""))
        if not eid or not wd:
            issues.append(f"Timesheet row skipped (missing employee_id or work_date): {r}")
            continue
        # attach to the register week that contains this work date
        target = None
        for (rid, we), ew in weeks.items():
            if rid == eid and we - dt.timedelta(days=6) <= wd <= we:
                target = ew
                break
        if target is None:
            orphan_hours.append((eid, str(wd), r.get("job_code", "")))
            continue
        target.days.append(DayEntry(
            work_date=wd, job_code=r.get("job_code", ""),
            st_hours=parse_num(r.get("st_hours")), ot_hours=parse_num(r.get("ot_hours")),
            prc=r.get("prc", "")))
        target.source_rows.append(r)

    for ew in weeks.values():
        ew.days.sort(key=lambda d: d.work_date)

    meta = {"timesheet_headers": ts_map, "register_headers": rg_map,
            "unmapped_timesheet": ts_unmapped, "unmapped_register": rg_unmapped,
            "issues": issues, "orphan_hours": orphan_hours}
    return list(weeks.values()), meta
