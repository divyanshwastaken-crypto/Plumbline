"""
Prevailing-wage compliance math. Deterministic on purpose.

Design rule: an LLM may propose a *classification*, but it must never compute a
wage, an overtime premium, a supplement credit, or a penalty. Those are decimal
arithmetic with legal consequences, so they live here in plain, auditable code.

The overtime subtlety that breaks naive tools
---------------------------------------------
NY contractors report rates under two legitimate conventions:

  A) supplements folded into the reported rate:
        ST = base + supp        OT = 1.5*base + supp
        => OT - ST == 0.5*base

  B) supplements reported separately (paid into funds per hour):
        ST = base               OT = 1.5*base
        => OT == 1.5*ST

Under convention B, OT is *lower* than ST whenever supplements exceed half the
base rate -- which is normal for union trades. We verified this against NYSDOL's
public filings: ~188,000 filed rows have OT < ST and the overwhelming majority
are convention B, NOT errors. A tool that asserts "OT must be 1.5x ST" produces
mass false positives and destroys trust on day one. We accept either convention
and only flag rows consistent with neither.
"""
from __future__ import annotations
import datetime as dt
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP

D = Decimal
CENT = D("0.01")
TOL = D("0.02")          # rounding tolerance
HARD_RATE_CEILING = D("200")   # above this, an hourly rate is a unit error


def money(x) -> Decimal:
    return D(x).quantize(CENT, rounding=ROUND_HALF_UP)


@dataclass
class Finding:
    severity: str      # blocker | error | warning | info
    code: str
    employee: str
    message: str
    fix: str
    dollars: Decimal | None = None


@dataclass
class WageRule:
    """One line of a project's PRC wage schedule."""
    category: str
    base: Decimal
    supplement: Decimal
    county: str = ""
    project_type: str = "Building"
    effective: str = ""

    @property
    def st_total(self):
        return self.base + self.supplement


@dataclass
class AnnualizationInput:
    """For employers crediting a benefit plan instead of paying cash supplements."""
    annual_contribution: Decimal
    annual_hours_all_work: Decimal | None   # public + private
    seven_hour_day: bool = False

    def hourly_credit(self) -> tuple[Decimal, str]:
        default_hours = D("1820") if self.seven_hour_day else D("2080")
        if self.annual_hours_all_work and self.annual_hours_all_work > 0:
            return (self.annual_contribution / self.annual_hours_all_work,
                    "actual documented total annual hours (public + private)")
        return (self.annual_contribution / default_hours,
                f"NYSDOL default {default_hours} hours — total hours not documented")


def infer_convention(st_rate: Decimal, ot_rate: Decimal, base: Decimal,
                     supp: Decimal) -> tuple[str, Decimal]:
    """Return (convention, expected_ot) picking whichever the filer appears to use."""
    exp_a = money(D("1.5") * base + supp)
    exp_b = money(D("1.5") * base)
    if abs(ot_rate - exp_a) <= TOL:
        return "A (supplements included in rate)", exp_a
    if abs(ot_rate - exp_b) <= TOL:
        return "B (supplements reported separately)", exp_b
    # neither matches; report the closer one as expectation
    return ("unresolved", exp_a if abs(ot_rate - exp_a) < abs(ot_rate - exp_b) else exp_b)


def check_employee_week(ew, mappings: dict, schedule: dict,
                        rate_bands: dict | None = None,
                        annualization: dict | None = None) -> list[Finding]:
    """Run every deterministic check for one employee-week."""
    f: list[Finding] = []
    who = f"{ew.employee_name} ({ew.employee_id})"

    # ---- identity / schema-critical fields ----
    if not ew.ssn_last4 and not ew.dob:
        f.append(Finding("blocker", "ID001", who,
                         "Neither SSN last-4 nor date of birth present.",
                         "Add ssnLast4 (4 digits) or dateOfBirth; the portal requires one."))
    if ew.ssn_last4 and len(ew.ssn_last4) != 4:
        f.append(Finding("blocker", "ID002", who,
                         f"SSN last-4 is '{ew.ssn_last4}'.", "Must be exactly 4 digits."))
    if not ew.postal_code or len(ew.postal_code) != 5:
        f.append(Finding("blocker", "ID003", who,
                         f"Postal code '{ew.postal_code}' invalid.", "Must be exactly 5 digits."))
    if not ew.address1 or not ew.city:
        f.append(Finding("blocker", "ID004", who,
                         "Missing worker address.", "address1 and city are required."))

    # ---- classification coverage ----
    codes = sorted({d.job_code for d in ew.days})
    if not codes:
        f.append(Finding("blocker", "CLS000", who,
                         "No timesheet hours joined to this payroll week.",
                         "Import the matching timesheet, or report a non-performance week."))
    for c in codes:
        m = mappings.get(c)
        if m is None or m.status == "blocked" or not m.category:
            f.append(Finding("blocker", "CLS001", who,
                             f"Job code '{c}' has no confirmed work category.",
                             "Assign an official NYSDOL work category before filing."))
        elif m.status == "review":
            f.append(Finding("warning", "CLS002", who,
                             f"Job code '{c}' -> '{m.category}' at {m.confidence:.0%} confidence.",
                             "Human must confirm the craft and Building vs Heavy & Highway."))

    # ---- hours sanity ----
    st_tot, ot_tot = ew.total_hours()
    if len(ew.days) > 7:
        f.append(Finding("blocker", "HRS001", who,
                         f"{len(ew.days)} day entries in one week.",
                         "Portal allows max 7 <day> elements per work week."))
    for d in ew.days:
        if d.st_hours + d.ot_hours > 24:
            f.append(Finding("error", "HRS002", who,
                             f"{d.work_date}: {d.st_hours + d.ot_hours} hours in one day.",
                             "Max 24.00 per day; split or correct the entry."))
        if d.st_hours < 0 or d.ot_hours < 0:
            f.append(Finding("error", "HRS003", who,
                             f"{d.work_date}: negative hours.", "Correct the timesheet."))
    if st_tot + ot_tot > 100:
        f.append(Finding("warning", "HRS004", who,
                         f"{st_tot + ot_tot} total hours this week.",
                         "Over 100 hours invites audit scrutiny; verify against time records."))

    # ---- per-classification rate & wage checks ----
    computed_gross = D("0")
    for code in codes:
        m = mappings.get(code)
        cat = m.category if m else None
        days = [d for d in ew.days if d.job_code == code]
        st_h = sum((d.st_hours for d in days), D("0"))
        ot_h = sum((d.ot_hours for d in days), D("0"))
        rule: WageRule | None = schedule.get(cat) if cat else None

        supp_paid = sum(ew.supplements.values(), D("0"))
        base_paid = ew.base_rate
        st_rate = money(base_paid + supp_paid)
        # Use the register's real OT rate when it has one. Only then can the OT
        # convention be checked at all: deriving the rate from base+supp and then
        # comparing it to the same formula always "matches" and proves nothing.
        ot_rate_given = ew.ot_rate is not None
        ot_rate = (money(ew.ot_rate) if ot_rate_given
                   else money(D("1.5") * base_paid + supp_paid))

        if rule is None:
            if cat:
                f.append(Finding("error", "WAG000", who,
                                 f"No wage schedule line for '{cat}'.",
                                 "Load the PRC schedule for this project's county and type."))
        else:
            if base_paid + TOL < rule.base and ew.apprentice:
                f.append(Finding("warning", "APP002", who,
                                 f"{cat}: apprentice base ${base_paid}/hr is below the "
                                 f"journeyman schedule ${rule.base}/hr.",
                                 "Registered apprentices may legitimately earn a percentage of "
                                 "the journeyman rate. Confirm the apprentice step and rate; "
                                 "this tool cannot verify apprentice rates."))
            elif base_paid + TOL < rule.base:
                short = money(rule.base - base_paid)
                f.append(Finding("error", "WAG001", who,
                                 f"{cat}: base ${base_paid}/hr is below required ${rule.base}/hr.",
                                 f"Raise base by ${short}/hr and pay back wages.",
                                 dollars=money(short * (st_h + ot_h))))
            credited = supp_paid
            ann_note = ""
            if annualization and ew.employee_id in annualization:
                credit, note = annualization[ew.employee_id].hourly_credit()
                credited = money(credit)
                ann_note = f" (annualized credit: {note})"
            if credited + TOL < rule.supplement and ew.apprentice:
                f.append(Finding("warning", "APP003", who,
                                 f"{cat}: apprentice supplement credit ${credited}/hr is below "
                                 f"the schedule ${rule.supplement}/hr{ann_note}.",
                                 "Confirm what supplemental benefits this apprentice must "
                                 "receive; this tool cannot verify apprentice requirements."))
            elif credited + TOL < rule.supplement:
                short = money(rule.supplement - credited)
                f.append(Finding("error", "WAG002", who,
                                 f"{cat}: supplement credit ${credited}/hr below required "
                                 f"${rule.supplement}/hr{ann_note}.",
                                 f"Pay ${short}/hr cash in lieu weekly, or document the plan.",
                                 dollars=money(short * (st_h + ot_h))))
            # overtime consistency under either convention
            conv, expected = (infer_convention(st_rate, ot_rate, base_paid, supp_paid)
                              if ot_rate_given else ("not checked", ot_rate))
            if conv == "unresolved":
                f.append(Finding("warning", "WAG003", who,
                                 f"{cat}: OT ${ot_rate}/hr matches neither convention "
                                 f"(expected ${expected}/hr).",
                                 "Confirm whether supplements are folded into the rate."))

        if st_rate > HARD_RATE_CEILING:
            f.append(Finding("error", "WAG004", who,
                             f"{cat or code}: ST rate ${st_rate}/hr is implausible.",
                             "Likely a weekly/annual amount entered as hourly. Correct units."))
        if st_h + ot_h > 0 and st_rate < D("1"):
            f.append(Finding("error", "WAG005", who,
                             f"{cat or code}: hours worked at ${st_rate}/hr.",
                             "Rate missing or mis-keyed."))
        if ot_h > 0 and ot_rate == 0:
            f.append(Finding("error", "WAG006", who,
                             f"{cat or code}: {ot_h} OT hours but $0 OT rate.",
                             "Populate the overtime rate."))

        computed_gross += money(st_h * st_rate + ot_h * ot_rate)

    # ---- more than one classification in one week ----
    cats = {mappings[c].category for c in codes if mappings.get(c) and mappings[c].category}
    if len(cats) > 1:
        f.append(Finding("warning", "CLS003", who,
                         f"Worked {len(cats)} classifications this week but the register has "
                         "one base rate.",
                         "Rates are checked against a single base rate. Verify each "
                         "classification's rate and hours by hand before certifying."))

    # ---- the tie-out that eats hours ----
    if ew.gross and abs(computed_gross - ew.gross) > D("0.05"):
        delta = money(ew.gross - computed_gross)
        f.append(Finding("error", "REC001", who,
                         f"Register gross ${ew.gross} vs hours x rates ${computed_gross} "
                         f"(difference ${delta}).",
                         "Reconcile timesheet hours/classifications to the payroll register "
                         "before certifying."))
    if not ew.gross and st_tot + ot_tot > 0:
        f.append(Finding("error", "REC002", who,
                         "Hours present but gross wages are zero.",
                         "Populate gross earnings; a $0 wage with hours worked is an audit flag."))
    ded = sum(ew.deductions.values(), D("0"))
    if ew.gross and ew.net and abs(money(ew.gross - ded) - ew.net) > D("0.05"):
        f.append(Finding("error", "REC003", who,
                         f"Gross ${ew.gross} - deductions ${ded} != net ${ew.net}.",
                         "Add the missing deduction lines (FICA, SDI, union dues, etc.)."))

    # ---- apprenticeship ----
    if ew.apprentice:
        f.append(Finding("info", "APP001", who,
                         "Worker flagged as NYS registered apprentice.",
                         "Verify active registration and the journeyman:apprentice ratio "
                         "for this craft on this project."))

    # ---- observed-market sanity prior (NOT a legal minimum) ----
    if rate_bands:
        for code in codes:
            m = mappings.get(code)
            if not m or not m.category:
                continue
            band = rate_bands.get(m.category)
            if band and band.get("n", 0) >= 500:
                avg = D(str(band["avg_st"]))
                st_rate = money(ew.base_rate + sum(ew.supplements.values(), D("0")))
                if st_rate < avg * D("0.55"):
                    f.append(Finding("warning", "MKT001", who,
                                     f"{m.category}: ${st_rate}/hr is far below the "
                                     f"${money(avg)}/hr average across {band['n']:,} "
                                     f"comparable NYSDOL filings.",
                                     "Observation only, not a legal minimum — verify the "
                                     "correct schedule and classification."))
    return f
