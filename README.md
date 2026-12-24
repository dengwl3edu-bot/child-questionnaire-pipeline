# child-questionnaire-pipeline

**A reproducible questionnaire-scoring and quality-control pipeline for child development research.**

Parent-report questionnaires are the backbone of a lot of child development research, and the scoring step is where quiet errors get in: a reverse-keyed item scored the wrong way round, a blank cell treated as zero, a typo of `7` on a 0–3 item, a family that submitted the form twice. None of these crash a script. They just move the numbers.

This pipeline scores questionnaires the way a scale manual says to, and **reports** every problem it finds rather than silently fixing it. It was written from scratch as a stand-alone demo. The idea came from data-management problems I met during my PhD on language development in preschool children with autism; it contains no code, data or scale content from that project.

> All data in this repository are **synthetic**. The two scales are **invented** for the demo. They copy the *structure* of real instruments (Likert items, reverse-keyed items, subscales, a missing-item rule), not their wording or scoring keys.

## Quick start

```bash
pip install -r requirements.txt
python -m src.make_synthetic              # 200 simulated children (+1 duplicate) -> data/synthetic/raw.csv
python -m src.run --input data/synthetic/raw.csv
pytest -q
```

## What it does

| Step | Module | Rule |
|---|---|---|
| Reverse keying | `src/scoring.py` | `x -> (min + max) - x` for each scale's reverse items; missing stays missing |
| Invalid values | `src/scoring.py`, `src/qc.py` | values outside the legal options (`7` on a 0–3 item, text, 1.5) are excluded from scoring **and** flagged. The raw file is never edited |
| Missing items | `src/scoring.py` | per subscale: if missing ≤ the manual's limit, prorate (`mean of answered × n items`); otherwise the subscale is missing. A total is only computed when every subscale is scorable |
| Range check | `src/qc.py` | every score is checked against its theoretical min/max |
| Duplicates | `src/qc.py` | the same `child_id` appearing twice is flagged for a human to resolve |
| Reliability | `src/reliability.py` | Cronbach's α per subscale (complete cases) |
| Audit log | `src/audit.py` | each run appends input SHA-256, row count, flag counts and package versions to `reports/audit_log.jsonl` |

## Output

```
reports/
├── scores.csv            one row per submission: subscales, totals, n missing per subscale
├── flags.csv             one row per problem: row, child_id, check, column, value, detail
├── summary.md            flags by type, descriptives, alpha, group means
├── figures/totals_by_group.png
└── audit_log.jsonl       append-only run history
```

On the bundled synthetic data the run reports 201 rows and 14 flags: 6 impossible item values (all six that were injected; a test locks this in across four seeds), 6 subscales with too many blanks, and the 2 rows of the duplicated child.

![Totals by group](reports/figures/totals_by_group.png)

## Design principles

1. **Flag, don't fix.** A questionable value is a question for a person, not a decision for a script. Nothing in `qc.py` changes data.
2. **Missing is missing.** Blank cells are detected with `pd.isna()`, never with `try: float(x)`. `float('nan')` succeeds, and every comparison with NaN is `False`, so `if x > max:` waves a missing value straight through a range check. There is a test for this (`test_why_isna_not_float_check`).
3. **No partial totals.** Summing whatever subscales happen to exist produces a number that looks valid and isn't. `sum(min_count=...)` plus an explicit check prevents it.
4. **Traceable.** Every run records exactly which input file (by hash) produced which flags.
5. **No real data, ever.** Real participant data does not belong in a public repository, de-identified or not. `.gitignore` blocks `data/real/`.

## Adapting it to a real scale

Add a `Scale(...)` to `src/scales.py`: item count, legal range, reverse items, subscales and the manual's missing-item limit. Scoring, QC and the summary pick it up automatically.

## Cross-check in R

`r/cross_check.R` re-scores the same file with the R package [PROscorerTools](https://github.com/cran/PROscorerTools), using scale definitions typed out separately. All six scores (four subscales, two totals) agree with the Python output, including which ones are missing.

```bash
Rscript r/cross_check.R
```

## Known limitations

- Duplicate submissions are flagged but not removed, so both copies stay in the descriptive statistics until a person decides which one to keep.
- Prorating assumes the missing items behave like the answered ones. A real scale should follow the limit in its own manual.
- The two groups are simulated with a built-in difference. The group means show that the pipeline runs; they are not a finding.

## Related tools

[PROscorerTools](https://github.com/cran/PROscorerTools) (R) and [scorify](https://pypi.org/project/scorify/) (Python) also score questionnaires. This project is a small demo focused on flagging problems and leaving an audit trail.

## How it was made

Written with AI-assisted coding tools. The scoring and flagging rules are checked by the unit tests in `tests/`.

## Roadmap

- [ ] McDonald's ω alongside α
- [ ] One-page HTML report (Quarto)
- [ ] Short analysis of a public dataset (UCI autism screening, AQ-10)

## License

MIT. See `LICENSE`.
