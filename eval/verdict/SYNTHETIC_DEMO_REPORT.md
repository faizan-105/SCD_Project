# M11 synthetic branch demonstration

**Run date:** 6 December 2026<br>
**Engine:** `m11@v1`; weights: `course_project@v1`; rubric: `v3`<br>
**Classification:** synthetic software demonstration only; not human research, ground truth, market validation, or model accuracy.

## Results

- 20 generated cases, with five fixture inputs per verdict branch.
- 100 fictional student-like text responses generated from templates; no students were contacted or sampled.
- M11 verdict distribution: 5 `GO`, 5 `PIVOT`, 5 `NO-GO`, and 5 `INSUFFICIENT_EVIDENCE`.
- Intended-branch alignment: 20/20. This verifies that the selected deterministic inputs exercised the intended outcomes.
- Accuracy: **not calculated** (`null`). The reference classes were chosen to exercise code paths, not obtained from human review.

## Artifacts

- `cases.synthetic-demo.jsonl` — generated demo inputs and prominent synthetic labels.
- `build_synthetic_demo.py` — reproducible seeded fixture generator.
- `run_synthetic_demo.py` — posts the demo inputs to the M11 endpoint and records branch alignment only.
- `results.synthetic-demo.json` — saved endpoint output, including per-case verdict, score, confidence, gates, and engine versions.
- `cases.public-research.jsonl` and `REAL_WORLD_RESEARCH_20_IDEAS.md` — public sources and candidate concepts; neither contains local student responses or reviewed M11 verdicts.

## Reproduce

From the repository root, with the Compose stack running:

```powershell
python eval/verdict/build_synthetic_demo.py
docker compose --profile evaluation run --rm --entrypoint python verdict-eval /eval/run_synthetic_demo.py --cases /eval/cases.synthetic-demo.jsonl --url http://verdict:8000 --output /eval/results.synthetic-demo.json
```

Do not copy these generated responses into `cases.jsonl`, call them student interviews, or quote the 20/20 branch alignment as accuracy. The official human-label evaluation remains pending. Since `config/verdict.yaml` and `eval/verdict/baseline-config.yaml` currently have the same settings, a before/after comparison would also be uninformative until a genuinely changed configuration is evaluated on the same human-reviewed cases.
