"""
Map a contractor's internal job/cost codes to NYSDOL work categories.

The taxonomy is not hand-written: it is the 234 category strings that actually
appear in NYSDOL's public certified-payroll filings, with their observed
frequency used as a disambiguation prior.

Critical domain rule implemented here
-------------------------------------
The same internal code ("LAB", "Carpenter", "Operator") resolves to a DIFFERENT
official category depending on whether the project is Building or Heavy &
Highway -- and those carry different wage schedules. A text-only matcher gets
this wrong, which is the single most expensive error class in prevailing wage
(underpayment findings + interest + 25% civil penalty). So project type is a
first-class input, not an afterthought.

AI boundary: this module *proposes* mappings with calibrated confidence.
Anything below the auto threshold goes to a human review queue. It never
silently guesses, and it never does wage arithmetic (see wages.py).
"""
from __future__ import annotations
import json, os, re, difflib
from dataclasses import dataclass

AUTO_ACCEPT = 0.90
REVIEW_FLOOR = 0.62

# Trade shorthand seen in real contractor exports.
TRADE_SYNONYMS = {
    "elec": "electrician", "elecman": "electrician", "ibew": "electrician",
    "wireman": "electrician", "inside wireman": "electrician",
    "carp": "carpenter", "carpenter": "carpenter", "ubc": "carpenter",
    "lab": "laborer", "labor": "laborer", "laborer": "laborer", "liuna": "laborer",
    "op": "operating engineer", "oper": "operating engineer", "operator": "operating engineer",
    "oiler": "operating engineer", "iuoe": "operating engineer",
    "equip operator": "operating engineer", "heavy equip": "operating engineer",
    "sm": "sheetmetal", "sheet metal": "sheetmetal", "smw": "sheetmetal",
    "tin knocker": "sheetmetal", "sheetmetal": "sheetmetal",
    "plumb": "plumber", "plumber": "plumber", "pipefitter": "plumber pipefitter",
    "ua": "plumber", "steamfit": "steamfitter", "steamfitter": "steamfitter",
    "hvac": "steamfitter hvac", "roof": "roofer", "roofer": "roofer",
    "iw": "ironworker", "iron": "ironworker", "ironworker": "ironworker",
    "rebar": "ironworker", "paint": "painter", "painter": "painter",
    "mason": "mason", "brick": "mason", "bricklayer": "mason", "cement": "mason",
    "teamster": "teamster", "driver": "teamster", "truck": "teamster",
    "dump": "teamster all dump trucks", "glazier": "glazier",
    "insul": "insulator", "insulator": "insulator", "heat frost": "insulator",
    "asbestos": "asbestos worker", "abatement": "asbestos worker",
    "demo": "laborer demolition", "demolition": "laborer demolition",
    "flag": "laborer flagman", "flagger": "laborer flagman", "flagman": "laborer flagman",
    "traffic": "laborer flagman", "striping": "laborer line striping",
    "asphalt": "laborer asphalt", "paving": "laborer asphalt",
    "concrete": "laborer concrete", "survey": "survey crew",
    "lineman": "lineman electrician", "groundman": "lineman electrician groundman",
    "drywall": "carpenter acoustic drywall", "taper": "painter drywall taper",
    "acoustic": "carpenter acoustic drywall", "tile": "mason tile setter",
    "sprinkler": "plumber steam sprinkler fitter", "fire sprinkler": "plumber steam sprinkler fitter",
    "teledata": "electrician teledata", "low voltage": "electrician teledata",
    "data": "electrician teledata", "security": "electrician teledata",
    "fire alarm": "electrician teledata",
}

HEAVY_TOKENS = ("heavy", "highway", "hwy", "heavy & highway")
BUILDING_TOKENS = ("building", "bldg")


def _tok(s: str) -> list[str]:
    s = (s or "").lower()
    s = s.replace("&", " ").replace("/", " ").replace("-", " ").replace("_", " ")
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return [t for t in s.split() if t]


@dataclass
class Mapping:
    internal_code: str
    category: str | None
    confidence: float
    status: str          # auto | review | blocked
    rationale: str
    alternates: list


class Classifier:
    def __init__(self, taxonomy_path: str):
        raw = json.load(open(taxonomy_path))
        self.cats = []
        total = 0
        for r in raw:
            c = r.get("work_category")
            if not c:
                continue
            n = int(r.get("n", 1))
            total += n
            self.cats.append({"name": c, "n": n, "tokens": set(_tok(c))})
        for c in self.cats:
            c["prior"] = c["n"] / total
        self.by_name = {c["name"]: c for c in self.cats}

    def _expand(self, code: str) -> str:
        raw = (code or "").strip().lower()
        # strip leading numeric cost-code prefixes e.g. "16-100 Electrician"
        raw = re.sub(r"^[\d\.\-]+\s*", "", raw)
        raw = re.sub(r"\blocal\s*\d+\b", "", raw)
        # strip trailing grade/level/step suffixes: "ELEC-3", "CARP 2", "LAB1"
        raw = re.sub(r"[\s\-_#]*\d+\s*$", "", raw).strip()
        raw = re.sub(r"\s+", " ", raw)
        if raw in TRADE_SYNONYMS:
            return TRADE_SYNONYMS[raw]
        for k, v in sorted(TRADE_SYNONYMS.items(), key=lambda x: -len(x[0])):
            if re.search(r"\b" + re.escape(k) + r"\b", raw):
                raw = raw.replace(k, v)
        return re.sub(r"\s+", " ", raw).strip()

    def map(self, internal_code: str, project_type: str = "Building",
            llm=None) -> Mapping:
        expanded = self._expand(internal_code)
        q = set(_tok(expanded))
        if not q:
            return Mapping(internal_code, None, 0.0, "blocked",
                           "Empty job code — cannot classify.", [])

        want_heavy = project_type.lower().startswith("heavy")
        scored = []
        for c in self.cats:
            ct = c["tokens"]
            overlap = len(q & ct)
            if overlap == 0:
                continue
            jac = overlap / len(q | ct)
            seq = difflib.SequenceMatcher(None, expanded, c["name"].lower()).ratio()
            base = 0.55 * jac + 0.35 * seq + 0.10 * min(1.0, c["prior"] * 40)

            is_heavy = bool(ct & {"heavy", "highway"})
            is_bldg = "building" in ct
            # project-type agreement is decisive
            if want_heavy and is_heavy:
                base += 0.30
            elif want_heavy and is_bldg:
                base -= 0.35
            elif (not want_heavy) and is_bldg:
                base += 0.18
            elif (not want_heavy) and is_heavy:
                base -= 0.35

            # exact-name match is authoritative
            if expanded == c["name"].lower():
                base = 1.0
            scored.append((base, c))

        if not scored:
            return Mapping(internal_code, None, 0.0, "blocked",
                           f"No category shares any token with '{internal_code}'.", [])

        scored.sort(key=lambda x: -x[0])
        top_score, top = scored[0]
        runner = scored[1] if len(scored) > 1 else None
        conf = max(0.0, min(0.99, top_score))
        # ambiguity penalty: near-tie between Building and Heavy variants
        if runner and (top_score - runner[0]) < 0.06:
            conf = min(conf, 0.74)

        alts = [{"category": c["name"], "score": round(s, 3)} for s, c in scored[1:4]]

        if conf >= AUTO_ACCEPT:
            status, why = "auto", f"Strong match on '{expanded}' for {project_type} project."
        elif conf >= REVIEW_FLOOR:
            status = "review"
            why = (f"Plausible match on '{expanded}' but not decisive "
                   f"(margin {round(top_score - (runner[0] if runner else 0), 3)}). "
                   f"Confirm the craft and the Building/Heavy & Highway split.")
            if llm is not None:
                try:
                    pick = llm(internal_code, project_type, [top["name"]] + [a["category"] for a in alts])
                    if pick in self.by_name:
                        return Mapping(internal_code, pick, 0.85, "review",
                                       "LLM suggestion — still requires human confirmation.", alts)
                except Exception:
                    pass
        else:
            status, why = "blocked", f"Low confidence for '{internal_code}'. Human must assign."

        return Mapping(internal_code, top["name"], round(conf, 3), status, why, alts)


def llm_from_env():
    """Optional LLM hook for the ambiguous band. Deterministic core never depends on it."""
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        return None
    import urllib.request

    def ask(code, project_type, options):
        body = {
            "model": os.environ.get("PLUMBLINE_MODEL", "gpt-4o-mini"),
            "temperature": 0,
            "messages": [
                {"role": "system", "content":
                 "You map construction job codes to exact NYSDOL prevailing-wage work "
                 "categories. Reply with ONLY one of the provided options, verbatim. "
                 "If unsure, reply UNSURE."},
                {"role": "user", "content":
                 f"Project type: {project_type}\nInternal job code: {code}\n"
                 f"Allowed categories:\n" + "\n".join(options)},
            ],
        }
        req = urllib.request.Request(
            "https://api.openai.com/v1/chat/completions",
            data=json.dumps(body).encode(),
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            out = json.loads(r.read())
        txt = out["choices"][0]["message"]["content"].strip()
        return None if txt == "UNSURE" else txt

    return ask
