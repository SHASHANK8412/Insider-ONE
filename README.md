# How often are the skill tags right?

A check of a model's skill tags on 50 job descriptions.

| File | What it is |
|---|---|
| `writeup.pdf` | One-page write-up: the check, the numbers, three failure patterns and the fix |
| `labels.xlsx` | Labels for each JD (tags right / wrong / missing), plus error list, summary and synonym table |
| `labels.csv` | Same labels as CSV |
| `check_tags.py` | Code that applies the check and computes the numbers |
| `data/` | The provided dataset and skill list (made up) |

## Headline numbers

| Measure | Count | Rate |
|---|---|---|
| Tags right (synonyms allowed) | 172 / 200 | 86.0% |
| Tags right (exact list name only) | 154 / 200 | 77.0% |
| Tags wrong | 28 / 200 | 14.0% |
| Required skills missed | 25 / 177 | 14.1% |
| JDs fully correct | 14 / 50 | 28.0% |

## Reproduce

```bash
pip install pandas openpyxl
cd data && python ../check_tags.py
```

Tools: Claude (AI assistant) drafted the counting script and helped draft the write-up. The labelling rules and synonym decisions were reviewed by me, and I spot-checked rows against the JDs.
