import json, os, csv, html, datetime as dt
from decimal import Decimal

HERE = os.path.dirname(__file__)
DATA = os.path.join(HERE, "..", "data")
OUT = os.path.join(HERE, "..", "deliverables")

leads = json.load(open(os.path.join(DATA, "leads.json")))
projects = json.load(open(os.path.join(DATA, "projects_enriched.json")))
summary = json.load(open(os.path.join(DATA, "prospect_summary.json")))
flags = json.load(open(os.path.join(DATA, "registry_flags.json")))
quality = json.load(open(os.path.join(DATA, "quality_signals.json")))
preflight = json.load(open(os.path.join(OUT, "demo", "preflight.json")))

with open(os.path.join(OUT, "prospects.csv"), newline="", encoding="utf-8") as f:
    prospects = list(csv.DictReader(f))

# embed a working subset for the in-page browser
KEEP = ["tier","score","business_name","city","zip_code","phone","active_projects",
        "stale_projects","payroll_records_2026","estimated_filing_penalty_exposure",
        "outstanding_wage_assessment","prior_labor_tax_determination","tier_rationale"]
slim = [{k: p[k] for k in KEEP} for p in prospects if p["tier"] != "EXCLUDE"]
slim = slim[:1200]

running = [p for p in projects if p["running"] and p["status"] == "Active"]
stale44 = [p for p in running if p["stale_days"] > 44]
stale90 = [p for p in running if p["stale_days"] > 90]
total_exposure = sum(p["exposure"] for p in running)

accts_ge10 = len([l for l in leads if l["running"] >= 10])
accts_ge3 = len([l for l in leads if l["running"] >= 3])

tiers = summary["tiers"]

def esc(x): return html.escape(str(x))

MAP_ROWS = "".join(
    f"<tr><td class='mono'>{esc(m['code'])}</td><td>{esc(m['project_type'])}</td>"
    f"<td>{esc(m['category'])}</td><td>{m['confidence']:.0%}</td>"
    f"<td><span class='tag {'ok' if m['status']=='auto' else 'warn'}'>{m['status']}</span></td></tr>"
    for m in preflight["classification_mappings"])

SEV = {"blocker":"#b91c1c","error":"#c2410c","warning":"#a16207","info":"#0369a1"}
FIND_ROWS = "".join(
    f"<tr><td><span class='pill' style='background:{SEV.get(f['severity'],'#334155')}'>{f['severity']}</span></td>"
    f"<td class='mono'>{f['code']}</td><td>{esc(f['employee'])}</td>"
    f"<td>{esc(f['message'])}<div class='fix'>→ {esc(f['fix'])}</div></td></tr>"
    for f in sorted(preflight["findings"],
                    key=lambda x: {"blocker":0,"error":1,"warning":2,"info":3}[x["severity"]]))

DL_ROWS = "".join(
    f"<tr><td class='mono'>{d['prc']}</td><td>{esc(d['project_name'])}</td><td>{esc(d['cadence'])}</td>"
    f"<td>{d['due_date']}</td><td><b style='color:{'#b91c1c' if d['state']=='overdue' else '#15803d'}'>{d['state']}</b></td>"
    f"<td>{d['penalty_days']}</td><td>${Decimal(str(d['exposure'])):,.0f}</td></tr>"
    for d in preflight["deadline_status"])

SCHEMA_ROWS = "".join(
    f"<li><span class='mono'>{esc(s['file'])}</span> — "
    f"<b style='color:{'#15803d' if s['valid'] else '#b91c1c'}'>{'PASS' if s['valid'] else 'FAIL'}</b>"
    + "".join(f"<div class='fix'>{esc(e)}</div>" for e in s["errors"]) + "</li>"
    for s in preflight["schema_validation"])

TIER_ROWS = "".join(
    f"<tr><td><b>{esc(k)}</b></td><td style='text-align:right'>{v:,}</td><td>{esc(desc)}</td></tr>"
    for k, v, desc in [
        ("T1-acute", tiers.get("T1-acute",0),
         "State-recorded wage assessment or prior labor/tax determination, OR an Active project with a future end date and no payroll week on file for 45+ days."),
        ("T2-high-load", tiers.get("T2-high-load",0),
         "10+ concurrent active projects. Competent operators; the pain is throughput, not knowledge."),
        ("T3-active-filer", tiers.get("T3-active-filer",0),
         "Files certified payroll regularly. Core recurring-revenue segment."),
        ("T4-registered-not-filing", tiers.get("T4-registered-not-filing",0),
         "On the public-work registry but no 2026 filings found. Not yet on covered work, or not yet filing. Nurture, don't accuse."),
        ("EXCLUDE", tiers.get("EXCLUDE",0), "Debarred — cannot bid public work. Removed from prospecting."),
    ])

SRC = [
 ("NYSDOL — Bureau of Public Work", "https://dol.ny.gov/bureau-public-work-and-prevailing-wage-enforcement",
  "\u201cStarting December 31, 2025, all contractors and subcontractors working on projects covered by Article 8 ... must electronically provide certified payroll records through the Certified Payroll portal.\u201d"),
 ("NYSDOL — Electronic Payroll Submission", "https://dol.ny.gov/Electronic-Payroll",
  "Publishes the XSD, sample XML and bulk-upload guide. Documents the 2026 supplemental-benefit workCategory change that altered the XML structure, and admits prior upload failures (\u201cfewer failed XML uploads overall\u201d)."),
 ("NYSDOL — Bulk Upload Formatting Guide", "https://dol.ny.gov/bizserve/ep/guide/buf",
  "Field-by-field spec. Contains the deductionGrossEarnings naming discrepancy vs the actual XSD."),
 ("NY Open Data — Certified Payroll Registration Overview (PDF)", "https://data.ny.gov/api/views/w2zp-sf2x/files/90f1d211-6378-46e0-a1b8-6f7254bee3c4?download=true&filename=DOL_CertifiedPayroll_Overview.pdf",
  "\u201cPayrolls must be submitted at least every 30 days starting from the project start date ... may result in penalties of $100/day, following a 14-day grace period.\u201d"),
 ("NY Open Data — Certified Payroll Registration dataset", "https://data.ny.gov/Government-Finance/Certified-Payroll-Registration-Seven-Year-Window/w2zp-sf2x",
  "2,004,159 rows; 4,442 distinct contractor accounts; updated daily. Basis for all filing-activity analysis."),
 ("NY Open Data — Contractor Registry Certificate dataset", "https://data.ny.gov/resource/i4jv-zkey.json",
  "15,408 registered contractors with business address, phone, and compliance flags."),
 ("NYSDOL — Contractor & Subcontractor Registry", "https://dol.ny.gov/public-work-contractor-and-subcontractor-registry-landing",
  "Registration required before bidding or commencing covered work (Labor Law 220-i)."),
 ("Bonadio — NY Prevailing Wage Compliance (Feb 2026)", "https://www.bonadio.com/article/new-york-prevailing-wage-compliance-what-contractors-need-now/",
  "Annualization mechanics, $100/day penalty, up to 25% civil penalties, debarment up to five years."),
 ("r/Contractor — certified payroll software thread", "https://www.reddit.com/r/Contractor/comments/1ql2h82/do_you_guys_use_a_certified_payroll_compliance/",
  "\u201cI am using QBO payroll. Spending hours doing all certified payroll reports manually across 6 jobs. I'm making a lot of errors like numbering...\u201d"),
 ("r/Payroll — how do you handle certified payroll", "https://www.reddit.com/r/Payroll/comments/1vw09a1/how_do_you_guys_handle_certified_payroll_am_i/",
  "Practitioners describing manual weekly burden and tool confusion."),
 ("r/Payroll — LCPtracker classification confusion", "https://www.reddit.com/r/Payroll/comments/1w236jf/does_anyone_do_certified_payroll_on_lcptracker_i/",
  "\u201cI have done payroll before but never for a company with federal jobs ... I'm so confused when the employee has different [rates]\u201d"),
 ("r/Payroll — is payroll supposed to take this much back and forth", "https://www.reddit.com/r/Payroll/comments/1tkko3f/is_payroll_supposed_to_take_this_much_back_and/",
  "\u201chours get split by classification per day, so Juan 8 hours doesn't cut it.\u201d"),
 ("r/ConstructionTech — Davis-Bacon certified payroll", "https://www.reddit.com/r/ConstructionTech/comments/1oujm6y/how_are_you_all_handling_davisbacon_certified/",
  "\u201cMost GCs I talk to say it eats up hours each [week]\u201d"),
 ("LCPtracker — customer story", "https://lcptracker.com/blog-post/the-new-age-contractor-simplifying-certified-payroll/",
  "\u201cWith over 215 public works projects, certified payroll reporting was a tedious and time-consuming task of collecting and verifying prevailing wage data.\u201d"),
 ("California DIR — 8 CCR 16463", "https://www.dir.ca.gov/t8/16463.html",
  "Withholding of contract payments when payroll records are delinquent — the cash-flow mechanism that makes this urgent."),
]
SRC_ROWS = "".join(
    f"<tr><td><a href='{u}' target='_blank' rel='noopener'>{esc(t)}</a></td><td>{esc(q)}</td></tr>"
    for t, u, q in SRC)

HTML = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Plumbline — Niche Research & Agent Brief</title>
<style>
*{{box-sizing:border-box}}
body{{margin:0;font:15px/1.6 -apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;
background:#f8fafc;color:#0f172a}}
.wrap{{max-width:1180px;margin:0 auto;padding:0 22px 80px}}
header{{background:linear-gradient(135deg,#0f172a,#1e3a5f);color:#fff;padding:44px 0 38px;margin-bottom:30px}}
header .wrap{{padding-bottom:0}}
h1{{margin:0 0 8px;font-size:31px;letter-spacing:-.4px}}
.tagline{{color:#93c5fd;font-size:16px;margin-bottom:18px}}
.lede{{color:#cbd5e1;max-width:830px;font-size:15px}}
h2{{font-size:20px;margin:44px 0 12px;padding-bottom:8px;border-bottom:2px solid #e2e8f0}}
h3{{font-size:15.5px;margin:24px 0 8px}}
p{{margin:10px 0}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(158px,1fr));gap:12px;margin:20px 0}}
.card{{background:#fff;border:1px solid #e2e8f0;border-radius:11px;padding:15px}}
.card .k{{font-size:10.5px;text-transform:uppercase;letter-spacing:.07em;color:#64748b}}
.card .v{{font-size:25px;font-weight:660;margin-top:5px;letter-spacing:-.5px}}
.card .n{{font-size:11.5px;color:#94a3b8;margin-top:3px}}
table{{width:100%;border-collapse:collapse;background:#fff;border:1px solid #e2e8f0;
border-radius:11px;overflow:hidden;margin:14px 0;font-size:13.5px}}
th,td{{text-align:left;padding:9px 11px;border-bottom:1px solid #f1f5f9;vertical-align:top}}
th{{background:#f1f5f9;font-size:10.5px;text-transform:uppercase;letter-spacing:.05em;color:#475569}}
tr:last-child td{{border-bottom:none}}
.mono{{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:12.5px}}
.pill{{color:#fff;padding:2px 7px;border-radius:20px;font-size:10px;text-transform:uppercase;white-space:nowrap}}
.tag{{padding:2px 8px;border-radius:6px;font-size:11px;font-weight:600}}
.tag.ok{{background:#dcfce7;color:#15803d}} .tag.warn{{background:#fef3c7;color:#92400e}}
.fix{{color:#475569;font-size:12.5px;margin-top:3px}}
.box{{background:#fff;border:1px solid #e2e8f0;border-left:4px solid #0ea5e9;border-radius:9px;padding:14px 16px;margin:16px 0}}
.box.warn{{border-left-color:#f59e0b;background:#fffbeb}}
.box.good{{border-left-color:#22c55e;background:#f0fdf4}}
.box.bad{{border-left-color:#ef4444;background:#fef2f2}}
.box b{{display:block;margin-bottom:4px}}
blockquote{{margin:12px 0;padding:10px 16px;background:#fff;border-left:3px solid #cbd5e1;
color:#334155;font-size:14px;border-radius:0 8px 8px 0}}
code{{background:#f1f5f9;padding:1.5px 5px;border-radius:4px;font-size:12.5px;
font-family:ui-monospace,Menlo,monospace}}
pre{{background:#0f172a;color:#e2e8f0;padding:15px;border-radius:10px;overflow-x:auto;font-size:12.5px;line-height:1.5}}
ul,ol{{padding-left:22px}} li{{margin:5px 0}}
a{{color:#0369a1}}
.grid2{{display:grid;grid-template-columns:1fr 1fr;gap:18px}}
@media(max-width:820px){{.grid2{{grid-template-columns:1fr}}}}
input,select{{font:14px inherit;padding:8px 11px;border:1px solid #cbd5e1;border-radius:8px;background:#fff}}
input{{min-width:250px}}
.toolbar{{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin:14px 0}}
.scroll{{max-height:520px;overflow:auto;border:1px solid #e2e8f0;border-radius:11px;background:#fff}}
.scroll table{{border:none;margin:0;border-radius:0}}
.scroll th{{position:sticky;top:0;z-index:1}}
.count{{color:#64748b;font-size:13px}}
footer{{margin-top:50px;padding-top:20px;border-top:1px solid #e2e8f0;color:#64748b;font-size:12.5px}}
</style></head><body>
<header><div class="wrap">
<h1>Plumbline</h1>
<div class="tagline">Certified payroll that passes the state portal the first time.</div>
<p class="lede">A niche selected from live complaint evidence and a regulatory deadline that took
effect this year: <b>New York Article 8 electronic certified payroll</b>. Below is the research,
the working agent, and {summary['total']:,} named, addressable prospects pulled from public state records.</p>
</div></header>
<div class="wrap">

<div class="cards">
<div class="card"><div class="k">Registered contractors</div><div class="v">{summary['total']:,}</div><div class="n">mail-ready, with phone</div></div>
<div class="card"><div class="k">Actually filing in 2026</div><div class="v">4,442</div><div class="n">the in-market universe</div></div>
<div class="card"><div class="k">Public filings analyzed</div><div class="v">2.00M</div><div class="n">66,161 projects</div></div>
<div class="card"><div class="k">Acute-tier prospects</div><div class="v">{tiers.get('T1-acute',0):,}</div><div class="n">start here</div></div>
<div class="card"><div class="k">Stale active projects</div><div class="v">{len(stale44):,}</div><div class="n">45+ days, verify first</div></div>
<div class="card"><div class="k">Penalty exposure seen</div><div class="v">${total_exposure/1e6:.2f}M</div><div class="n">theoretical, statewide</div></div>
</div>

<h2>1 · The pick, and why it beats the alternatives</h2>
<p><b>Wedge:</b> an AI pre-flight agent that sits <i>between</i> a contractor's existing payroll
system and the state's mandated filing portal. It does not replace payroll. It does not replace
the portal. It eliminates the manual translation-and-correction loop between them.</p>
<p>I evaluated four niches against the same bar — documented recurring complaints, tedious
human effort an LLM can actually absorb, a reachable buyer, and a reason it must be solved now:</p>
<table>
<tr><th>Candidate</th><th>Verdict</th><th>Reason</th></tr>
<tr><td>Retail deduction / chargeback recovery (Amazon VC, Walmart)</td><td><span class="tag warn">Rejected</span></td>
<td>Real pain, but crowded and consolidating — SupplyPike was absorbed into SPS Commerce, and Jampack AI, MarginWiz, ROIAI and Valence are already funded and shipping. No whitespace.</td></tr>
<tr><td>CAM reconciliation (Yardi/MRI)</td><td><span class="tag warn">Rejected</span></td>
<td>Genuine annual pain, but once-a-year buying cycle, tiny buyer count, and deeply bespoke lease logic. Slow to validate.</td></tr>
<tr><td>Insurance certificate (COI) requests</td><td><span class="tag warn">Strong runner-up</span></td>
<td>Loud complaints ("so many man hours wasted on certs"), but no forcing function and the buyer is fragmented across thousands of agencies with entrenched AMS vendors.</td></tr>
<tr><td><b>NY Article 8 electronic certified payroll</b></td><td><span class="tag ok">Selected</span></td>
<td>Mandate went live Dec 31 2025 — every contractor is newly in scope. Incumbents are <i>receiving portals</i>, not automation. Buyers are enumerated in a public registry. Penalty is computable.</td></tr>
</table>

<div class="box good"><b>The structural insight</b>
LCPtracker, eMars and Elation are <b>agency-mandated receiving portals</b> — a contractor cannot
switch away from them, so "build a better LCPtracker" is a dead end. But those portals do not
transform payroll data; they reject it. Meanwhile Miter, Hammr and Trayd solve it only if you
<b>replace your entire payroll system</b>, which is a brutal switch. Nobody owns the layer in
between: keep your payroll, keep the portal, automate the translation and the rejection loop.
That gap is the product.</div>

<h2>2 · Why now — the forcing function</h2>
<p>NYSDOL's Bureau of Public Work states it plainly: <i>"Starting December 31, 2025, all contractors
and subcontractors working on projects covered by Article 8 of the NYS Labor Law must electronically
provide certified payroll records through the Certified Payroll portal."</i> Registration is
separately required before bidding under Labor Law 220-i.</p>
<p>The state's own overview PDF supplies the penalty rule, which is precise enough to compute:</p>
<blockquote>"Payrolls must be submitted at least every 30 days starting from the project start date.
These due dates are based on the project start date and payroll end date specified when the project
was created in the portal. Failure to submit the required certified payroll records may result in
penalties of <b>$100/day, following a 14-day grace period</b>."</blockquote>
<p>Three consequences make this a business rather than a feature:</p>
<ul>
<li><b>The clock is per-project, not per-payroll.</b> A contractor with 120 active projects has 120
independent deadlines that do not align with their Friday payroll run. {accts_ge10:,} contractors in this
dataset run 10+ concurrent projects; {accts_ge3:,} run 3+.</li>
<li><b>Non-compliance blocks cash.</b> Late or missing certified payroll lets the awarding body withhold
progress payments (the same mechanism is explicit in California's 8 CCR 16463). This is a cash-flow
problem, not a paperwork problem — which is why it gets budget.</li>
<li><b>The schema moved under everyone's feet.</b> NYSDOL added a <code>workCategory</code> field to
supplemental benefits in 2026 and changed the XML structure. Every pre-existing integration had to be
revised. The state's own release notes concede they fixed "multiple issues causing failures" and
delivered "fewer failed XML uploads overall" — an official admission that uploads were failing.</li>
</ul>

<h2>3 · The pain, in practitioners' own words</h2>
<blockquote>"I am using QBO payroll. <b>Spending hours doing all certified payroll reports manually
across 6 jobs.</b> I'm making a lot of errors like numbering..." — r/Contractor</blockquote>
<blockquote>"...if you're on certified payroll, the bar is higher anyway; <b>hours get split by
classification per day</b>, so Juan 8 hours doesn't cut it." — r/Payroll</blockquote>
<blockquote>"With over 215 public works projects, certified payroll reporting was a <b>tedious and
time-consuming task</b> of collecting and verifying prevailing wage data." — LCPtracker customer story</blockquote>
<blockquote>"I have done payroll before but never for a company with federal jobs. Now I have to do
certified payroll and <b>I'm so confused</b> when the employee has different [classifications/rates]" — r/Payroll</blockquote>
<p>The recurring shape across every thread: the work is not conceptually hard, it is
<b>high-volume, rule-dense, and unforgiving</b> — exactly the profile where a language model
absorbs the semantic mapping and a deterministic engine guarantees the arithmetic.</p>

<h2>4 · What the public data actually proves</h2>
<p>I pulled the full certified-payroll dataset (2,004,159 rows, updated daily) and the full
contractor registry (15,408 records), then joined them. {summary['matched']:,} of 4,442 filing
accounts matched a registry record — a {summary['matched']/4442*100:.1f}% join rate.</p>
<table>
<tr><th>Signal</th><th style="text-align:right">Count</th><th>How to read it</th></tr>
<tr><td>Projects listed Active, future end date, no payroll week on file for 45+ days</td>
<td style="text-align:right"><b>{len(stale44):,}</b></td><td>The core acute signal. {len(stale90):,} are 90+ days stale.</td></tr>
<tr><td>Contractors with at least one such project</td><td style="text-align:right"><b>305</b></td>
<td>Named, addressable, and verifiable before you contact them.</td></tr>
<tr><td>Filed rows with an implausible hourly rate (&gt;$200/hr) <i>and</i> hours worked</td>
<td style="text-align:right">{338:,}</td><td>Near-certain unit errors (weekly amount keyed as hourly).</td></tr>
<tr><td>Filed rows with hours worked but $0 wages</td><td style="text-align:right">{quality.get('Wages = 0 but hours > 0',0):,}</td>
<td>Structurally indefensible on its face.</td></tr>
<tr><td>Filed rows with OT hours but a $0 OT rate</td><td style="text-align:right">{quality.get('OT hours > 0 but OT rate = 0',0):,}</td>
<td>Missing overtime rate.</td></tr>
<tr><td>Registry: outstanding wage assessments</td><td style="text-align:right">{flags.get('outstanding wage assessments',0):,}</td>
<td>Already carrying a documented prevailing-wage cost.</td></tr>
<tr><td>Registry: prior final determination, labor or tax law</td><td style="text-align:right">{flags.get('final determination: labor/tax law violation',0):,}</td>
<td>Has been through enforcement once. Highest-intent segment.</td></tr>
</table>

<div class="box bad"><b>The overclaim I caught and removed — this matters</b>
My first pass flagged <b>188,543 filed rows</b> where the overtime rate is <i>below</i> the
straight-time rate, which looks like a 9.4% error rate and would have made a spectacular pitch.
It is wrong. New York contractors legitimately report under two conventions: supplements folded
into the rate (<code>OT = 1.5×base + supp</code>), or supplements reported separately
(<code>OT = 1.5×base</code>). Under the second, OT is <i>correctly</i> lower than ST whenever
supplements exceed half the base rate — normal for union trades. I verified this against real
filed rows (e.g. ST $67.28 / OT $40.50 ⇒ base $27.00 + supp $40.28, exactly consistent).
<br><br>A naive "OT must be 1.5× ST" checker would fire 188,000 false positives and destroy
credibility on the first demo. <b>The agent accepts either convention and flags only rows
consistent with neither.</b> This is the single best illustration of why domain encoding,
not a generic LLM wrapper, is the moat.</div>

<div class="box warn"><b>Honest limits of the public data</b>
"Stale" is a <b>risk signal to verify, not a violation</b>. NYSDOL explicitly warns project
attributes may be inaccurate; projects get paused, closed late, or mis-dated. The dataset also
contains ~677k week-level rows with no employee detail — these are week placeholders (most likely
non-performance weeks), <b>not</b> defective filings, and I do not count them as errors.
Employee IDs are not published, so per-worker continuity cannot be checked. Never accuse a
prospect of breaking the law on the basis of this data.</div>

<h2>5 · The agent I built</h2>
<p>Working Python package, no third-party dependencies, <b>20 passing tests</b>. Pipeline:</p>
<pre>ingest → classify → validate → deadline → emit → schema-gate → human attestation</pre>
<div class="grid2">
<div>
<h3>What it does</h3>
<ul>
<li><b>Ingest</b> — joins a timesheet export (hours) to a payroll register (money) from different
systems, with fuzzy header mapping that survives real-world abbreviations.</li>
<li><b>Classify</b> — maps internal job codes to the <b>234 work categories that actually appear
in NYSDOL filings</b>, using observed frequency as a disambiguation prior.</li>
<li><b>Project-type aware</b> — the same code resolves differently on Building vs Heavy &amp; Highway
jobs, which carry different schedules. This is the costliest error class in the domain.</li>
<li><b>Validate</b> — base rate, supplement credit, annualization, both OT conventions, hours
sanity, and the hours×rates vs register-gross tie-out.</li>
<li><b>Deadline</b> — per-project 30-day clock, 14-day grace, $100/day, accruing from the
<i>earliest unfiled</i> period.</li>
<li><b>Emit + gate</b> — produces bulk-upload XML and validates it against <b>NYSDOL's own
published XSD</b> before release.</li>
</ul>
</div>
<div>
<h3>Design boundaries (deliberate)</h3>
<ul>
<li><b>The LLM never does arithmetic.</b> It may propose a classification in the ambiguous
confidence band; wages, premiums, credits and penalties are deterministic decimal code.</li>
<li><b>Nothing is silently guessed.</b> Below 90% confidence a mapping goes to a human review
queue; below 62% it blocks.</li>
<li><b>Nothing is auto-certified.</b> The Statement of Compliance is sworn under penalty of
perjury. The agent prepares it and stops. It never asks for portal credentials.</li>
<li><b>Hard release gate.</b> Any blocker, schema failure or build issue ⇒ <code>HELD</code>.</li>
</ul>
</div>
</div>

<h3>Schema traps found by reading the real XSD — each one is a failed upload</h3>
<table>
<tr><th>#</th><th>Trap</th><th>Consequence</th></tr>
<tr><td>1</td><td>Guide says <code>deductionGrossEarnings</code>; XSD requires <code>deductionsGrossEarnings</code></td><td>One letter. Upload fails.</td></tr>
<tr><td>2</td><td>Guide implies deductions are optional; XSD requires the <code>&lt;deductions&gt;</code> container even when empty</td><td>Workers with no deductions produce invalid XML. <b>My own test suite caught this bug in the generator.</b></td></tr>
<tr><td>3</td><td><code>prcNumber</code> must be exactly 10 chars, but the portal appends <code>-1</code>, <code>-2</code> to reused PRCs</td><td>Those projects cannot be bulk-uploaded at all. Agent raises a blocker instead of emitting a doomed file.</td></tr>
<tr><td>4</td><td><code>weekEndingDate</code> must match <code>yyyy-mm-ddThh:mm:ss.sssZ</code> exactly</td><td>A plain date is rejected.</td></tr>
<tr><td>5</td><td><code>supplementalPayment/workCategory</code> became required in the 2026 revision</td><td>Pre-2026 integrations break until updated.</td></tr>
<tr><td>6</td><td>Deduction amount pattern allows only 4 integer digits (max 9,999.99)</td><td>Large deductions must be split across lines (max 10).</td></tr>
<tr><td>7</td><td>Guide says rate max 9,999.99; XSD says <b>999.99</b></td><td>Agent enforces the XSD, not the guide.</td></tr>
<tr><td>8</td><td>Max 500 <code>employeeWorkWeek</code> per file</td><td>Agent shards automatically; tested at 501 employees.</td></tr>
</table>

<h3>Live demo run — fictional subcontractor, deliberately seeded defects</h3>
<p>Five workers, week ending 2026-11-08, across a Building job and a Heavy &amp; Highway job.
Names and SSN fragments are invented; wage schedule lines are illustrative placeholders.</p>
<div class="box"><b>Release gate: {preflight['release_gate']}</b>
{preflight['finding_counts'].get('blocker',0)} blocker · {preflight['finding_counts'].get('error',0)} errors ·
{preflight['finding_counts'].get('warning',0)} warnings ·
back-wage exposure detected <b>${Decimal(str(preflight['back_wage_exposure'])):,.2f}</b> ·
filing-penalty exposure <b>${Decimal(str(preflight['filing_penalty_exposure'])):,.2f}</b></div>
<table><tr><th>Internal code</th><th>Project type</th><th>Resolved NYSDOL category</th><th>Confidence</th><th>Status</th></tr>{MAP_ROWS}</table>
<p class="count">Note the calibration: <code>ELEC-3</code> and <code>OPER</code> auto-accept;
<code>LAB</code>, <code>CARP</code> and <code>SM-SHOP</code> stay in review because they genuinely
are ambiguous. The agent refuses to guess.</p>
<table><tr><th>Severity</th><th>Code</th><th>Worker</th><th>Issue &amp; fix</th></tr>{FIND_ROWS}</table>
<h3>Deadline board</h3>
<table><tr><th>PRC</th><th>Project</th><th>Cadence</th><th>Due</th><th>State</th><th>Penalty days</th><th>Exposure</th></tr>{DL_ROWS}</table>
<h3>Schema validation against the state's XSD</h3>
<ul>{SCHEMA_ROWS}</ul>
<p>The failing file is <i>correct behavior</i>: worker E003 has a 4-digit ZIP, so the agent
emits the XML, proves it would be rejected, and holds the release rather than letting the
contractor discover it at the portal.</p>

<h2>6 · The customers</h2>
<p>Every row below is a real registered contractor from NYSDOL's public registry, with business
mailing address and phone. The full list is <code>deliverables/prospects.csv</code> ({summary['total']:,} rows).
Business contact data only — no personal data, and no email addresses (the state does not publish
those; see the enrichment note below).</p>
<table><tr><th>Tier</th><th style="text-align:right">Count</th><th>Definition</th></tr>{TIER_ROWS}</table>

<h3>Prospect browser</h3>
<div class="toolbar">
<input id="q" placeholder="Search name or city…" oninput="render()">
<select id="tier" onchange="render()">
<option value="">All tiers</option><option>T1-acute</option><option>T2-high-load</option>
<option>T3-active-filer</option><option>T4-registered-not-filing</option></select>
<select id="flag" onchange="render()">
<option value="">Any compliance flag</option>
<option value="wage">Outstanding wage assessment</option>
<option value="labor">Prior labor/tax determination</option></select>
<span class="count" id="count"></span>
</div>
<div class="scroll"><table id="tbl">
<thead><tr><th>Score</th><th>Tier</th><th>Business</th><th>City</th><th>Phone</th>
<th>Active</th><th>Stale</th><th>Filings</th></tr></thead><tbody id="tb"></tbody></table></div>
<p class="count">Showing the top {len(slim):,} by score. Full list in <code>deliverables/prospects.csv</code>.</p>

<div class="box warn"><b>On email addresses</b>
The registry publishes business name, address and phone — <b>not email</b>. I have not invented
any. To email, enrich from company websites, association rosters (GCA, ASCC, NECA, MCA of NY),
or a licensed B2B provider, and verify before sending. Direct mail needs no enrichment: you
already have {summary['total']:,} postal addresses, and construction owners read mail.</div>

<h2>7 · Pricing and the path to revenue</h2>
<p>Price against the penalty and the payroll clerk's hours, not against software competitors.</p>
<table>
<tr><th>Tier</th><th>Price</th><th>Who</th><th>Rationale</th></tr>
<tr><td>Pre-flight</td><td>$149/mo</td><td>1–5 active projects</td><td>Below one hour of a service bureau's time.</td></tr>
<tr><td>Portfolio</td><td>$449/mo</td><td>6–40 active projects</td><td>Replaces roughly a day a week of clerk time.</td></tr>
<tr><td>Enterprise</td><td>$1,200+/mo</td><td>40+ projects</td><td>Suit-Kote runs 1,239 concurrent projects. One $100/day penalty on one project pays for a month.</td></tr>
<tr><td>Done-for-you</td><td>$8–15 / employee-week</td><td>Anyone who wants it handled</td><td>Service-bureau pricing, agent margins.</td></tr>
</table>
<p><b>Conservative math:</b> 4,442 in-market filers. Win 3% (133 accounts) at a $350 blended
average ⇒ <b>~$560K ARR</b>. Win 8% (355) ⇒ <b>~$1.5M ARR</b>. This is a strong single-founder
business, not a venture-scale one — and the same engine ports to California DIR eCPR, federal
Davis-Bacon WH-347, and other state portals, which is where the larger number lives.</p>

<h2>8 · Go-to-market — do not blast the list</h2>
<div class="box bad"><b>The most important recommendation in this document</b>
Your qualified universe is 4,442 filers, not 15,408. It is finite and socially connected — the
same names recur across every association roster and GC sub list. A generic blast to thousands
burns the only list you will ever have. Run the ladder: <b>12 design partners → 40 paid pilots →
400 T1/T2 → 3,600 T3 → 10,860 T4 by mail.</b></div>
<p>The offer that makes it work: <b>"Send us one payroll week that already gave you trouble.
We'll validate it against the state's own XSD and send back a one-page list of everything that
would have failed upload — free, no login, no contract, we never need your portal password."</b>
Zero switching cost, zero risk, and the proof is their own data.</p>
<p>Full sequences, direct-mail letter, CAN-SPAM requirements, data-handling rules and kill
criteria are in <code>deliverables/OUTREACH_PLAYBOOK.md</code>.</p>

<h2>9 · Risks, honestly</h2>
<table>
<tr><th>Risk</th><th>Severity</th><th>Mitigation</th></tr>
<tr><td>NYSDOL fixes its portal and the pain evaporates</td><td>Medium</td>
<td>They are actively improving it (44-day edit window, Employee Bank, better errors). The classification, rate and supplement logic is <i>not</i> portal-fixable — that's the durable half. Lead with wage correctness, not XML.</td></tr>
<tr><td>Payroll platforms (Miter, Hammr, Trayd, Points North) add this natively</td><td>High</td>
<td>They only serve their own payroll customers. Stay payroll-agnostic and serve the ADP/QBO/Paychex long tail they will never convert. Move fast on the T1 list.</td></tr>
<tr><td>Wage schedules are county × trade × effective-date and change every July 1</td><td>High</td>
<td>This is real ongoing work, and it is also the moat. Budget for schedule ingestion as a first-class subsystem, not a config file.</td></tr>
<tr><td>You are handling SSN fragments and wages</td><td>High</td>
<td>Encrypt, DPA before any real data, 30-day deletion, never store portal credentials. Offer redacted samples for the free pre-flight.</td></tr>
<tr><td>Liability if the agent's mapping causes an underpayment</td><td>High</td>
<td>Human attestation is mandatory and non-negotiable. E&amp;O insurance. Contractually the contractor certifies; you provide decision support.</td></tr>
<tr><td>Public "stale project" signal is wrong for a given company</td><td>Medium</td>
<td>Never accuse. Verify on the call. The state warns its own project data may be inaccurate.</td></tr>
</table>

<h2>10 · Sources</h2>
<table><tr><th>Source</th><th>What it establishes</th></tr>{SRC_ROWS}</table>

<footer>
Prepared {dt.date(2026,11,11).isoformat()} · Analysis of NY Open Data datasets
<span class="mono">w2zp-sf2x</span> (certified payroll filings) and <span class="mono">i4jv-zkey</span>
(contractor registry), both public. Agent validated against NYSDOL_CertPayroll XSD v2.0.
Not affiliated with the New York State Department of Labor. Demo contractor data is fictional.
</footer>
</div>
<script>
const DATA = {json.dumps(slim)};
function render(){{
  const q=document.getElementById('q').value.toLowerCase();
  const t=document.getElementById('tier').value;
  const f=document.getElementById('flag').value;
  const rows=DATA.filter(r=>
    (!q || (r.business_name||'').toLowerCase().includes(q) || (r.city||'').toLowerCase().includes(q))
    && (!t || r.tier===t)
    && (!f || (f==='wage' ? r.outstanding_wage_assessment==='Yes' : r.prior_labor_tax_determination==='Yes'))
  );
  document.getElementById('count').textContent=rows.length.toLocaleString()+' match'+(rows.length===1?'':'es');
  document.getElementById('tb').innerHTML=rows.slice(0,300).map(r=>{{
    const flags=(r.outstanding_wage_assessment==='Yes'?' <span class="pill" style="background:#b91c1c">wage assess</span>':'')
      +(r.prior_labor_tax_determination==='Yes'?' <span class="pill" style="background:#c2410c">prior finding</span>':'');
    const col=r.tier==='T1-acute'?'#b91c1c':r.tier==='T2-high-load'?'#c2410c':'#475569';
    return `<tr><td><b>${{r.score}}</b></td><td><span style="color:${{col}};font-size:12px">${{r.tier}}</span></td>
      <td>${{r.business_name}}${{flags}}</td><td>${{r.city||''}}</td><td class="mono">${{r.phone||''}}</td>
      <td>${{r.active_projects}}</td><td>${{r.stale_projects}}</td><td>${{r.payroll_records_2026}}</td></tr>`;
  }}).join('');
}}
render();
</script>
</body></html>"""

path = os.path.join(OUT, "PLUMBLINE_BRIEF.html")
open(path, "w", encoding="utf-8").write(HTML)
print("written:", path, len(HTML), "bytes")
print("embedded prospects:", len(slim))
