# START HERE

Everything you need is in this folder. Read this page first. Ignore the rest until you need it.

---

## The idea in three sentences

Contractors who build government projects in New York have to file a weekly wage report
("certified payroll") to prove they paid workers the required rate. As of the end of
December 2025 the state made everyone file it electronically, and their payroll software
doesn't produce the right format — so a person re-types it by hand every week and fixes
rejections. **You sell a tool that does that conversion and checking automatically.**

Miss a filing and it's $100/day, and the state can hold the contractor's payment.
That's why they'll pay to make the problem go away.

---

## What's in this folder

| Folder | What it is | Do you need it now? |
|---|---|---|
| `01_THE_BRIEF.html` | The full research write-up. Open it in any browser. Has a searchable customer list built in. | Skim it once |
| `02_CUSTOMERS/` | **The customer lists.** Real companies, real addresses, real phone numbers. | **Yes — this is the gold** |
| `03_OUTREACH/` | What to say. Phone script + email letters + legal rules. | **Yes** |
| `04_THE_AGENT/` | The working software. | Only when someone says yes |
| `05_SAMPLE_OUTPUT/` | What the software produces. Open `preflight.html` to see the report a customer gets. | Yes — this is your demo |
| `06_RESEARCH_DATA/` | Raw data and the scripts that made the numbers. | No. Backup only. |

**If you only open two things:** `02_CUSTOMERS/CALL_FIRST_468_acute.csv` and
`05_SAMPLE_OUTPUT/preflight.html`.

---

## The customer lists, explained

New York publishes a list of every contractor registered to do government work.
I pulled all 15,408 and sorted them by how likely they are to buy.

| File | Count | Who they are |
|---|---|---|
| `CALL_FIRST_468_acute.csv` | 468 | Already penalized for wage issues, **or** have jobs where filings look overdue. Most likely to care. |
| `NEXT_377_high_load.csv` | 377 | Running 10+ government jobs at once. Drowning in paperwork. |
| `LATER_3669_active_filers.csv` | 3,669 | Filing regularly. Your steady market. |
| `NURTURE_10860_not_yet_filing.csv` | 10,860 | Registered but haven't filed yet. Haven't hit the problem. Low priority. |
| `ALL_15408_prospects.csv` | 15,408 | Everything combined. |

Every row has: company name, mailing address, phone, and a column called
`tier_rationale` explaining **why** they're on that list. Read that column before you call.

**There are no email addresses.** The state doesn't publish them and I didn't invent any.
You have phone numbers and postal addresses. Start with phone.

---

# THE PROCEDURE

## Week 1 — prove people want this (costs almost nothing)

**Step 1. Open the demo report.**
Open `05_SAMPLE_OUTPUT/preflight.html` in your browser. This is what a customer receives.
Understand what you're showing them. It's one page: what's wrong, and how to fix it.

**Step 2. Pick 20 companies from `CALL_FIRST_468_acute.csv`.**
Sort by the `score` column, highest first. Read each one's `tier_rationale` so you know
why you're calling. Prefer ones near you if possible.

**Step 3. Call them. Don't email. Call.**
Use `03_OUTREACH/CALL_SCRIPT.md`. It's one page. You are not selling anything.
You are asking one question: *"Can I check one payroll week for you, free?"*

Ask for the office manager or whoever handles payroll — not the owner.

**Step 4. Log every call in a spreadsheet.**
Columns: company, date, who you spoke to, what they said, follow-up date.
You're listening for one thing: **do they describe the pain in their own words?**
Write down their exact phrases. Those phrases become your marketing.

**Step 5. Judge the result honestly.**

| Outcome after 20 calls | What it means | What to do |
|---|---|---|
| 3+ say "yes, check a week" | The idea has legs | Go to Week 2 |
| 1–2 say yes, rest polite | Weak but alive | Call 20 more from the same list |
| 0 say yes, nobody describes the pain | **The idea is wrong** | Stop. Don't spend money. Tell me and we'll re-research. |

Do not skip this step. Do not build a website. Do not buy a domain. Call twenty people.

---

## Week 2 — deliver the free checks

**Step 6. Get their data.**
Ask for two files from one payroll week: the payroll register (the money) and the
timesheet (the hours). Excel or CSV is fine. The tool itself only reads CSV, so save Excel files as CSV first; a PDF export has to be converted to CSV before it can be used. Tell them they can black out
worker names and SSNs for this first look.

**Step 7. Run it through the tool.**
Instructions are in `04_THE_AGENT/RUN_ME.md`. If you're not comfortable with command
lines, send me the files and I'll run it and explain the output.

**Step 8. Send them the one-page report.**
That's `preflight.html`. Add two sentences by hand: what you found, and what it would
have cost them. Nothing else. No pitch deck.

**Step 9. Ask the closing question.**
*"Want me to do this every week? It's $149 a month for up to 5 jobs, $449 if you're
running more."* Then be quiet and let them answer.

**Step 10. Judge again.**
If 5 of your free checks turn into at least 1 paying customer, you have a business.
If nobody pays after 10 free checks, the pain is real but not painful enough to buy —
raise the price of the problem (lead with the $100/day and held payments) or move on.

---

## Week 3+ — only now do you scale

**Step 11.** Work the rest of the 468, then the 377.
**Step 12.** Then the 3,669 by email — but only after you know what wording works.
**Step 13.** The 10,860 by postal mail, last, if ever.

---

## Three rules that will save you

**1. Never tell a company they broke the law.**
The "overdue" flags come from public state data, and the state itself warns its project
dates can be wrong. Jobs get paused and closed late. Say *"this might be worth a look"* —
never *"you're in violation."* One wrong accusation and word travels.

**2. Never ask for their state portal password.**
You check the file; they upload it and they sign it. The signature is a sworn legal
statement — it must be a human, always. Saying this out loud builds trust fast.

**3. Don't blast the whole list.**
Your real market is 4,442 companies who actually file, and they all know each other through
trade associations and general contractors. You get one first impression. Twenty phone
calls first, always.

---

## What it costs you to test this

- 20 phone calls: your time
- The software: already built, in this folder, free to run
- Total cash required to find out if this works: **$0**

Don't spend money until Step 10 tells you to.

---

## If you get stuck

Tell me which step number you're on and what happened. Useful things I can do next:

- Run a real customer's payroll files through the tool and explain the output
- Write the 20 call scripts personalized with each company's actual filing history
- Build the piece that loads real wage rates by county and trade (the hardest remaining part)
- Turn the tool into a website where customers upload files themselves

---

*Not affiliated with the New York State Department of Labor. The sample company and worker
names in the demo are fictional. Customer lists come from public New York State open data.*
