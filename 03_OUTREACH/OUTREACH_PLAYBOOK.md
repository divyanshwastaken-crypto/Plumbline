# Plumbline — Outreach Playbook

**Read the compliance section before sending anything.**

---

## 0. The strategic instruction: do NOT mail 15,408 people first

You have 15,408 registered contractors, but only **4,442 of them actually filed certified
payroll in 2026**. Your entire reachable, qualified, in-market universe is small and
finite. There is no second chance at a first impression with a list this size — the
New York prevailing-wage contractor community is tight, and the same names appear on
every association roster and every GC's sub list.

**Burn it with a generic blast and the niche is dead.** Run the ladder below instead.

| Stage | Volume | Channel | Gate to advance |
|---|---|---|---|
| 1. Design partners | 12 | Phone + hand-written note | 3 say "yes, do my next payroll week" |
| 2. Paid pilot | 40 | Personal email, 1:1 | ≥5 convert to paid |
| 3. Warm expansion | 400 (T1+T2) | Email + direct mail | ≥2% reply, ≥0.5% demo |
| 4. Scale | 3,600 (T3) | Segmented email | Sustained ≥1.5% reply |
| 5. Long tail | 10,860 (T4) | Direct mail + association partners | Only after 1–4 work |

At stage 1 you are not selling. You are asking them to let you run one payroll week
through the pre-flight engine and show them what it finds. That is the whole pitch.

---

## 1. The offer (this is what makes it work)

> **Send us one payroll week that already gave you trouble. We'll run it through the
> state's own XML schema and send back a one-page list of everything that would have
> failed upload — free, no login, no contract.**

Why this converts:
- Zero switching cost. They keep ADP/QBO/Points North/LCPtracker.
- Zero risk. You never touch their portal credentials.
- The proof is *their own data*, not your slideware.
- It is genuinely useful even if they never buy.

The deliverable they receive is the `preflight.html` report the agent already produces.

---

## 2. Sequence — T1-acute (468 accounts)

These have either a state-recorded wage assessment / prior labor-law determination, or
projects listed Active with a future end date and no payroll week on file for 45+ days.

**Never accuse.** The state's own dataset warns its project attributes may be inaccurate.
Projects get paused, closed late, and mis-dated. Frame everything as "worth a look."

### Email 1 — the specific observation (day 0)

> **Subject:** quick question about your Article 8 payroll filings
>
> Hi {{first_name}} —
>
> I pulled NYSDOL's public certified-payroll data while researching how contractors are
> handling the new electronic filing mandate. {{business_name}} shows up with
> {{active_projects}} active projects, so I assume the weekly reporting is landing on
> one person's desk.
>
> We built a pre-flight tool: you send a payroll export, it maps your job codes to the
> state's 234 work categories, checks the rates and supplements against the schedule,
> and validates the XML against NYSDOL's actual XSD before you upload.
>
> Most weeks we run, it finds something — a classification split across Building vs
> Heavy & Highway, a supplement credit that doesn't annualize, or a gross that doesn't
> tie to hours × rates.
>
> Want me to run one week for you, free? Reply with a payroll register and the matching
> timesheet and I'll send back a one-page report. No login, no contract, we never need
> your portal password.
>
> {{sender_name}}
> Plumbline · {{mailing_address}}
> Not affiliated with NYSDOL. Reply "stop" and I won't email again.

### Email 2 — the schema trap (day 4, non-responders)

> **Subject:** the `<deductions>` thing that fails NYSDOL uploads
>
> Short one. Three things in NYSDOL's bulk-upload spec that catch people out:
>
> 1. The formatting guide calls the field `deductionGrossEarnings`. The XSD actually
>    requires `deductionsGrossEarnings`. One letter, failed upload.
> 2. The guide lists deductions as optional. The XSD requires the `<deductions>`
>    container even when it's empty.
> 3. The portal appends `-1`, `-2` to a reused PRC number — but the schema requires
>    exactly 10 characters, so those projects can't be bulk-uploaded at all.
>
> We validate against the real XSD, so you find out before the portal does.
>
> Offer stands: one payroll week, free, one-page report.
>
> {{sender_name}} · Plumbline · {{mailing_address}} · reply "stop" to opt out

### Email 3 — the deadline math (day 9, non-responders)

> **Subject:** the 30-day clock runs from project start, not from your pay week
>
> The part that surprised most contractors we talked to: NYSDOL's due dates are driven
> by the **project start date** you entered when you created the project in the portal —
> not your payroll calendar. Every 30 days, with a 14-day grace period, then $100/day.
>
> If you're running 20+ projects, that's 20+ independent clocks, and none of them line
> up with your Friday payroll run.
>
> We built a deadline board that reads your project start dates and tells you which
> clock is about to go off. Happy to send you yours — I just need your project list.
>
> {{sender_name}} · Plumbline · {{mailing_address}} · reply "stop" to opt out

### Break-up (day 16)

> **Subject:** closing the file
>
> I'll stop here. If certified payroll ever becomes the thing that eats your Tuesday,
> the free pre-flight offer is open — one week, one page, no strings.
>
> {{sender_name}} · Plumbline · {{mailing_address}} · reply "stop" to opt out

---

## 3. Sequence — T2-high-load (377 accounts, 10+ concurrent projects)

Lead with volume, not risk. These are competent operators; the pain is throughput.

> **Subject:** {{active_projects}} projects, one payroll person?
>
> {{business_name}} has {{active_projects}} projects listed active in NYSDOL's certified
> payroll portal. At that count the reporting is usually one person and a spreadsheet,
> and the failure mode isn't ignorance — it's that nobody has time to check every
> classification split before the upload.
>
> We pre-flight the whole portfolio in one pass: job codes → the state's work categories,
> rates and supplements vs the schedule, hours × rates vs register gross, and XML
> validated against NYSDOL's XSD. You get a queue of only the weeks that need a human.
>
> Can I run one week free so you can see the output?
>
> {{sender_name}} · Plumbline · {{mailing_address}} · reply "stop" to opt out

---

## 4. Sequence — T4-registered-not-filing (10,860 accounts)

Registered for public work, no 2026 filings found. Either not on covered work yet, or
about to hit the mandate for the first time. **Do not imply they're delinquent.**

> **Subject:** registered for NY public work — set up for the e-payroll portal?
>
> You're on NYSDOL's public work contractor registry, which since December 31 2025 means
> certified payroll has to go through the state's electronic portal for any Article 8 job.
>
> When the first covered job lands, the setup is the hard part: mapping your job codes to
> the state's work categories, getting supplements and annualization right, and producing
> XML the portal will accept.
>
> We do that setup once and then pre-flight every week after. Want the one-page setup
> checklist? Reply "checklist" and it's yours, no call required.
>
> {{sender_name}} · Plumbline · {{mailing_address}} · reply "stop" to opt out

---

## 5. Direct mail variant (you have postal addresses for all 15,408)

Direct mail is the stronger channel here and sidesteps deliverability entirely.
Construction offices read mail; owners are often not at a desk.

**Format:** one-page letter, plain envelope, hand-signed. Cost ~$0.75–1.10/piece.
Test 200 against T1 before committing.

> {{business_name}}
> {{address}}, {{city}} {{state}} {{zip}}
>
> Re: your Article 8 certified payroll
>
> Since December 31, 2025 every contractor on New York public work has to file certified
> payroll through NYSDOL's electronic portal. Most of the contractors we've spoken to
> are doing it by hand, and the rejections come from the same handful of places:
> job codes that don't match the state's work categories, supplements that don't
> annualize, and XML that doesn't match the state's schema.
>
> We built a tool that checks all of it before you upload. It doesn't replace your
> payroll system and it never needs your portal password.
>
> **We'll pre-flight one payroll week for you, free.** Mail or email us a payroll
> register and the matching timesheet, and we'll send back a one-page report showing
> exactly what would have failed.
>
> {{sender_name}}, Plumbline
> {{phone}} · {{email}} · {{website}}
> {{mailing_address}}
>
> Not affiliated with the New York State Department of Labor.
> If you'd rather not hear from us again, call or write and we'll remove you.

---

## 6. Compliance requirements — non-negotiable

**US CAN-SPAM (applies to every email above):**
- Accurate "From", reply-to, and routing. No deceptive subject lines.
- Valid physical postal address in every message — `{{mailing_address}}` is mandatory.
- Working opt-out, honored within 10 business days. "Reply stop" is acceptable for
  low-volume 1:1 send; use a real unsubscribe link once you use an ESP at volume.
- Identify the message as an advertisement where applicable.
- You are liable for what an agency sends on your behalf.

**Do not:**
- Buy or scrape consumer email lists. Use business contact data.
- State or imply that a company has violated the law. Public project data is
  explicitly flagged by NYSDOL as potentially inaccurate.
- Imply endorsement by, or affiliation with, NYSDOL.
- Send to EU/UK addresses without a GDPR/PECR lawful basis — this list is US-only; keep it that way.
- Send from a new domain at volume. Warm it for 3–4 weeks; cap at ~50/day/domain initially.

**Data handling (this is payroll data — it is sensitive):**
- The agent processes SSN last-4, DOB, addresses and wages. Encrypt at rest, TLS in transit.
- Written DPA before a prospect sends you a real register. Offer redacted samples first.
- Never ask for portal credentials. The human uploads and the human signs.
- Publish a retention policy (suggest: delete raw uploads 30 days after the filing is accepted).

**The attestation line you must never cross:**
The Statement of Compliance is sworn under penalty of perjury. The agent prepares it;
a human signs it. Never auto-submit, never auto-sign. This is both the law and your
best trust argument — lead with it in sales conversations.

---

## 7. What to measure

| Metric | Target | Kill criterion |
|---|---|---|
| T1 reply rate | ≥4% | <1.5% after 150 sends |
| Free pre-flight → paid | ≥20% | <8% after 25 pre-flights |
| Pre-flight finds ≥1 real error | ≥70% of weeks | <40% (offer isn't landing) |
| Time to first paid customer | ≤6 weeks | >12 weeks |
| Net revenue retention | ≥100% | monthly churn >4% |

If the free pre-flight finds nothing in most weeks, the thesis is wrong — stop and
re-research rather than scaling spend.
