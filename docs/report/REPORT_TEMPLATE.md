# Idea Generator with Go / No-Go

**CS4032 Software Construction and Development — Semester Project**<br>
**Team:** Pending confirmation of both names and roll numbers<br>
**Date:** Pending team confirmation

**Working draft — not submission-ready.** Team details, verdict evaluation, CI/Jenkins evidence, and remaining screenshots must be completed before submission.

## 1. Summary and scope

This project is a student-facing idea discovery and validation system. It gathers public product and project signals, retrieves cited cards, asks a local rubric scorer to assess six dimensions, and uses a deterministic verdict engine for GO, PIVOT, NO-GO, or INSUFFICIENT EVIDENCE. Profiles affect feasibility and goal-specific weights. The repository contains an implementation of the service stack, local Compose setup, Kubernetes manifests, CI/CD configuration, ingestion and fine-tuning workflows, and this report draft.

The production scoring path is configured for local Ollama. Hosted fallback is opt-in and disabled by default; M10 and M5 both block hosted calls unless explicitly enabled. The team prepared a 300-row labeled set, fine-tuned Qwen2.5-1.5B-Instruct on Kaggle GPUs, and evaluated base and fine-tuned models on the same 60 held-out rows. Fine-tuning achieved 98.3% score coverage but weak accuracy, and one output failed score-schema validation; the baseline abstained on every held-out row. Retrieval, Minikube and UI evidence are recorded elsewhere in this report. Hosted evaluation was intentionally omitted to preserve zero cost; CI, report review and team signatures remain pending. See `docs/IMPLEMENTATION_STATUS.md` for the module-by-module record.

## 2. Architecture and modules

```mermaid
flowchart LR
  U[Student browser] --> G[M1 Gateway and UI]
  G --> P[(M2 PostgreSQL profiles and runs)]
  G --> O[M3 Orchestrator]
  O --> K[M6 Knowledge base]
  O --> S[M9/M10 Rubric scorer]
  O --> V[M11 Deterministic verdict]
  G --> A[M7 Analyst and M8 Ideation]
  G --> C[M12 Critic]
  O -. trace and budgets .-> T[M13 AgenticOps]
  I[M4 Ingestion job] --> L[M5 Tool layer]
  L --> X[Official public APIs]
  I --> K
  S --> L
  L --> R[(M5 Redis cache)]
```

The browser calls only M1. M4 source collection and hosted scorer fallback use M5 for outbound API calls. M6 stores source-linked cards and provides optional hybrid Ollama embedding retrieval with FTS5 fallback and local reranking. M3 retrieves evidence and checks the deterministic source/platform gate first; only sufficient evidence proceeds to six parallel rubric calls, then scores go to M11. M11 computes the verdict from fixed configuration; model output never decides the verdict. M13 records run traces and enforces per-run step, token, page, and cost limits. A Minikube smoke test confirmed gateway external HTTPS was blocked while M5 reached GitHub; broader policy verification remains pending.

| Module | Responsibility | Container / Kubernetes object | Evidence |
|---|---|---|---|
| M1 | Authentication, profile, Discover, Generate, Validate with duplicate/risk clarifications and live trace/cost stream, history, challenge, what-if, compare, ops views, optional hosted-budget consent | `gateway` Deployment | Profile/discover/live trace captured in screenshots 10–12; broader browser regression evaluation remains pending |
| M2 | PostgreSQL profile/run storage, SQLite fallback, separate database/repository/service layers, migration helper, Redis cache backend for public fetches, retrieval and versioned/profile-keyed verdicts | `gateway/src/database.py`, `repositories.py`, `services.py`; `postgres` and `redis` manifests | Gateway regression tests cover account/profile/history paths; measured durability and cache-hit results remain pending |
| M3 | Evidence retrieval, parallel scoring, deterministic verdict call, traces | `orchestrator` Deployment | Live trace captured in screenshot 13; recorded-tool replay evaluation remains pending |
| M4 | HN/GitHub ingestion and optional Product Hunt connector | ingestion Job, daily CronJob, Compose profile | 78 cards retained from two sources; Product Hunt disabled and 1,500-card target remains unmet |
| M5 | Official API allow-list, pacing, cache, hosted model path | `tool-layer` Deployment | Egress smoke check captured in screenshot 09; rate/cache measurements pending |
| M6 | Source cards, URL dedupe, optional Ollama embeddings, reciprocal-rank fusion, deterministic lexical reranking, source/date filters | `knowledge` Deployment with persistent volume | `nomic-embed-text:latest`; 20-query pilot Recall@5 0.9000 and MRR@5 0.8167 (screenshot 14); independent review and FTS5 comparison pending |
| M7 | Niche clusters, six-month dated-card trend labels (25% change; 20-card saturation proxy), evidence-linked gaps | `analyst` Deployment | Runtime available; measured niche coverage and trend-quality review remain pending |
| M8 | Up to three Ollama hypothesis/gap-analysis/skeptic rounds, M12 local semantic evidence filter with lexical fallback, cited template fallback | `ideation` Deployment | Round-limit/citation/revision checks added to CI/Jenkins; local-model run and debate/rejection evaluation pending |
| M9/M10 | Six rubric dimensions mapped to four specialist roles; bounded-concurrency Ollama scorer and opt-in hosted fallback (disabled by default) | `scorer` Deployment | Revised 60-row Kaggle comparison in Section 5; accuracy remains weak; hosted comparison omitted to preserve zero cost |
| M11 | Gates, goal weights, thresholds, confidence, sensitivity, what-if | `verdict` Deployment and ConfigMap | Engine unit tests exist; labeled before/after evaluation and confusion matrices have not been run |
| M12 | Input rail, evidence-ID validation, Ollama entailment review with a 0.75 confidence floor, and a reported lexical fallback | `critic` Deployment | Challenge/what-if path captured in screenshot 11; injection and semantic-accuracy evaluation remain pending |
| M13 | Trace store, replay, budgets, approval metrics, drift endpoint | `agentops` Deployment | Dashboard/trace captured in screenshot 13 (1 run, 10 steps, $0, 0 errors); approval-path and sufficient-sample drift evaluations pending |
| M14 | Compose, Kubernetes manifests, GitHub Actions, Jenkins delivery | `docker-compose.yml`, `k8s/`, workflows, `Jenkinsfile` | Minikube readiness, rollout/rollback and egress smoke checks captured in screenshots 07–09; GitHub Actions/Jenkins evidence remains pending |

## 3. Verdict design and evaluation

M11 reads `config/verdict.yaml` (`m11@v1`). It checks evidence coverage (at least three independent cards on two platforms), available build hours, legal/safety blocker, and duplicate status before considering the weighted score. A duplicate can pass when differentiation is at least 3. The configured GO threshold is 70, NO-GO threshold is 50, first-five-dimension floor is 1.5, and minimum confidence is 0.5. Preset weights are Startup `25/20/20/15/15/5`, Portfolio `15/15/15/25/10/20`, and Course Project `10/10/15/35/10/20`, ordered as demand, competition, differentiation, feasibility, risk, learning.

The engine reports confidence, weakest dimension, sensitivity, and what-if candidates. Accepted challenge objections lower the relevant score by 0.5 each up to 1.0 and lower confidence. The six dimension rubrics live under `services/scorer/rubrics/`; inspect their current anchors and version tags before final submission. These initial thresholds and weights are design defaults, not empirically tuned values. The verdict before/after labeled evaluation has not been run because a team-reviewed labeled case set and accepted tuning results are not yet available. Do not infer verdict accuracy from the scorer's fine-tuning evaluation.

**Before tuning confusion matrix**

| Human vs system | GO | PIVOT | NO-GO | INSUFFICIENT |
|---|---:|---:|---:|---:|
| GO | N/A | N/A | N/A | N/A |
| PIVOT | N/A | N/A | N/A | N/A |
| NO-GO | N/A | N/A | N/A | N/A |
| INSUFFICIENT | N/A | N/A | N/A | N/A |

**After tuning confusion matrix:** Not available; no labeled verdict-tuning run has been completed.

| Metric | Before | After |
|---|---:|---:|
| Agreement | N/A | N/A |
| False GO on human NO-GO | N/A | N/A |

**Worked example:** Pending a team-reviewed run with actual retrieved evidence. Use the same concrete run for gates, scores, evidence IDs, weighted total, confidence, sensitivity, and what-if so the example can be reproduced.

## 4. Knowledge base and retrieval

| Source | Collection method | Cards retained | Date range | Notes |
|---|---|---:|---|---|
| Hacker News | Official Firebase API | 30 | Not measured | Latest bounded pass: 24 duplicates and 1 dropped item after 1 source error. |
| GitHub | Official REST API | 48 | Not measured | Latest bounded pass: 15 added and 10 duplicates. |
| Product Hunt | Official GraphQL API | 0 | N/A | Disabled; no configured token in the measured run. |

**Local collection observations (2026-12-03 to 2026-12-05):** The first bounded run requested 25 items from Hacker News and GitHub and added 25 from each with no duplicates, drops, or errors. A later bounded pass added 15 GitHub cards, found 34 duplicates across the two sources, and dropped one Hacker News item after one source error. On 2026-12-05, `/stats` reported 78 retained cards (48 GitHub, 30 Hacker News), with all 78 indexed using `nomic-embed-text:latest` (100% embedding coverage). Product Hunt was disabled. This is a two-source, 78-card snapshot and does not meet the required 1,500-card, three-source target. A manual `education` retrieval smoke check returned three GitHub cards; this is not the required 20-query labeled retrieval evaluation. Published date ranges remain to be measured.

**Retrieval evaluation:** A corpus-grounded 20-query pilot was run on 2026-12-05 against the current 78-card snapshot (48 GitHub, 30 Hacker News) using `hybrid_rrf_lexical_rerank` and `nomic-embed-text:latest`. It measured Recall@5 **0.9000** and MRR@5 **0.8167**. Two relevant cards were missed: the university survey dashboard and the chicken life-cycle learning game. The prompts and relevance IDs were curated against the retained corpus after inspecting its card descriptions; this is an exploratory within-snapshot result, not an independent or broad benchmark. Full output: [`results-2026-12-05.json`](../../eval/retrieval/results-2026-12-05.json). The evaluator rejects unlabeled queries. A same-query FTS5 comparison and independent review remain pending.

**Ethics and data handling:** Collection uses allow-listed public Hacker News Firebase and GitHub REST endpoints over HTTPS with request pacing; the optional Product Hunt GraphQL path is read-only and was disabled in the measured run. The collected corpus and labels use public project/product descriptions with source URLs retained for attribution; no private-source dataset was used for this experiment. API credentials are supplied through environment configuration and are not included in the tracked evaluation artifacts. Before submission, the team should confirm each provider's current terms and retention rules for the specific fields collected.

## 5. Scoring model and fine-tuning

The initial training run used Qwen2.5-1.5B-Instruct (1.5B parameters) with LLaMA-Factory 0.9.5, 4-bit bitsandbytes QLoRA, LoRA rank 8, learning rate 1e-4, three epochs, gradient accumulation 8, and seed 17. Training ran on Kaggle using two Tesla T4 GPUs and took 318.2 seconds. After correcting the split guard, the model was retrained on the revised idea-isolated 240-row training split and evaluated on 60 reviewed rows (10 per dimension across 10 held-out ideas). The supplied revised-run archive did not include its trainer state or loss plots; the tracked trainer state/loss plots therefore document the initial run only. The initial run's train loss was 0.4658 and final evaluation loss was 0.1583. These language-model losses do not measure score accuracy.

The revised results below use the same 60 hand-checked held-out prompts for both models, with a revised idea-isolated split that preserves observed dimension/score labels in training. The baseline returned a valid abstention for every case, so it has zero score coverage and no computable MAE. The fine-tuned model returned valid JSON on all 60, with a valid numeric score schema and score coverage on 59 (98.3%). Its MAE was 2.1186/5 and 35.6% were within one point; supplied evidence-ID precision was 100%. One row (46) failed score-schema validation. This improves on the first split's MAE of 2.4833 and 25% within one point, but accuracy is still weak. A label audit had found the original split placed all three learning-dimension score-4 examples in evaluation and none in training; the split generator now preserves at least one training example for each observed dimension/score label. Hosted fallback was not evaluated because no verified zero-cost hosted provider was available; reported local inference cost was $0.

| Model | Examples | MAE | Within 1 point | Score coverage | Valid JSON / schema | Evidence ID precision | Mean latency | Mean cost / score |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Base Qwen2.5-1.5B-Instruct | 60 | N/A (all abstained) | N/A | 0% | 100% / 100% | N/A (no citations) | 2,984 ms | $0.0000 |
| Fine-tuned Qwen2.5-1.5B-Instruct | 60 | 2.1186 | 35.6% | 98.3% | 100% / 98.3% | 100% | 3,057 ms | $0.0000 |
| Hosted fallback | Not run | N/A | N/A | N/A | N/A | N/A | N/A | N/A |

Fine-tuned MAE by rubric dimension was demand pain 1.8, competition 2.0, differentiation 1.9, feasibility 3.11, risk 2.4, and learning 1.6. One output (row 46) failed score-schema validation. The experiment is limited by the small, single-public-card-per-example dataset and should not be treated as evidence of market validation or production calibration. Revised predictions and metrics are retained under [`eval/finetuning/`](../../eval/finetuning/); the trainer state and loss plots in that directory are from the initial run.

Per-split label counts are in [`label_distribution.csv`](../../eval/finetuning/label_distribution.csv). The revised run used the score-coverage candidate split after its local label-distribution guard was added.

## 6. AgenticOps

M13 stores JSONL records by run ID and exposes trace and recorded-tool replay endpoints. It enforces configured per-run caps for tokens, pages, steps, and cost. When hosted fallback is enabled, before Discover scoring starts M1 shows the matched candidates and total worst-case hosted fallback cap when it exceeds the approval threshold; the user can approve or decline, and the 15-minute decision is recorded in M13. Hosted fallback is disabled by default, so the default local-only run has no hosted API cost or approval prompt. The gateway exposes aggregate metrics and a two-window score drift endpoint; drift abstains when either window has too few samples. A run that reaches any cap stops; it does not resume mid-run. Capture approval/decline counts and the cost display only when testing the explicitly enabled hosted path.

## 7. Platform and delivery

On 2026-12-01, the Docker Desktop Compose stack was built and started with 12 services. The gateway readiness endpoint returned `ready`; PostgreSQL, Redis, knowledge, and verdict reported healthy. Redis runs as its non-root UID because the image entrypoint could not switch users after all capabilities were dropped. The host Ollama service listed `llama3.2:3b` and `nomic-embed-text:latest`; a successful listing confirms availability, not model quality or latency. On 2026-12-05, Python `compileall`, Kubernetes Kustomize rendering, and YAML parsing for 20 manifests passed. Four focused fine-tuning tests also passed locally; the full service test suites and GitHub Actions have not yet been run. The project persists Compose data under the repository's ignored `data/` directory. Capture the service table and gateway UI in the screenshot appendix.

On 2026-12-05, the existing Minikube profile was restarted with Calico and metrics-server; all 12 project pods in `idea-validator` reached `1/1 Running`. The pod state is captured in screenshot 07. An analyst deployment restart and rollback both completed successfully, and the deployment returned to 1/1 available (screenshot 08). On 2026-12-05, Calico NetworkPolicy enforcement was smoke-checked: a gateway request to example.com failed with `URLError`, while M5 reached the GitHub API with HTTP 200 (screenshot 09). A low-activity `kubectl top` snapshot showed 2–11m CPU and 3–68Mi memory per project container (58m CPU and 586Mi combined); the Minikube node showed 430m CPU (3%) and 3612Mi memory (46%). This single snapshot is not a peak-load or capacity evaluation. GitHub Actions and Jenkins runs and protected-main configuration remain pending. Fill this section from the team's actual cluster and CI runs, including the resource request/limit rationale; do not infer those results from the manifests.

## 8. Known limits and next steps

Known limits in the current repository include FTS5 fallback when no embedding model is configured, heuristic niche analysis, an M8 debate capped at three rounds, model-dependent M12 support judgments with an explicitly marked lexical fallback, weak fine-tuned score accuracy and zero baseline score coverage on the 60-row evaluation, one fine-tuned schema-invalid output, no hosted-model comparison, no mid-run budget resume after a cap stops a workflow, and no recorded-window drift evidence. The source corpus remains below the required volume and source count; verdict-label evaluation, CI, protected-main configuration, Jenkins evidence, final PDF and team contribution signatures remain outstanding. Next steps are to capture the missing required screenshots, complete CI/report review and package the final deliverables.

## Screenshots and captions

Capture and caption the required evidence using [the screenshot checklist](../screenshots/README.md). Insert the actual screenshots after the 10-page report body, as required by the assignment.

### 07. Kubernetes workloads

![All 12 project pods are Ready in the idea-validator namespace.](../screenshots/07-kubernetes-pods.png)

The Kubernetes workloads reached `1/1 Running` in Minikube.


### 08. Kubernetes rollout and rollback

![The analyst deployment rolled out and was rolled back successfully, returning to one available replica.](../screenshots/08-rollout-rollback.png)

The analyst deployment completed a restart rollout, then a rollback, and returned to 1/1 available.


### 09. Kubernetes network-policy enforcement

![Gateway external HTTPS request was blocked while the M5 tool-layer reached GitHub with HTTP 200.](../screenshots/09-network-policy.png)

A Calico-enforced smoke check blocked gateway egress and allowed M5 outbound HTTPS to GitHub.

### 10. Profile, Discover, and live validation trace

![Signed-in profile, three education Discover results, and retained live validation activity with spend.](../screenshots/10-profile-discover-live.png)

The signed-in profile drives discovery while the UI records agent activity and spend as the run proceeds.

### 11. Verdict, challenge, and what-if

![The run history shows the rejected demand-pain challenge retained on the original run and the revised idea saved as version 2.](../screenshots/11-verdict-challenge-whatif.png)

The unsupported challenge was rejected by the lexical overlap fallback, and the proposed revision was saved as version 2.

### 12. Insufficient evidence

![Discover correctly abstains when all eight retrieved cards come from GitHub.](../screenshots/12-insufficient-evidence.png)

The system abstained and identified the missing evidence required for a verdict.

The following two screenshots show the other independently assessed Discover candidates. Their run IDs and evidence repositories differ; each correctly receives the same evidence-gate verdict because its retrieved evidence is also limited to GitHub.

![Second education candidate: distinct run and evidence set, same platform gate.](../screenshots/12-insufficient-evidence-candidate-2.png)

![Third education candidate: distinct run and evidence set, same platform gate.](../screenshots/12-insufficient-evidence-candidate-3.png)

### 13. AgenticOps trace, dashboard, and drift context

![Validation trace and AgenticOps dashboard showing run metrics and drift-window sample requirements.](../screenshots/13-trace-dashboard-drift.png)

The capture shows the validation's ten-step trace, one recorded run, zero recorded cost, and zero errors. The drift panel reports empty dimensions and a minimum of ten samples per window; this is insufficient data for a drift evaluation.

### 14. Retrieval evaluation

![20-query hybrid retrieval pilot showing Recall at 5 of 0.90 and MRR at 5 of 0.8167.](../screenshots/14-retrieval-evaluation.png)

The corpus-specific pilot measured Recall@5 0.9000 and MRR@5 0.8167; see the full JSON output for all per-query results and the two misses.

### 15. Fine-tuning evaluation

![Base and fine-tuned Qwen2.5-1.5B comparison on 60 held-out examples; hosted model omitted.](../screenshots/15-finetuning-comparison.png)

The base model abstained on all rows. The fine-tuned model had 98.3% score coverage, MAE 2.1186, and 35.6% within one point; one response failed score-schema validation. No hosted model was run because the team required a zero-cost evaluation.

### Validate smoke run

![A user-submitted student assignment tool idea is validated and abstains because its retrieved evidence is from one platform.](../screenshots/validate-insufficient-evidence.png)

The Validate UI displayed the hard evidence-gate failure and the six dimensions abstained without rubric scoring.
