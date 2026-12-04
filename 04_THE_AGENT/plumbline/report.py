"""Human-readable pre-flight output: Markdown + a self-contained HTML packet."""
from __future__ import annotations
import os, json, html
from decimal import Decimal

SEV_ORDER = {"blocker": 0, "error": 1, "warning": 2, "info": 3}
SEV_COLOR = {"blocker": "#b91c1c", "error": "#c2410c", "warning": "#a16207", "info": "#0369a1"}


def markdown(r: dict) -> str:
    L = []
    A = L.append
    A(f"# Certified Payroll Pre-Flight — {r['generated_at']}")
    A("")
    A(f"**Release gate: `{r['release_gate']}`**  ")
    A(f"Employees processed: **{r['employees']}**  ")
    c = r["finding_counts"]
    A(f"Findings: **{c.get('blocker',0)} blocker / {c.get('error',0)} error / "
      f"{c.get('warning',0)} warning / {c.get('info',0)} info**  ")
    A(f"Back-wage exposure detected: **${Decimal(str(r['back_wage_exposure'])):,.2f}**  ")
    A(f"Filing-penalty exposure: **${Decimal(str(r['filing_penalty_exposure'])):,.2f}**")
    A("")
    A("> The agent prepares and pre-flights. A human must sign the Statement of "
      "Compliance under penalty of perjury. Nothing is auto-submitted.")
    A("")
    A("## 1. Classification mapping")
    A("")
    A("| Internal code | Project type | NYSDOL category | Confidence | Status |")
    A("|---|---|---|---|---|")
    for m in r["classification_mappings"]:
        A(f"| `{m['code']}` | {m['project_type']} | {m['category']} | "
          f"{m['confidence']:.0%} | {m['status']} |")
    A("")
    A("## 2. Findings")
    A("")
    if not r["findings"]:
        A("No findings.")
    for f in sorted(r["findings"], key=lambda x: SEV_ORDER.get(x["severity"], 9)):
        A(f"### [{f['severity'].upper()}] {f['code']} — {f['employee']}")
        A(f"{f['message']}")
        A(f"**Fix:** {f['fix']}")
        if f.get("dollars"):
            A(f"**Estimated liability:** ${Decimal(str(f['dollars'])):,.2f}")
        A("")
    A("## 3. Filing deadlines")
    A("")
    A("| PRC | Project | Cadence | Period end | Due | Grace ends | State | Penalty days | Exposure |")
    A("|---|---|---|---|---|---|---|---|---|")
    for d in r["deadline_status"]:
        A(f"| {d['prc']} | {d['project_name']} | {d['cadence']} | {d['period_end']} | "
          f"{d['due_date']} | {d['grace_ends']} | **{d['state']}** | {d['penalty_days']} | "
          f"${Decimal(str(d['exposure'])):,.2f} |")
    A("")
    A("## 4. Emitted files & schema validation")
    A("")
    for s in r["schema_validation"]:
        mark = "PASS" if s["valid"] else "FAIL"
        A(f"- `{s['file']}` — **{mark}** against NYSDOL_CertPayroll XSD v2.0")
        for e in s["errors"]:
            A(f"    - {e}")
    if r["build_issues"]:
        A("")
        A("**Build issues:**")
        for b in r["build_issues"]:
            A(f"- {b}")
    A("")
    return "\n".join(L)


def html_report(r: dict) -> str:
    c = r["finding_counts"]
    gate_ok = r["release_gate"].startswith("RELEASED")
    rows = []
    for f in sorted(r["findings"], key=lambda x: SEV_ORDER.get(x["severity"], 9)):
        col = SEV_COLOR.get(f["severity"], "#334155")
        rows.append(
            f"<tr><td><span class='pill' style='background:{col}'>{f['severity']}</span></td>"
            f"<td class='mono'>{f['code']}</td><td>{html.escape(f['employee'])}</td>"
            f"<td>{html.escape(f['message'])}<div class='fix'>→ {html.escape(f['fix'])}</div></td></tr>")
    maps = "".join(
        f"<tr><td class='mono'>{html.escape(m['code'])}</td><td>{m['project_type']}</td>"
        f"<td>{html.escape(str(m['category']))}</td>"
        f"<td><div class='bar'><i style='width:{int(m['confidence']*100)}%'></i></div>"
        f"{m['confidence']:.0%}</td><td>{m['status']}</td></tr>"
        for m in r["classification_mappings"])
    dl = "".join(
        f"<tr><td class='mono'>{d['prc']}</td><td>{html.escape(d['project_name'])}</td>"
        f"<td>{d['cadence']}</td><td>{d['due_date']}</td>"
        f"<td><b style='color:{'#b91c1c' if d['state']=='overdue' else '#a16207' if d['state']!='ok' else '#15803d'}'>"
        f"{d['state']}</b></td><td>{d['penalty_days']}</td>"
        f"<td>${Decimal(str(d['exposure'])):,.2f}</td></tr>"
        for d in r["deadline_status"])
    sv = "".join(
        f"<li><span class='mono'>{s['file']}</span> — "
        f"<b style='color:{'#15803d' if s['valid'] else '#b91c1c'}'>"
        f"{'PASS' if s['valid'] else 'FAIL'}</b>"
        + "".join(f"<div class='fix'>{html.escape(e)}</div>" for e in s["errors"]) + "</li>"
        for r_ in [r] for s in r_["schema_validation"])
    return f"""<!doctype html><html><head><meta charset="utf-8">
<title>Plumbline Pre-Flight</title><style>
*{{box-sizing:border-box}}body{{font:15px/1.55 -apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;
margin:0;background:#f1f5f9;color:#0f172a}}
.wrap{{max-width:1100px;margin:0 auto;padding:32px 22px 64px}}
h1{{font-size:26px;margin:0 0 4px}}h2{{font-size:17px;margin:34px 0 10px;padding-bottom:6px;border-bottom:2px solid #e2e8f0}}
.sub{{color:#64748b;margin-bottom:22px}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(165px,1fr));gap:12px;margin:18px 0}}
.card{{background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:14px}}
.card .k{{font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:#64748b}}
.card .v{{font-size:23px;font-weight:650;margin-top:4px}}
table{{width:100%;border-collapse:collapse;background:#fff;border:1px solid #e2e8f0;border-radius:10px;overflow:hidden}}
th,td{{text-align:left;padding:9px 11px;border-bottom:1px solid #f1f5f9;vertical-align:top;font-size:13.5px}}
th{{background:#f8fafc;font-size:11px;text-transform:uppercase;letter-spacing:.05em;color:#475569}}
tr:last-child td{{border-bottom:none}}
.mono{{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:12.5px}}
.pill{{color:#fff;padding:2px 7px;border-radius:20px;font-size:10.5px;text-transform:uppercase;letter-spacing:.04em;white-space:nowrap}}
.fix{{color:#475569;font-size:12.5px;margin-top:3px}}
.gate{{padding:12px 16px;border-radius:10px;font-weight:600;margin:16px 0;
background:{'#dcfce7' if gate_ok else '#fee2e2'};color:{'#15803d' if gate_ok else '#b91c1c'};
border:1px solid {'#86efac' if gate_ok else '#fca5a5'}}}
.bar{{display:inline-block;width:62px;height:6px;background:#e2e8f0;border-radius:4px;overflow:hidden;margin-right:7px;vertical-align:middle}}
.bar i{{display:block;height:100%;background:#0ea5e9}}
.note{{background:#fffbeb;border:1px solid #fde68a;padding:12px 14px;border-radius:10px;color:#78350f;font-size:13.5px;margin:18px 0}}
ul{{background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:14px 14px 14px 32px;margin:0}}
li{{margin:6px 0}}
</style></head><body><div class="wrap">
<h1>Certified Payroll Pre-Flight</h1>
<div class="sub">Plumbline agent · run date {r['generated_at']} · NYSDOL Certified Payroll portal</div>
<div class="gate">Release gate: {r['release_gate']}</div>
<div class="cards">
<div class="card"><div class="k">Employees</div><div class="v">{r['employees']}</div></div>
<div class="card"><div class="k">Blockers</div><div class="v" style="color:#b91c1c">{c.get('blocker',0)}</div></div>
<div class="card"><div class="k">Errors</div><div class="v" style="color:#c2410c">{c.get('error',0)}</div></div>
<div class="card"><div class="k">Warnings</div><div class="v" style="color:#a16207">{c.get('warning',0)}</div></div>
<div class="card"><div class="k">Back-wage exposure</div><div class="v">${Decimal(str(r['back_wage_exposure'])):,.0f}</div></div>
<div class="card"><div class="k">Filing penalties</div><div class="v">${Decimal(str(r['filing_penalty_exposure'])):,.0f}</div></div>
</div>
<div class="note"><b>Human attestation required.</b> {html.escape(r['note'])}</div>
<h2>1 · Classification mapping</h2>
<table><tr><th>Internal code</th><th>Project type</th><th>NYSDOL category</th><th>Confidence</th><th>Status</th></tr>{maps}</table>
<h2>2 · Findings</h2>
<table><tr><th>Severity</th><th>Code</th><th>Worker</th><th>Issue &amp; fix</th></tr>{''.join(rows)}</table>
<h2>3 · Filing deadlines</h2>
<table><tr><th>PRC</th><th>Project</th><th>Cadence</th><th>Due</th><th>State</th><th>Penalty days</th><th>Exposure</th></tr>{dl}</table>
<h2>4 · Schema validation (NYSDOL XSD v2.0)</h2><ul>{sv}</ul>
</div></body></html>"""


def write_all(r: dict, outdir: str):
    os.makedirs(outdir, exist_ok=True)
    mp = os.path.join(outdir, "preflight.md")
    hp = os.path.join(outdir, "preflight.html")
    open(mp, "w").write(markdown(r))
    open(hp, "w").write(html_report(r))
    return mp, hp
