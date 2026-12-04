# Certified Payroll Pre-Flight — 2026-11-11

**Release gate: `HELD`**  
Employees processed: **5**  
Findings: **1 blocker / 6 error / 4 warning / 1 info**  
Back-wage exposure detected: **$176.00**  
Filing-penalty exposure: **$6,100.00**

> The agent prepares and pre-flights. A human must sign the Statement of Compliance under penalty of perjury. Nothing is auto-submitted.

## 1. Classification mapping

| Internal code | Project type | NYSDOL category | Confidence | Status |
|---|---|---|---|---|
| `CARP` | Building | Carpenter - Building | 77% | review |
| `ELEC-3` | Building | Electrician | 99% | auto |
| `LAB` | Building | Laborer - Building | 75% | review |
| `LV-DATA` | Building | Electrician - Teledata | 70% | review |
| `OPER` | Heavy & Highway | Operating Engineer - Heavy & Highway | 91% | auto |
| `SM-SHOP` | Building | Sheetmetal - Building | 68% | review |

## 2. Findings

### [BLOCKER] ID003 — Dana R Okafor (E003)
Postal code '1123' invalid.
**Fix:** Must be exactly 5 digits.

### [ERROR] WAG001 — Luis A Ramirez (E002)
Carpenter - Building: base $32.00/hr is below required $38.60/hr.
**Fix:** Raise base by $6.60/hr and pay back wages.
**Estimated liability:** $105.60

### [ERROR] WAG002 — Luis A Ramirez (E002)
Carpenter - Building: supplement credit $23.00/hr below required $25.15/hr.
**Fix:** Pay $2.15/hr cash in lieu weekly, or document the plan.
**Estimated liability:** $34.40

### [ERROR] WAG001 — Luis A Ramirez (E002)
Laborer - Building: base $32.00/hr is below required $33.50/hr.
**Fix:** Raise base by $1.50/hr and pay back wages.
**Estimated liability:** $36.00

### [ERROR] REC001 — Peter S Kowalski (E004)
Register gross $4316.80 vs hours x rates $3916.80 (difference $400.00).
**Fix:** Reconcile timesheet hours/classifications to the payroll register before certifying.

### [ERROR] REC003 — Peter S Kowalski (E004)
Gross $4316.80 - deductions $1071.25 != net $2845.55.
**Fix:** Add the missing deduction lines (FICA, SDI, union dues, etc.).

### [ERROR] REC003 — Ana M Ferreira (E005)
Gross $2360.00 - deductions $645.46 != net $1799.54.
**Fix:** Add the missing deduction lines (FICA, SDI, union dues, etc.).

### [WARNING] CLS002 — Luis A Ramirez (E002)
Job code 'CARP' -> 'Carpenter - Building' at 77% confidence.
**Fix:** Human must confirm the craft and Building vs Heavy & Highway.

### [WARNING] CLS002 — Luis A Ramirez (E002)
Job code 'LAB' -> 'Laborer - Building' at 75% confidence.
**Fix:** Human must confirm the craft and Building vs Heavy & Highway.

### [WARNING] CLS002 — Dana R Okafor (E003)
Job code 'SM-SHOP' -> 'Sheetmetal - Building' at 68% confidence.
**Fix:** Human must confirm the craft and Building vs Heavy & Highway.

### [WARNING] CLS002 — Ana M Ferreira (E005)
Job code 'LV-DATA' -> 'Electrician - Teledata' at 70% confidence.
**Fix:** Human must confirm the craft and Building vs Heavy & Highway.

### [INFO] APP001 — Dana R Okafor (E003)
Worker flagged as NYS registered apprentice.
**Fix:** Verify active registration and the journeyman:apprentice ratio for this craft on this project.

## 3. Filing deadlines

| PRC | Project | Cadence | Period end | Due | Grace ends | State | Penalty days | Exposure |
|---|---|---|---|---|---|---|---|---|
| 2026005678 | Route 9 Culvert Rehabilitation | 30-day (statutory) | 2026-09-13 | 2026-09-13 | 2026-09-27 | **overdue** | 45 | $4,500.00 |
| 2026001234 | Bronx HS Boiler Replacement | weekly (contract) | 2026-10-12 | 2026-10-12 | 2026-10-26 | **overdue** | 16 | $1,600.00 |
| 2026009012 | Yonkers Library ADA Upgrade | 30-day (statutory) | 2026-11-04 | 2026-11-04 | 2026-11-18 | **in_grace** | 0 | $0.00 |

## 4. Emitted files & schema validation

- `2026001234_WE_2026-11-08.xml` — **FAIL** against NYSDOL_CertPayroll XSD v2.0
    - /ProjectRollup/employeeWorkWeeks/employeeWorkWeek/employee/address/postalCode: '1123' does not match pattern [0-9]{5}
- `2026005678_WE_2026-11-08.xml` — **PASS** against NYSDOL_CertPayroll XSD v2.0
