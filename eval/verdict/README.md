# M11 verdict evaluation

`cases.jsonl` is reserved for human-reviewed evaluation cases. Do not populate `human_verdict` with generated, randomized, or AI-proposed labels. The separate `cases.synthetic-demo.jsonl` fixture and [`SYNTHETIC_DEMO_REPORT.md`](SYNTHETIC_DEMO_REPORT.md) exercise deterministic branches only; their output deliberately has no accuracy metric and must not be used as a human confusion matrix.

This evaluation compares the deterministic engine with a team-reviewed verdict set. The team must create `cases.jsonl` from real validation examples and agree on the human labels before running it. Do not put model-generated predictions in `human_verdict`.

**Reviewed aggregate record (2026-12-06):** `VERDICT_TUNING.md` records the team's supplied 38-case comparison (Faizan Ahmed and Abdul Mueed), including confusion matrices and the decision to keep thresholds 70/50/1.5. Those aggregate notes do not include the raw 38 request rows or result JSON, so `cases.jsonl` remains empty and the Jenkins nightly evaluator cannot reproduce those metrics yet. The labels began as AI drafts and were then human-confirmed; do not describe the comparison as blinded or independent.

Each line is one JSON object with a unique `case_id`, a `human_verdict` (`GO`, `PIVOT`, `NO-GO`, or `INSUFFICIENT_EVIDENCE`), and a `request` matching the M11 `POST /verdict` body. The body includes all six score dimensions (`score`, `confidence`, `evidence_ids`, and optional `reason`), plus the evidence, feasibility, blocker, and duplicate fields. Include all four verdict classes so the matrix represents clear GO, borderline/PIVOT, clear NO-GO, and thin-evidence examples. Keep the same reviewed cases and score inputs for the before and after runs. The default minimum is 20 cases; the assignment’s hand-check target may require more.

Expose each local M11 instance on a distinct localhost port and run the evaluation once for each configuration. From the repository root, start these commands in separate PowerShell terminals:

```powershell
$env:VERDICT_CONFIG = (Resolve-Path .\eval\verdict\baseline-config.yaml).Path
python -m uvicorn src.main:app --app-dir services/verdict --port 8005
```

```powershell
$env:VERDICT_CONFIG = (Resolve-Path .\config\verdict.yaml).Path
python -m uvicorn src.main:app --app-dir services/verdict --port 8006
```

Then evaluate the exact same cases against both configurations:

```powershell
python eval/verdict/evaluate.py --cases eval/verdict/cases.jsonl --url http://localhost:8005 --output eval/verdict/results-before.json
python eval/verdict/evaluate.py --cases eval/verdict/cases.jsonl --url http://localhost:8006 --output eval/verdict/results-after.json
python eval/verdict/compare.py eval/verdict/results-before.json eval/verdict/results-after.json --output eval/verdict/comparison.json
```

The local runner uses `httpx`; install it with `python -m pip install httpx==0.28.1` if it is not already available.

The output contains accuracy, a labeled confusion matrix, per-case predictions, and the false-GO count/rate among human NO-GO cases. Preserve the outputs and record the engine/config versions, review date, and reviewers in the report. Empty labels, fabricated sample labels, and unreviewed cases are not evaluation results.

To evaluate the currently configured Compose M11 instance after the stack is running, use:

```powershell
docker compose --profile evaluation run --build --rm verdict-eval --cases /eval/cases.jsonl --url http://verdict:8000 --output /eval/results-current.json
```

The `m11-verdict-evaluation` CronJob runs nightly at 03:00 Asia/Karachi and compares the current report with the saved baseline. Prepare its ConfigMap with both reviewed cases and the baseline JSON report (for example, the `results-before.json` output):

```powershell
kubectl create configmap m11-evaluation-cases --from-file=cases.jsonl=eval/verdict/cases.jsonl --from-file=baseline.json=eval/verdict/results-before.json --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -k k8s/base
```

The job prints the current confusion matrix, false-GO count and changes from baseline to its logs. Jenkins runs a corresponding nightly job on `main` when that ConfigMap exists.

## Case shape

```json
{"case_id":"team-case-001","human_verdict":"PIVOT","request":{"goal":"course_project","scores":{"demand_pain":{"score":3,"confidence":0.8,"evidence_ids":["card-001"]},"competition":{"score":2.5,"confidence":0.7,"evidence_ids":["card-002"]},"differentiation":{"score":3,"confidence":0.8,"evidence_ids":["card-003"]},"feasibility":{"score":4,"confidence":0.9,"evidence_ids":["card-004"]},"risk":{"score":3,"confidence":0.8,"evidence_ids":["card-005"]},"learning":{"score":4,"confidence":0.8,"evidence_ids":["card-006"]}},"source_count":4,"platforms":2,"estimated_hours":20,"available_hours":30,"legal_or_safety_blocker":false,"duplicate":false}}
```

The row above documents the schema only. It is illustrative and must not be copied into a scored dataset.
