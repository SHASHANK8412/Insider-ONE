"""Check a job board's skill tags against each job description.

Rules (see writeup):
  * A skill the JD asks for is either REQUIRED or NICE-TO-HAVE, read from the
    sentence it appears in.
  * A model tag is CORRECT if it maps (exactly or via the synonym table) to a
    skill on the list AND that skill appears in the JD (required or nice).
  * A tag is WRONG if it is not on the list and has no synonym (e.g. soft
    skills like "Teamwork"), or it maps to a list skill the JD never mentions.
  * A MISS is a REQUIRED skill with no matching tag. An untagged nice-to-have
    is logged as "missed_optional" but does not count as a miss.
  * Synonyms count as correct (lenient). They are also counted separately
    because an off-list name ("Node") will not match a student's "Node.js"
    (strict view).
"""
import re
import pandas as pd

SKILLS = [s for s in pd.read_csv("skill_list.csv")["skill"].dropna()]
SKILL_SET = set(SKILLS)

# Off-list name -> list skill. Only names that unambiguously mean one list skill.
SYNONYMS = {
    "Node": "Node.js",
    "JS": "JavaScript",
    "Excel": "Microsoft Excel",
    "Postgres": "PostgreSQL",
    "Financial Modeling": "Financial Modelling",
    "ML": "Machine Learning",
    "API": "REST APIs",
    "Social Media": "Social Media Marketing",
}

REQ_PATTERNS = [
    r"We need someone who knows (.+?)\.(?=\s|$)",
    r"You will use (.+?) every day\.",
    r"You must be comfortable with (.+?)\.(?=\s|$)",
    r"Required: (.+?)\.(?=\s|$)",
]
NICE_PATTERNS = [
    r"Nice to have: (.+?)\.(?=\s|$)",
    r"Bonus if you have used (.+?)\.(?=\s|$)",
    r"(?:^|\. )([A-Z][^.]*(?:\.js)?[^.]*?) is a plus, not a must\.",
]


def split_list(text):
    parts = re.split(r",\s*|\s+and\s+", text)
    return [p.strip() for p in parts if p.strip()]


def extract(desc, patterns):
    found = []
    for pat in patterns:
        for m in re.finditer(pat, desc):
            for item in split_list(m.group(1)):
                if item in SKILL_SET:
                    found.append(item)
                else:
                    raise ValueError(f"Unlisted skill in JD text: {item!r}")
    return found


def classify_wrong(tag, canonical, desc):
    if canonical is None:
        return "off_list_soft_skill"
    return "unrelated_skill"  # on the list but not in the JD


df = pd.read_csv("jds.csv")
rows, errors = [], []
for _, r in df.iterrows():
    desc = r["description"]
    required = extract(desc, REQ_PATTERNS)
    nice = extract(desc, NICE_PATTERNS)
    mentioned = set(required) | set(nice)
    tags = [t.strip() for t in r["model_tags"].split(";") if t.strip()]

    correct, correct_syn, wrong = [], [], []
    hit = set()
    for t in tags:
        canon = t if t in SKILL_SET else SYNONYMS.get(t)
        if canon and canon in mentioned:
            correct.append(t if t == canon else f"{t} (= {canon})")
            if t != canon:
                correct_syn.append(t)
                errors.append((r.jd_id, "synonym_off_list", t, canon))
            hit.add(canon)
        else:
            kind = classify_wrong(t, canon, desc)
            wrong.append(t)
            errors.append((r.jd_id, kind, t, canon or ""))
    missed = [s for s in required if s not in hit]
    missed_opt = [s for s in nice if s not in hit]
    for s in missed:
        errors.append((r.jd_id, "missed_required", s, s))
    correct_nice = [s for s in hit if s in nice]

    rows.append({
        "jd_id": r.jd_id, "title": r.title,
        "required_in_jd": "; ".join(required),
        "nice_to_have_in_jd": "; ".join(nice),
        "model_tags": "; ".join(tags),
        "tags_right": "; ".join(correct),
        "tags_wrong": "; ".join(wrong),
        "missing_required": "; ".join(missed),
        "missing_nice_to_have (not counted)": "; ".join(missed_opt),
        "n_tags": len(tags), "n_right": len(correct),
        "n_right_via_synonym": len(correct_syn),
        "n_right_nice_to_have": len(correct_nice),
        "n_wrong": len(wrong), "n_required": len(required),
        "n_missed": len(missed), "n_missed_nice": len(missed_opt),
    })

labels = pd.DataFrame(rows)
err = pd.DataFrame(errors, columns=["jd_id", "error_type", "tag_or_skill", "list_skill"])

T = labels.sum(numeric_only=True)
summary = {
    "JDs checked": len(labels),
    "Model tags": int(T.n_tags),
    "Tags right (lenient, synonyms OK)": int(T.n_right),
    "  of which off-list synonyms": int(T.n_right_via_synonym),
    "  of which nice-to-have skills": int(T.n_right_nice_to_have),
    "Tags right (strict, exact list name)": int(T.n_right - T.n_right_via_synonym),
    "Tags wrong": int(T.n_wrong),
    "Precision lenient": T.n_right / T.n_tags,
    "Precision strict": (T.n_right - T.n_right_via_synonym) / T.n_tags,
    "Required skills in JDs": int(T.n_required),
    "Required skills missed": int(T.n_missed),
    "Miss rate (required)": T.n_missed / T.n_required,
    "Nice-to-have skills in JDs": int(labels.n_missed_nice.sum() + T.n_right_nice_to_have),
    "Nice-to-have untagged (not counted)": int(T.n_missed_nice),
    "JDs with all tags right and nothing missed": int(((labels.n_wrong == 0) & (labels.n_missed == 0)).sum()),
}
by_type = err.error_type.value_counts()

if __name__ == "__main__":
    for k, v in summary.items():
        print(f"{k:45s} {v:.1%}" if isinstance(v, float) else f"{k:45s} {v}")
    print("\nErrors by type:\n", by_type.to_string())
    print("\nWrong tags by name:\n", err[err.error_type.isin(["off_list_soft_skill", "unrelated_skill"])].tag_or_skill.value_counts().to_string())
    print("\nMissed required by skill:\n", err[err.error_type == "missed_required"].tag_or_skill.value_counts().to_string())
    for t in ["off_list_soft_skill", "unrelated_skill", "synonym_off_list", "missed_required"]:
        print(t, sorted(set(err[err.error_type == t].jd_id)))

    with pd.ExcelWriter("labels.xlsx") as xw:
        labels.to_excel(xw, sheet_name="labels", index=False)
        err.to_excel(xw, sheet_name="errors", index=False)
        pd.DataFrame(list(summary.items()), columns=["metric", "value"]).to_excel(xw, sheet_name="summary", index=False)
        pd.DataFrame(sorted(SYNONYMS.items()), columns=["model_name", "list_skill"]).to_excel(xw, sheet_name="synonyms", index=False)
    labels.to_csv("labels.csv", index=False)
