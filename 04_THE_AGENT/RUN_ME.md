# Running the tool

You only need this once someone agrees to let you check a payroll week.

It's plain Python 3. **Nothing to install** — no packages, no internet needed to run it.

---

## Check it works

Open a terminal, go into this folder, and run:

```
python3 -m unittest discover -s tests
```

You should see `Ran 20 tests` and `OK`. If you do, the tool is working.

(On Windows the command may be `python` instead of `python3`.)

---

## Run the sample

```
python3 -m plumbline.cli run --timesheets fixtures/timesheets.csv --register fixtures/payroll_register.csv --projects fixtures/projects.json --schedule fixtures/wage_schedule.json --out ./my_output --today 2026-11-11
```

Then open `my_output/preflight.html` in your browser. That's the report a customer gets.

It will say **HELD** — that's correct. The sample data has deliberate errors in it so you
can see the tool catching them.

---

## Run a real customer's files

Input files must be **CSV**. If the customer sends Excel, open it and use Save As > CSV first.

You need four things:

**1. Their timesheet** — hours per worker, per day, with a job/trade code.
**2. Their payroll register** — gross, net, deductions, pay rate, benefit rates per worker for the week. If the register has an overtime rate column ("OT Rate" or "Overtime Rate"), include it: the tool then checks it against the paid rates. Without one, the overtime-rate check is skipped.
**3. A project list** — a small JSON file. Copy `fixtures/projects.json` and edit it:

```json
[
 {"prc": "2026001234",
  "name": "School Roof Replacement",
  "type": "Building",
  "county": "Monroe",
  "start": "2026-08-03",
  "end": "2026-12-18",
  "weekly_contract": true,
  "last_filed_week": "2026-11-01"}
]
```

- `prc` is the state's project case number — the customer has it in their portal.
- `type` is either `"Building"` or `"Heavy & Highway"` (roads, bridges, utilities).
  **Get this right — it changes which wage rate applies.**
- `weekly_contract`: true if their contract demands weekly filing, false for the
  state's 30-day minimum.

**4. The wage schedule** — copy `fixtures/wage_schedule.json` and replace the rates with
the real ones from the customer's project wage schedule.

> **Important:** the rates in `fixtures/wage_schedule.json` are made-up placeholders for
> the demo. Never use them for a real customer. Real rates come from the project's
> prevailing wage schedule, which the customer can download from the state.

Then run the same command pointing at your files.

---

## Reading the result

| Output | What it is |
|---|---|
| `preflight.html` | **Send this to the customer.** One page, plain English. |
| `preflight.md` | Same content as text. |
| `preflight.json` | Machine-readable, for your records. |
| `*.xml` | The file they upload to the state portal. |

The **release gate** at the top says either:

- `HELD` — at least one blocker or error is open. Something must be fixed before filing. The report lists what.
- `RELEASED_FOR_HUMAN_ATTESTATION` — clean. A human still has to sign and upload it.

Exit code is `2` when held, `0` when released.

---

## What the tool will and won't do

**Will:** map job codes to the state's trade categories, check pay rates and benefits,
check the math, work out filing deadlines, build the upload file, and prove whether the
state's system will accept it.

**Won't:** log into the portal, upload anything, or sign the compliance statement.
A human does that. The signature is sworn under penalty of perjury — it must never be
automated. Tell customers this; it's a selling point, not a limitation.

**Confidence:** if it's unsure what trade a job code means, it says so and asks a human
rather than guessing. Those show up as "review" in the report.

---

## Folder guide

| Path | What |
|---|---|
| `plumbline/` | The code |
| `schema/extracted/` | The state's official XML rules, downloaded from NYSDOL |
| `fixtures/` | Sample input files (fictional company) |
| `tests/` | 20 correctness tests |

Reference data (trade categories, observed pay rates) lives in `../06_RESEARCH_DATA/`.
The tool finds it automatically.

---

## If you're not comfortable with terminals

Send me the customer's two files and I'll run it and walk you through the output.
That's a normal way to do the first few.
