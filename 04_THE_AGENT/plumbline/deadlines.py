"""
Filing-deadline engine.

Source of the rule (NYSDOL, Certified Payroll Registration Overview):
  "Payrolls must be submitted at least every 30 days starting from the project
   start date. These due dates are based on the project start date and payroll
   end date specified when the project was created in the portal. Failure to
   submit the required certified payroll records may result in penalties of
   $100/day, following a 14-day grace period."

Many public owners additionally require WEEKLY certified payroll by contract,
and NY Labor Law 220-J requires furnishing records monthly. The engine models
both and always reports the stricter obligation.
"""
from __future__ import annotations
import datetime as dt
from dataclasses import dataclass
from decimal import Decimal

CADENCE_DAYS = 30
GRACE_DAYS = 14
PENALTY_PER_DAY = Decimal("100")
PORTAL_EDIT_CUTOFF = 44   # portal allows editing a payroll up to 44 days out


@dataclass
class DeadlineStatus:
    prc: str
    project_name: str
    cadence: str
    period_end: dt.date
    due_date: dt.date
    grace_ends: dt.date
    days_overdue: int
    penalty_days: int
    exposure: Decimal
    state: str            # ok | due_soon | in_grace | overdue
    note: str = ""


def statutory_due_dates(start: dt.date, through: dt.date,
                        cadence_days: int = CADENCE_DAYS) -> list[dt.date]:
    out = []
    d = start + dt.timedelta(days=cadence_days)
    while d <= through:
        out.append(d)
        d += dt.timedelta(days=cadence_days)
    return out


def evaluate(prc: str, project_name: str, start: dt.date, end: dt.date | None,
             last_filed_week: dt.date | None, today: dt.date,
             weekly_contract: bool = False) -> DeadlineStatus:
    cadence_days = 7 if weekly_contract else CADENCE_DAYS
    cadence = "weekly (contract)" if weekly_contract else "30-day (statutory)"

    horizon = min(today, end) if end else today
    periods = statutory_due_dates(start, horizon, cadence_days)

    if not periods:
        period_end = start + dt.timedelta(days=cadence_days)
        return DeadlineStatus(prc, project_name, cadence, period_end, period_end,
                              period_end + dt.timedelta(days=GRACE_DAYS),
                              0, 0, Decimal("0"), "ok",
                              "First filing period has not closed yet.")

    # Penalties accrue from the EARLIEST unfiled closed period, not the latest.
    # Scoring only the most recent period understates exposure and makes a
    # weekly contract look looser than the 30-day statutory floor.
    covered_through = last_filed_week or (start - dt.timedelta(days=1))
    unfiled = [p for p in periods if p > covered_through]

    if not unfiled:
        return DeadlineStatus(prc, project_name, cadence, periods[-1], periods[-1],
                              periods[-1] + dt.timedelta(days=GRACE_DAYS),
                              0, 0, Decimal("0"), "ok",
                              "All closed periods are filed.")

    period_end = unfiled[0]
    due = period_end
    grace_ends = due + dt.timedelta(days=GRACE_DAYS)
    days_overdue = max(0, (today - due).days)
    penalty_days = max(0, (today - grace_ends).days)
    exposure = PENALTY_PER_DAY * penalty_days

    if days_overdue == 0:
        state = "due_soon"
    elif penalty_days == 0:
        state = "in_grace"
    else:
        state = "overdue"

    note = (f"{len(unfiled)} closed period(s) unfiled since {period_end}."
            if len(unfiled) > 1 else "")

    if end and end < today and last_filed_week and last_filed_week >= end:
        state, exposure, penalty_days = "ok", Decimal("0"), 0
        note = "Project ended and final period is filed."

    return DeadlineStatus(prc, project_name, cadence, period_end, due, grace_ends,
                          days_overdue, penalty_days, exposure, state, note)


def portfolio(projects: list[dict], today: dt.date) -> list[DeadlineStatus]:
    out = []
    for p in projects:
        out.append(evaluate(
            prc=p["prc"], project_name=p.get("name", p["prc"]),
            start=p["start"], end=p.get("end"),
            last_filed_week=p.get("last_filed_week"), today=today,
            weekly_contract=p.get("weekly_contract", False)))
    return sorted(out, key=lambda s: (-s.exposure, -s.days_overdue))
