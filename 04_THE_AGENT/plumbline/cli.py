"""Plumbline CLI.

  python3 -m plumbline.cli run --timesheets ts.csv --register reg.csv \
      --projects projects.json --schedule schedule.json --out ./out

  python3 -m plumbline.cli audit-portfolio --today 2026-11-11
      (runs the deadline engine over the live NYSDOL public filing dataset)
"""
from __future__ import annotations
import argparse, datetime as dt, json, os, sys
from .pipeline import run
from .report import write_all


def main(argv=None):
    p = argparse.ArgumentParser(prog="plumbline")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="Pre-flight a payroll week and emit portal-ready XML")
    r.add_argument("--timesheets", required=True)
    r.add_argument("--register", required=True)
    r.add_argument("--projects", required=True)
    r.add_argument("--schedule", required=True)
    r.add_argument("--out", default="./out")
    r.add_argument("--today", default=None)
    r.add_argument("--llm", action="store_true", help="use LLM for ambiguous mappings if key present")

    a = sub.add_parser("audit-portfolio", help="Deadline audit over public NYSDOL filings")
    a.add_argument("--projects-json", default=None)
    a.add_argument("--today", default=None)
    a.add_argument("--out", default="./out")

    args = p.parse_args(argv)
    today = dt.date.fromisoformat(args.today) if args.today else dt.date.today()

    if args.cmd == "run":
        res = run(args.timesheets, args.register, args.projects, args.schedule,
                  args.out, today=today, use_llm=args.llm)
        mp, hp = write_all(res, args.out)
        c = res["finding_counts"]
        print(f"gate            : {res['release_gate']}")
        print(f"employees       : {res['employees']}")
        print(f"findings        : {c.get('blocker',0)} blocker / {c.get('error',0)} error / "
              f"{c.get('warning',0)} warning / {c.get('info',0)} info")
        print(f"back wages      : ${res['back_wage_exposure']}")
        print(f"filing penalties: ${res['filing_penalty_exposure']}")
        for s in res["schema_validation"]:
            print(f"schema          : {s['file']} -> {'PASS' if s['valid'] else 'FAIL'}")
        print(f"reports         : {mp}\n                  {hp}")
        return 0 if res["release_gate"].startswith("RELEASED") else 2

    if args.cmd == "audit-portfolio":
        from .deadlines import portfolio
        path = args.projects_json
        if not path:
            print("--projects-json required", file=sys.stderr)
            return 1
        raw = json.load(open(path))
        projs = []
        for x in raw:
            projs.append({
                "prc": x["prc"], "name": x.get("name", x["prc"]),
                "start": dt.date.fromisoformat(x["proj_start"]),
                "end": dt.date.fromisoformat(x["proj_end"]) if x.get("proj_end") not in (None, "None") else None,
                "last_filed_week": dt.date.fromisoformat(x["last_week"]) if x.get("last_week") not in (None, "None") else None,
                "weekly_contract": False})
        st = portfolio(projs, today)
        os.makedirs(args.out, exist_ok=True)
        out = os.path.join(args.out, "portfolio_audit.json")
        json.dump([s.__dict__ for s in st], open(out, "w"), indent=1, default=str)
        over = [s for s in st if s.state == "overdue"]
        print(f"projects audited : {len(st)}")
        print(f"overdue          : {len(over)}")
        print(f"total exposure   : ${sum(s.exposure for s in st):,}")
        print(f"written          : {out}")
        for s in over[:15]:
            print(f"  {s.prc}  {s.days_overdue:>4}d overdue  ${s.exposure:>9,}  {s.project_name[:40]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
