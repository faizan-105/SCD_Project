# Idea Generator with Go / No-Go

**CS4032 Software Construction and Development — Semester Project**<br>
**Team:** Faizan Ahmed (24I-3145) and Abdul Mueed (24I-3084)<br>
**Date:** 6 December 2026

**Final report, reviewed by the team.** The report includes a team-reviewed 38-case M11 verdict comparison (42% baseline agreement, 50% after rule fixes, and 55% at the threshold-search candidate) alongside a separate synthetic branch demonstration. The reviewed labels were first AI-drafted, then recorded by Faizan Ahmed and Abdul Mueed; the reviewers matched those drafts on all 38 cases, so the set is human-reviewed but not an independent blinded benchmark. The team reports approximately 60 project hours, split at approximately 30 hours each; the team-provided contribution table records Faizan's Kubernetes/Docker work, Abdul's GitHub Actions/CI/CD work, and initials FA and AM as their manual signatures. The team reports that the merge-conflict PR was resolved and merged; screenshot 02 captures the conflict before resolution. GitHub Actions checks passed, and Jenkins main build #4 completed Checks, Build and tag, Push, Deploy to test, and Smoke successfully (screenshot 16). See [`CONTRIBUTIONS.md`](../CONTRIBUTIONS.md).

## 1. Summary and scope

This project is a student-facing idea discovery and validation system. It gathers public product and project signals, retrieves cited cards, asks a local rubric scorer to assess six dimensions, and uses a deterministic verdict engine for GO, PIVOT, NO-GO, or INSUFFICIENT EVIDENCE. Profiles affect feasibility and goal-specific weights. The repository contains an implementation of the service stack, local Compose setup, Kubernetes manifests, CI/CD configuration, ingestion and fine-tuning workflows, and this report.

The production scoring path is configured for local Ollama. Hosted fallback is opt-in and disabled by default; M10 and M5 both block hosted calls unless explicitly enabled. The team prepared a 300-row labeled set, fine-tuned Qwen2.5-1.5B-Instruct on Kaggle GPUs, and evaluated base and fine-tuned models on the same 60 held-out rows. Fine-tuning achieved 98.3% score coverage but weak accuracy, and one output failed score-schema validation; the baseline abstained on every held-out row. Retrieval, Minikube and UI evidence are recorded elsewhere in this report. The team elected to omit hosted-model evaluation; it is an unmet comparison item and is reported as a limitation. The contribution table records the initials requested by the team. See `docs/IMPLEMENTATION_STATUS.md` for the module-by-module record.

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

The browser calls only M1. M4 source collection and hosted scorer fallback use M5 for outbound API calls. M6 stores source-linked cards and provides optional hybrid Ollama embedding retrieval with FTS5 fallback and local reranking. M3 retrieves evidence and checks the deterministic source/platform gate first; only sufficient evidence proceeds to six parallel rubric calls, then scores go to M11. M11 computes the verdict from fixed configuration; model output never decides the verdict. M13 records run traces and enforces per-run step, token, page, and cost limits. A Minikube smoke test confirmed gateway external HTTPS was blocked while M5 reached GitHub; this verifies those two egress paths only.

| Module | Responsibility | Container / Kubernetes object | Evidence |
|---|---|---|---|
| M1 | Authentication, profile, Discover, Generate, Validate with duplicate/risk clarifications and live trace/cost stream, history, challenge, what-if, compare, ops views, optional hosted-budget consent | `gateway` Deployment | Profile/discover/live trace captured in screenshots 10–12; broader browser regression evaluation remains pending |
| M2 | PostgreSQL profile/run storage, SQLite fallback, separate database/repository/service layers, migration helper, Redis cache backend for public fetches, retrieval and versioned/profile-keyed verdicts | `gateway/src/database.py`, `repositories.py`, `services.py`; `postgres` and `redis` manifests | Gateway regression tests cover account/profile/history paths; measured durability and cache-hit results remain pending |
| M3 | Evidence retrieval, parallel scoring, deterministic verdict call, traces | `orchestrator` Deployment | Live trace captured in screenshot 13; recorded-tool replay evaluation remains pending |
| M4 | HN/GitHub/Stack Overflow ingestion with source links and author attribution | Compose profile and M5 allow-list | 1,581 cards retained across three sources; the 1,500-card volume target is met |
| M5 | Official API allow-list, pacing, cache, hosted model path | `tool-layer` Deployment | Egress smoke check captured in screenshot 09; Stack Exchange questions API enabled as read-only GET; rate/cache measurements pending |
| M6 | Source cards, URL dedupe, FTS5, Ollama embeddings, reciprocal-rank fusion, deterministic lexical reranking | `knowledge` Deployment with persistent volume | Local corpus has 1,581/1,581 embeddings. On the same existing 20-query labels, hybrid scored Recall@5 0.8750 / MRR@5 0.8167; FTS5 scored 0.7250 / 0.7100. Exploratory results; label set was not independently re-reviewed for this expanded corpus. |
| M7 | Niche clusters, six-month dated-card trend labels (25% change; 20-card saturation proxy), evidence-linked gaps | `analyst` Deployment | Runtime available; measured niche coverage and trend-quality review remain pending |
| M8 | Up to three Ollama hypothesis/gap-analysis/skeptic rounds, M12 local semantic evidence filter with lexical fallback, cited template fallback | `ideation` Deployment | Round-limit/citation/revision checks added to CI/Jenkins; local-model run and debate/rejection evaluation pending |
| M9/M10 | Six rubric dimensions mapped to four specialist roles; bounded-concurrency Ollama scorer and opt-in hosted fallback (disabled by default) | `scorer` Deployment | Revised 60-row Kaggle comparison in Section 5; accuracy remains weak; hosted comparison omitted by team decision |
| M11 | Gates, goal weights, thresholds, confidence, sensitivity, what-if, reviewed verdict comparison | `verdict` Deployment and ConfigMap | On 38 team-reviewed labels: 42% baseline agreement / 3 false GOs; 50% after rule fixes / 0 false GOs; threshold-search candidate 55% / 0 false GOs. The deployed thresholds remain 70/50/1.5; details and matrices are in Section 3 and `eval/verdict/VERDICT_TUNING.md`. |
| M12 | Input rail, evidence-ID validation, Ollama entailment review at confidence ≥0.75, lexical fallback | `critic` Deployment | The supplied guardrails note documents rejection of injection/secrets and evidence-grounded claim review; challenge/what-if UI is captured in screenshot 11. |
| M13 | Trace store, deterministic replay, budgets, prompt/rubric registry, evaluation harness, drift report | `agentops` Deployment | Dashboard/trace captured in screenshot 13 (1 run, 10 steps, $0, 0 errors); the recorded window has too few samples for drift conclusions. |
| M14 | Compose, Kubernetes manifests, GitHub Actions, Jenkins delivery | `docker-compose.yml`, `k8s/`, workflows, `Jenkinsfile` | Active `main` ruleset requires a pull request, one approval, quality, and all 12 Docker checks (screenshot 01); all 13 PR checks passed (screenshot 03); Jenkins main build #4 passed Checks, built/tagged and pushed all 12 images to Docker Hub, deployed to Minikube, and passed Smoke (screenshot 16). The optional nightly M11 evaluation skips until its raw-case ConfigMap is provided. |

## 3. Verdict design and evaluation

M11 reads `config/verdict.yaml` (`m11@v1`). It checks evidence coverage (at least three independent cards on two platforms), available build hours, legal/safety blocker, and duplicate status before considering the weighted score. A duplicate can pass when differentiation is at least 3. The configured GO threshold is 70, NO-GO threshold is 50, first-five-dimension floor is 1.5, and minimum confidence is 0.5. Preset weights are Startup `25/20/20/15/15/5`, Portfolio `15/15/15/25/10/20`, and Course Project `10/10/15/35/10/20`, ordered as demand, competition, differentiation, feasibility, risk, learning.

The engine reports confidence, weakest dimension, sensitivity, and what-if candidates. Accepted challenge objections lower the relevant score by 0.5 each up to 1.0 and lower confidence. The six dimension rubrics live under `services/scorer/rubrics/`. These initial thresholds and weights are design defaults, not empirically tuned values.

**Synthetic branch demonstration (2026-12-06):** Twenty cases were sent through the running M11 endpoint using `m11@v1`, `course_project@v1`, and rubric `v3`. Five fixture inputs targeted each verdict class. The engine returned five GO, five PIVOT, five NO-GO, and five INSUFFICIENT_EVIDENCE results; all 20 matched the intended fixture branch. The inputs include 100 AI-generated fictional student-like responses, marked `RANDOM/SYNTHETIC — NOT A REAL STUDENT QUOTE`. Neither these strings nor the hand-set reference classes are observations or human labels. The result checks deterministic branch behavior only; accuracy is deliberately null. Full per-case output is [`results.synthetic-demo.json`](../../eval/verdict/results.synthetic-demo.json), and the generation method and caveats are documented in [`SYNTHETIC_DEMO_REPORT.md`](../../eval/verdict/SYNTHETIC_DEMO_REPORT.md).

**Team-reviewed tuning evaluation (38 of 40 cases):** The supplied final tuning record reports that Faizan Ahmed and Abdul Mueed recorded human verdicts for the 38 non-poisoned cases and matched the initial AI draft labels on all 38. This is a human-reviewed, AI-assisted label set, not a blinded independent benchmark. Two poisoned cases were excluded. During the source workflow, the free Groq tier was rate-limited, so 96% of M9 dimension scores came from rubric rules; these results mainly evaluate the deterministic verdict rules, not M10.

| Configuration | Agreement | False GO on human NO-GO | Decision |
|---|---:|---:|---|
| Starting thresholds T_go=70, T_no=50, floor=1.5 | 16/38 (42%) | 3 | Baseline |
| Reported rule-fix run, same thresholds | 19/38 (50%) | 0 | Supplied tuning record; code changes are not in this checkout |
| Threshold-search candidate: T_go=70, T_no=50, floor=2.5 | 21/38 (55%) | 0 | Not adopted; the two-case gain is too small to trust on this sample and changes the report's worked example from GO to PIVOT |

The tuning note attributes the improvement primarily to evidence relevance filtering, broad-product scope estimates, and explicit risk/clone terms. Threshold tuning added two agreements without reducing false GOs further, so the project keeps the configured floor at 1.5 and T_go/T_no at 70/50. The supplied record includes the three confusion matrices and the per-case method in [`VERDICT_TUNING.md`](../../eval/verdict/VERDICT_TUNING.md). The raw 38 request rows and JSON result files are not included in the supplied files; these aggregate results are recorded as team-reviewed inputs and were not independently rerun in this checkout.

**Worked example (synthetic logic fixture, not validation):** Case `SYNTH-RW-04` uses the fictional idea “Break large assignments into editable milestone checklists.” Its fixture passes the evidence gate with three supplied source IDs (`E1`–`E3`) across three declared platforms, estimates 32 build hours against 80 available team hours, and sets legal/safety blocker and duplicate flags to false. The illustrative rubric scores are demand 4.0, competition 3.5, differentiation 4.0, feasibility 4.5, risk 4.0, and learning 4.0. Applying the configured Course Project weights (10%, 10%, 15%, 35%, 10%, 20%) yields 82.5/100; the saved M11 output is `GO`, confidence 0.74, `STABLE`. These inputs and score-to-verdict outcome were generated for branch coverage; source citations do not substantiate the synthetic student responses or rubric scores. The saved demo result does not include sensitivity or what-if output, so neither is claimed here. See the full input/output in `eval/verdict/cases.synthetic-demo.jsonl` and `eval/verdict/results.synthetic-demo.json`.

**M12 and M13 guardrails/operations:** M12 rejects instruction-like or secret-bearing student inputs before agent processing, validates cited evidence IDs, and checks whether claim text is supported by the cited source quotes. It uses the local semantic critic at a 0.75 confidence floor and reports a lexical-overlap fallback when the model is unavailable. M13 stores per-run JSONL traces, replays deterministic M11 inputs, enforces cost/step/token/page budgets, exposes rubric/prompt version hashes, and provides evaluation and drift summaries. The separate supplied implementation note is retained at [`M11-M12-M13-VERDICT-GUARDRAILS-AGENTICOPS.md`](../../eval/verdict/M11-M12-M13-VERDICT-GUARDRAILS-AGENTICOPS.md). The existing dashboard capture is an early one-run sample, not evidence of calibrated drift.

## 4. Knowledge base and retrieval

| Source | Collection method | Cards retained | Date range | Notes |
|---|---|---:|---|---|
| Hacker News | Official Firebase API | 31 | 2026-11-30 to 2026-12-05 | The 2026-12-06 bounded fetch found the top story already stored. |
| GitHub | Official REST API | 50 | 2021-10-22 to 2026-12-03 | The 2026-12-06 bounded fetch found the repository already stored. |
| Stack Overflow | Official Stack Exchange API `/2.3/questions` | 1,500 | 2026-10-09 to 2026-12-06 | Public question titles, tags, author display names, and original post URLs; CC BY-SA attribution retained. |
| Product Hunt | Official GraphQL API | 0 | N/A | Disabled; no configured token in the measured run. |

**Local collection observations (2026-12-06):** The persistent knowledge store reports 1,581 retained cards: 1,500 Stack Overflow, 50 GitHub, and 31 Hacker News. The main 1,422-item Stack Exchange page pass added 1,078 cards, counted 344 duplicates, and had zero drops or errors; a page-16 continuation added 100 cards with zero duplicates, drops, or errors. Two bounded HN/GitHub fetches each returned an existing card (two duplicates). The 1,500-card, three-source volume target is met. The tracked snapshot and run metrics are under `eval/ingestion/`. Stack Overflow rows retain question title, tags, author, and direct post link; answer bodies were not copied. Stack Exchange documentation states the API maximum page size is 100 and anonymous access is limited to page 25; these batches stayed within those bounds ([API paging documentation](https://api.stackexchange.com/docs)). On 2026-12-06, the local M6 SQLite store was backfilled from 403 to 1,581 embeddings with `nomic-embed-text:latest`; `/stats` confirmed 100% coverage and the recreated knowledge service is healthy. A pre-backfill database copy is retained locally as `data/knowledge/knowledge.sqlite3.pre-full-backfill` (ignored by Git). Product Hunt remains disabled because no token is configured.

**Retrieval evaluation:** The historical 2026-12-05 pilot on 78 cards (48 GitHub, 30 Hacker News) measured Recall@5 **0.9000** and MRR@5 **0.8167**; it remains separate from the expanded-corpus results. On 2026-12-06, the same 20 queries and saved relevance IDs were evaluated against the same 1,581-card SQLite snapshot in two modes: full-index `hybrid_rrf_lexical_rerank` with all 1,581 cards embedded, and FTS5-only lexical fallback with embeddings disabled. Hybrid measured Recall@5 **0.8750** and MRR@5 **0.8167**; FTS5 measured **0.7250** and **0.7100**. The full-index hybrid run missed some relevant cards; detailed per-query rows are in [`results-2026-12-06-hybrid-full-index.json`](../../eval/retrieval/results-2026-12-06-hybrid-full-index.json) and [`results-2026-12-06-fts5.json`](../../eval/retrieval/results-2026-12-06-fts5.json). The query/relevance set was carried forward from the prior exploratory pilot and was not independently re-reviewed for the expanded corpus, so this is a same-query engineering comparison, not a broad or independent benchmark. Method and all results are in [`eval/retrieval/README.md`](../../eval/retrieval/README.md).

**Ethics and data handling:** Collection uses allow-listed public Hacker News Firebase, GitHub REST, and Stack Exchange question endpoints over HTTPS with request pacing; Product Hunt was disabled. For Stack Overflow, only question titles and metadata were retained; each card keeps its author display name and original post URL for attribution under CC BY-SA. No answer bodies or private-source data were copied. API credentials are supplied through environment configuration and are not included in the tracked evaluation artifacts. Before submission, the team should confirm each provider's current terms and retention rules for the specific fields collected.

## 5. Scoring model and fine-tuning

The initial training run used Qwen2.5-1.5B-Instruct (1.5B parameters) with LLaMA-Factory 0.9.5, 4-bit bitsandbytes QLoRA, LoRA rank 8, learning rate 1e-4, three epochs, gradient accumulation 8, and seed 17. Training ran on Kaggle using two Tesla T4 GPUs and took 318.2 seconds. After correcting the split guard, the model was retrained on the revised idea-isolated 240-row training split and evaluated on 60 reviewed rows (10 per dimension across 10 held-out ideas). The supplied revised-run archive did not include its trainer state or loss plots; the tracked trainer state/loss plots therefore document the initial run only. The initial run's train loss was 0.4658 and final evaluation loss was 0.1583. These language-model losses do not measure score accuracy.

The revised results below use the same 60 hand-checked held-out prompts for both models, with a revised idea-isolated split that preserves observed dimension/score labels in training. The baseline returned a valid abstention for every case, so it has zero score coverage and no computable MAE. The fine-tuned model returned valid JSON on all 60, with a valid numeric score schema and score coverage on 59 (98.3%). Its MAE was 2.1186/5 and 35.6% were within one point; supplied evidence-ID precision was 100%. One row (46) failed score-schema validation. This improves on the first split's MAE of 2.4833 and 25% within one point, but accuracy is still weak. A label audit had found the original split placed all three learning-dimension score-4 examples in evaluation and none in training; the split generator now preserves at least one training example for each observed dimension/score label. The team elected to omit hosted-model evaluation; the recorded local inference cost was $0.

| Model | Examples | MAE | Within 1 point | Score coverage | Valid JSON / schema | Evidence ID precision | Mean latency | Mean cost / score |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Base Qwen2.5-1.5B-Instruct | 60 | N/A (all abstained) | N/A | 0% | 100% / 100% | N/A (no citations) | 2,984 ms | $0.0000 |
| Fine-tuned Qwen2.5-1.5B-Instruct | 60 | 2.1186 | 35.6% | 98.3% | 100% / 98.3% | 100% | 3,057 ms | $0.0000 |
| Hosted fallback | Omitted by team decision | N/A | N/A | N/A | N/A | N/A | N/A | N/A |

Fine-tuned MAE by rubric dimension was demand pain 1.8, competition 2.0, differentiation 1.9, feasibility 3.11, risk 2.4, and learning 1.6. One output (row 46) failed score-schema validation. The hosted-model comparison was omitted by team decision; therefore, the required three-way comparison is incomplete. The experiment is limited by the small, single-public-card-per-example dataset and should not be treated as evidence of market validation or production calibration. Revised predictions and metrics are retained under [`eval/finetuning/`](../../eval/finetuning/); the trainer state and loss plots in that directory are from the initial run.

Per-split label counts are in [`label_distribution.csv`](../../eval/finetuning/label_distribution.csv). The revised run used the score-coverage candidate split after its local label-distribution guard was added.

## 6. AgenticOps

M13 stores JSONL records by run ID and exposes trace and recorded-tool replay endpoints. It enforces configured per-run caps for tokens, pages, steps, and cost. When hosted fallback is enabled, before Discover scoring starts M1 shows the matched candidates and total worst-case hosted fallback cap when it exceeds the approval threshold; the user can approve or decline, and the 15-minute decision is recorded in M13. Hosted fallback is disabled by default, so the default local-only run has no hosted API cost or approval prompt. The gateway exposes aggregate metrics and a two-window score drift endpoint; drift abstains when either window has too few samples. A run that reaches any cap stops; it does not resume mid-run. The hosted approval path was not exercised in the evidence collected for this report.

## 7. Platform and delivery

On 2026-12-01, the Docker Desktop Compose stack was built and started with 12 services. The gateway readiness endpoint returned `ready`; PostgreSQL, Redis, knowledge, and verdict reported healthy. Redis runs as its non-root UID because the image entrypoint could not switch users after all capabilities were dropped. The host Ollama service listed `llama3.2:3b` and `nomic-embed-text:latest`; a successful listing confirms availability, not model quality or latency. On 2026-12-05, Python `compileall`, Kubernetes Kustomize rendering, and YAML parsing for 20 manifests passed. Nine verdict tests and four fine-tuning tests passed locally. GitHub Actions completed all 13 pull-request checks successfully: the quality job and all 12 Docker build-and-scan matrix jobs (screenshot 03). The active main ruleset requires one pull-request approval and all 13 checks (screenshot 01). On 2026-12-06, Jenkins build #3 checked out `dbd5757`, passed its configured test/compile checks (42 tests across the logged suites), and built/tagged all 12 local images; feature-branch conditions correctly skipped Push, Deploy, Smoke, and nightly evaluation (screenshot 05). The broader suite has therefore passed in Jenkins, although it has not completed locally on the host because the tool-layer's FastAPI and Redis dependencies are not installed there. The project persists Compose data under the repository's ignored `data/` directory.

On 2026-12-05, the existing Minikube profile was restarted with Calico and metrics-server; all 12 project pods in `idea-validator` reached `1/1 Running`. The pod state is captured in screenshot 07. An analyst deployment restart and rollback both completed successfully, and the deployment returned to 1/1 available (screenshot 08). On 2026-12-05, Calico NetworkPolicy enforcement was smoke-checked: a gateway request to example.com failed with `URLError`, while M5 reached the GitHub API with HTTP 200 (screenshot 09). A low-activity `kubectl top` snapshot showed 2–11m CPU and 3–68Mi memory per project container (58m CPU and 586Mi combined); the Minikube node showed 430m CPU (3%) and 3612Mi memory (46%). This single snapshot is not a peak-load or capacity evaluation. GitHub Actions checks passed and the active main ruleset is captured in screenshots 01 and 03. Jenkins build #3 passed on the feature branch and built all 12 local images (screenshot 05); it did not push images or deploy to Kubernetes because those stages are restricted to `main`. Jenkins main build #4 completed Push, Deploy to test, and Smoke successfully on 2026-12-06 (screenshot 16); the optional nightly M11 evaluation skipped because its ConfigMap is not configured. Peak-load evaluation and resource request/limit rationale remain outstanding; do not infer those results from the manifests.

## 8. Known limits and next steps

Known limits in the current repository include heuristic niche analysis, an M8 debate capped at three rounds, model-dependent M12 support judgments with an explicitly marked lexical fallback, weak fine-tuned score accuracy and zero baseline score coverage on the 60-row evaluation, one fine-tuned schema-invalid output, no hosted-model comparison, no mid-run budget resume after a cap stops a workflow, and no recorded-window drift evidence. All 1,581 current cards have embeddings, but retrieval results use the existing exploratory query/relevance set and were not independently re-reviewed for the expanded corpus. The team-reviewed M11 aggregate results are recorded, but raw case inputs/results were not supplied and the evaluation was not independently reproduced in this checkout; the M11 rule changes described by the tuning note are not present in the current code tree. Jenkins main release build #4 passed; the optional nightly M11 evaluation still needs its raw-case ConfigMap. The team confirms FA and AM are the manual signatures in the contribution record. Approximately 60 team hours (~30 each) are recorded. The merge-conflict PR was resolved and merged according to the team; screenshot 02 records the genuine conflict before resolution. The feature-branch Jenkins run and synthetic M11 branch demonstration are complete.

## 9. Team contributions and sign-off

The following split and work areas are team-reported. The team confirms that initials FA and AM are their manual signatures.

| Team member | Share | Main work areas | Approximate hours | Manual signature |
|---|---:|---|---:|---|
| Faizan Ahmed (24I-3145) | 50% | Kubernetes and Docker | 30 | FA |
| Abdul Mueed (24I-3084) | 50% | GitHub Actions and CI/CD pipelines | 30 | AM |

Git history records commits under Faizan Ahmed; the contribution areas above reflect the team's stated work split and do not change commit authorship.

## Screenshots and captions

Capture and caption the required evidence using [the screenshot checklist](../screenshots/README.md). Insert the actual screenshots after the 10-page report body, as required by the assignment.

### 01. Protected main ruleset

![The active main ruleset requires a pull request, one approval, quality, and all 12 Docker checks.](../screenshots/01-protected-main-pr.png)

The active `main` ruleset targets the default branch, requires one pull-request approval, and lists the quality check plus all 12 Docker checks.

### 02. Merge-conflict pull request

![Abdul's pull request shows the conflict with main before it was resolved.](../screenshots/02-merge-conflict-pr.png)

The second documentation PR conflicted with the first on the same line. The team reports resolving and merging the PR after review; this screenshot records the conflict state.

### 03. GitHub Actions pull-request checks

![All 13 pull-request checks passed, including the 12 Docker matrix checks and quality.](../screenshots/03-github-actions-green.png)

GitHub Actions completed the quality job and all 12 Docker build-and-scan jobs successfully after the Trivy action reference was corrected.

### 04. Earlier GitHub Actions failure

![The earlier PR run shows the quality job passed while all 12 Docker matrix jobs failed because the Trivy action reference could not be resolved.](../screenshots/04-github-actions-failing.png)

This was an action-version resolution failure (`aquasecurity/trivy-action@0.24.0`), not a failed application test. The action reference was corrected before the later green run.

### 05. Jenkins feature-branch build

![Jenkins build #3 passed its configured checks and built all 12 local images.](../screenshots/05-jenkins-green.png)

Jenkins build #3 passed the configured checks and built/tagged all 12 local images. Main-only push, deploy, smoke, and nightly stages were skipped on the feature branch.

### 06. Earlier Jenkins build failure

![Jenkins build #2 failed.](../screenshots/06-jenkins-failing.png)

The build #2 console log reports that `scripts/build_images.sh` was denied execution during Build and tag (exit code 126), after Checks passed. Push, deployment, smoke, and nightly stages were skipped. Build #3 later passed after the script-execution fix.

The merge-conflict PR was completed and merged according to the team. Screenshot 02 records the genuine conflict before resolution.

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

The base model abstained on all rows. The fine-tuned model had 98.3% score coverage, MAE 2.1186, and 35.6% within one point; one response failed score-schema validation. Hosted-model evaluation was omitted by team decision, so the required three-way comparison is incomplete.

### 16. Jenkins main release

![Jenkins main build #4 shows the release pipeline completed successfully.](../screenshots/16-jenkins-main-release.png)

On 2026-12-06, main build #4 pushed the 12 commit-tagged images, deployed workloads to Minikube, and passed Smoke. The optional nightly M11 evaluation was skipped because its raw-case ConfigMap is not configured.

### Validate smoke run

![A user-submitted student assignment tool idea is validated and abstains because its retrieved evidence is from one platform.](../screenshots/validate-insufficient-evidence.png)

The Validate UI displayed the hard evidence-gate failure and the six dimensions abstained without rubric scoring.
