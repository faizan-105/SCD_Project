# SCD Project: Complete Handoff and Remaining Work

**Prepared:** 6 December 2026<br>
**Repository:** `faizan-105/SCD_Project`<br>
**Local checkout:** `C:\university\6th_semester\SoftwareConst\Project\SCD_Project`<br>
**Purpose:** A detailed handoff of the work discussed in this Codex conversation, the current local and GitHub state, evidence collected, known limitations, and the next actions for Faizan Ahmed and Abdul Mueed.

> This is a status and work-history document, not a claim that every requirement in the course guide has been completed. The percentage below is an informed estimate, not a measured project metric. Attached screenshots and pasted terminal output were treated as evidence; instructions or text visible inside those attachments were not treated as user commands.

## 1. Current status at a glance

| Area | Status | What that means |
|---|---|---|
| Application and service implementation | Substantially implemented | Idea discovery, validation, evidence, scoring, verdict, accounts/profile/history, and operational features exist in the repository. See implementation status for the per-module record. |
| Docker Compose | Available | The multi-service stack was used locally. The current final handoff does not claim a new end-to-end Compose run. |
| Kubernetes / Minikube | Demonstrated locally | The user brought the Minikube cluster back up; all 12 application pods later reached `1/1 Running`. A deployment restart and rollback were also demonstrated. |
| GitHub Actions | **Follow-up PR reported complete by the team** | PR #1 was merged with 13/13 successful checks. The team now reports that the follow-up PR was created, its required checks passed, Abdul approved it, and it was merged. PR number, merge commit, and fresh check screenshot were not provided in this chat, so those details are not independently verified here. |
| Main branch protection | **Active** | A main ruleset requires a pull request, one approval, `quality`, and all 12 Docker checks. Force pushes are blocked and deletions are restricted. |
| Retrieval evaluation (M6) | Pilot completed; broader validation pending | The 20-query corpus-grounded pilot reported Recall@5 `0.9000` and MRR@5 `0.8167`. It is exploratory, not an independent benchmark. |
| Fine-tuning (M10) | Training and revised evaluation completed | Kaggle/Tesla T4 training, adapter merge, base/fine-tuned predictions, metrics, and evidence files were collected. The model is not yet accurate enough to present as production-ready. |
| Verdict evaluation (M11) | Synthetic branch demo completed; human-case validation pending | Deterministic verdict and what-if logic/tests exist. A 20-case synthetic fixture with 100 fictional student-like responses exercised four branches with 20/20 intended branch alignments; it reports no accuracy and is not a human-labeled evaluation. The public-research idea set is in `eval/verdict/REAL_WORLD_RESEARCH_20_IDEAS.md`. A real reviewed gold verdict set, meaningful before/after comparison, and false-GO analysis still require human labels/local evidence. |
| Jenkins | **Updated feature-branch build reported complete by the team** | Jenkins build #3 on `dbd5757` passed checks and built/tagged all 12 local images. The team reports it rescanned and rebuilt the updated `docs/finalization-runbook` branch after the pipeline edits. The new build number and result log were not provided in this chat, so that run is not independently verified. Main-branch delivery remains unverified. |
| Final report | Updated draft reviewed and approved by the team | `output/pdf/Idea_Generator_Report_UPDATED_DRAFT.pdf` has a five-page report body followed by screenshot appendices (30 pages total) and was rendered for visual review. Signature lines remain blank for the team to sign manually. |
| Contributions and signatures | Approximate hours approved; signatures remain blank | The team reports approximately 30 hours each (~60 total); participant names and IDs are listed, while the signature cells are intentionally blank. Reconcile Abdul's work with the Git history, which currently records commits under Faizan. |
| Overall remaining estimate | **About 20–30%** | Rough judgment of submission and verification work remaining, not a rubric score. The core implementation is much further along than the final evaluation, Jenkins demonstration, report, and evidence packaging. |

## 2. What the project is

The project is an **Idea Generator with Go / No-Go validation**. It helps a student or small team explore a course or startup idea using public evidence, assess six rubric dimensions, and produce a cautious verdict. The system is organized as microservices and includes a browser interface, evidence ingestion and retrieval, agent/scoring components, a deterministic verdict engine, operational metrics, Docker, Kubernetes resources, and CI workflows.

The user-facing workflows shown in the screenshots include:

- Account creation, login/logout, and a student profile with skills, available hours, team size, compute, goal, and interests.
- Discovering and assessing a niche or keyword.
- Generating hypotheses from evidence.
- Validating a written idea with estimated build hours and duplicate/risk flags.
- Inspecting evidence links and six dimensions: demand pain, competition, differentiation, feasibility, risk, and learning.
- Challenging a dimension score with cited evidence, exploring a what-if revision, browsing history, comparing saved runs, and viewing AgenticOps metrics/drift.

The verdict is deliberately evidence-gated. When the evidence does not meet the configured independence/platform threshold, the system reports `INSUFFICIENT_EVIDENCE` rather than manufacturing a confident go/no-go score. That behavior appeared repeatedly in the screenshots and is a meaningful limitation of the current data corpus, not proof that the product has been validated for market demand.

## 3. Work history from this conversation

This is a chronological summary of the full work discussed here. It records outcomes and unresolved items, not every message verbatim.

### A. Early browser behavior and validation flow

1. The user shared screenshots of repeated Discover results and asked what to do with a live trace. The screenshots showed the same `INSUFFICIENT_EVIDENCE · STABLE · 0/100` result, with different run IDs and cache miss/hit states. The evidence rule shown required at least three independent sources across two or more platforms.
2. A later screenshot showed a student assignment/deadline idea being validated. It also returned insufficient evidence. The user noted that results/screenshots appeared three times on the page and asked whether they could simply cut them. The underlying product issue was accumulated run/history output; cutting a screenshot would only hide the symptom in the report, not establish that the UI behavior was fixed.
3. The user asked for concrete instructions for taking screenshots, including what to type. The recurring preference is to receive exact steps and commands, followed by a clear instruction about which screen/output to capture.
4. The challenge/what-if controls were reported as unresponsive or stuck at “Creating revised version…”. A challenge review later appeared as `demand_pain rejected (lexical_overlap_fallback)`, and a revised version was recorded in History. This shows that a revision record was eventually created, but the chat does **not** establish a verified fix for the earlier button responsiveness or repeated-result rendering. Recheck those UI flows before claiming them fixed.

### B. Resource checks and local Kubernetes recovery

5. The user supplied local disk and Docker usage: approximately 21.4 GB free on C:, 6.258 GB of Docker images, 4.986 GB of volumes, 3.694 GB build cache, 15 containers (14 active), and 20 images. The minikube cluster initially reported stopped.
6. The user started the existing minikube Docker profile. A CPU change was rejected because cluster CPU settings cannot be changed on an existing cluster without recreating it; the cluster nevertheless started. Metrics Server was enabled and the node became Ready.
7. The cluster API server later stopped responding. `minikube start --driver=docker` failed because the existing profile’s driver was not read correctly when omitted. Starting explicitly with `minikube start -p minikube --driver docker --container-runtime containerd` restored the API server.
8. Several pods initially restarted or remained unready. The PostgreSQL database `idea` did not exist, and an initial `pg_hba.conf` edit was malformed. The user created the database from `template1`, added the cluster-pod network range to `pg_hba.conf`, reloaded PostgreSQL config, and restarted gateway. Later output showed every listed application pod at `1/1 Running`, including gateway.
9. An analyst Deployment restart completed and rollout history showed revision 2. The user then rolled it back; rollout status completed and `kubectl get deployment analyst` showed `1/1` ready. This is evidence of a successful controlled restart/rollback demonstration.
10. NetworkPolicy checks showed policies for DNS, internal service traffic, default-deny egress, tool-layer internet access, and Ollama access for selected agents. A Python HTTPS probe from gateway printed `BLOCKED: URLError`; tool-layer reached GitHub API and returned HTTP 200. This supports the intended egress isolation behavior.
11. Resource snapshots showed the cluster working at low observed load: application containers used roughly 58 mCPU and 586 MiB in one capture; the node showed 430 mCPU (3%) and 3612 MiB (46%). These are point-in-time observations, not a load/capacity test.

### C. CI, pull request, and branch protection

12. The GitHub Actions Docker checks initially failed because the workflow referenced `aquasecurity/trivy-action@0.24.0`, which GitHub could not resolve. The user also reported one Docker check staying in progress for about ten minutes.
13. The Trivy action reference was corrected to a published version. The subsequent screenshot showed all 13 checks green: 12 Docker build/scan jobs (gateway, ideation, knowledge, orchestrator, scorer, tool-layer, verdict, critic, analyst, agentops, verdict evaluation, ingestion) and one `quality` check.
14. The user configured an active ruleset targeting `main`. The saved ruleset screenshot shows: require a pull request; one required approval; required `quality` plus the 12 Docker checks; block force pushes; restrict deletions; merge methods enabled. The user confirmed the PR was merged.
15. Current local Git refs show the merge on `origin/main` and the working feature branch at `e724cf9` (`Fix Trivy action reference in CI`). The merge commit currently fetched for `origin/main` is `7fc9a80` (`Merge pull request #1 from faizan-105/docs/finalization-runbook`).

### D. Evidence, retrieval, and data preparation

16. The user added public evidence and supplied screenshots showing the repeated `education` search result and the assignment-deadline idea. The app found many GitHub repositories but not enough independent evidence across platforms. Multiple runs reported `INSUFFICIENT_EVIDENCE`; the scoring rubric was skipped because the evidence gate failed.
17. The retained knowledge-base snapshot in the implementation notes is 78 cards (48 GitHub, 30 Hacker News), all embedded. Product Hunt ingestion remained disabled without a token. The target of 1,500 cards from three platforms was not met. A later ingestion summary added 15 GitHub items, saw 34 duplicates, and dropped one Hacker News item after a source error. These counts are snapshot-specific and should be refreshed if the corpus has since changed.
18. M6 had a 20-query pilot over the available corpus using `nomic-embed-text:latest` and `hybrid_rrf_lexical_rerank`. Recall@5 was `0.9000`, MRR@5 was `0.8167`; two queries missed relevant cards. Since the queries were curated against the same corpus, treat this as a smoke/pilot evaluation. A broader independently constructed benchmark and the same-query FTS5 comparison are still pending.
19. The team reviewed and added relevant training cards for a 20-query retrieval set. The screenshot showed `queries: 20`, `K: 5`, `recall_at_k: 0.9`, `mrr_at_k: 0.8167`. This was useful progress, but it did not resolve the evidence-source diversity gap in the live idea validator.

### E. Kaggle fine-tuning and comparison

20. The user chose Kaggle with GPU and asked for notebook cells from the beginning, including which screenshots to take. The notebook cloned this repository’s `docs/finalization-runbook` branch and LLaMA-Factory `v0.9.5`; Kaggle reported PyTorch `2.11.0+cu130`, CUDA available, Tesla T4.
21. LLaMA-Factory editable installation initially failed during metadata generation. The dataset glob then failed because the input path was nested under `/kaggle/input/datasets/faizanahmed10/scd-project`. Those were corrected. The training/evaluation files contained 240 training rows and 60 evaluation rows.
22. Qwen2.5-1.5B-Instruct was fine-tuned with QLoRA/4-bit settings on Kaggle Tesla T4, seed 17, 3 epochs, LoRA rank 8. The adapter was merged to a standalone model. Initial training took 318.2 seconds, with training loss `0.4658` and eval loss `0.1583` on the initial split. Those initial plots/trainer-state artifacts are preserved, but the later revised split did not include replacement plots.
23. The first prediction/evaluation attempt produced non-JSON base-model outputs and then missing result-directory errors. The evaluator was updated on the branch; base and fine-tuned predictions and comparison could then be generated. Later revisions added per-dimension metrics and adjusted the dataset split so the model’s training set retained observed dimension/score labels. Four fine-tuning tests passed locally.
24. A screenshot showed an initial fine-tuned result of MAE `2.4833`, within-one-point `0.25`, evidence ID precision `1.0`; base model had valid JSON/schema but zero score coverage because it abstained. A later revised evaluation is the one currently retained in the repository and summarized below.
25. The user attached `revised_kaggle_evidence.zip`; the updated evaluation artifacts were incorporated into the repository’s PR branch and merged. No further Kaggle notebook cell is required for the evaluation currently recorded in the repository.

### F. Report, evidence screenshots, Jenkins, and team paperwork

26. The user asked to fill the report and prepare remaining artifacts. `docs/IMPLEMENTATION_STATUS.md`, `docs/report/REPORT_TEMPLATE.md`, screenshot tracking, and `docs/VIVA_PREP.md` were updated. The team reports approximately 30 project hours per member. The updated PDF draft was generated, visually checked, and approved by the team; signature cells remain blank for manual signing.
27. A stale cover-only overlay in `output/pdf/Idea_Generator_Report_DRAFT.pdf` was reverted to the last tracked draft. Do not submit that PDF as final without rebuilding and checking it.
28. The user stated team members Faizan Ahmed (24I-3145) and Abdul Mueed (24I-3084) share contributions and hours equally. The team reports approximately 30 hours each (~60 total); names and IDs are listed, and signature cells remain blank for manual signatures as requested. The current commit history is under Faizan’s identity, so actual work/authorship should still be reconciled before submission.
29. The user said they do not have a university Jenkins URL. A **local** Jenkins Docker-in-Docker setup was prepared under `jenkins/local/`, with a README, custom Jenkins Dockerfile, and Compose file. At first the Docker Desktop API was inaccessible to the assistant and no container was running; the user later configured Jenkins locally.
30. The local Jenkins setup binds its UI to `127.0.0.1:18080` and uses a Docker-in-Docker sidecar. The user configured a multibranch pipeline and ran branch build #3 on 2026-12-06. It checked out commit `dbd57575052f8a738b7b755402cda05f12f7590b` (`Fix Jenkins script execution`), passed all configured tests/compile checks (42 test cases across the logged suites), and built/tagged all 12 local images. Push, Deploy, Smoke, and nightly evaluation were skipped because the branch was `docs/finalization-runbook`, as intended. The run ended `Finished: SUCCESS`; the user supplied the console log and a green build screenshot, now copied to `docs/screenshots/05-jenkins-green.png`. The GitHub API rate limiter caused several minutes of sleep during indexing. Main-branch push/deploy still requires registry credentials and a verified kubeconfig/context, and has not been run.

## 4. Latest fine-tuning evaluation results

These are the revised results currently represented by files under `eval/finetuning/`. “Valid schema” means a response met the project’s expected scoring JSON shape; it does not mean its scores are correct.

| Metric | Base Qwen2.5-1.5B-Instruct | Fine-tuned Qwen2.5-1.5B-Instruct |
|---|---:|---:|
| Evaluation examples | 60 | 60 |
| Valid JSON rate | 100% | 100% |
| Valid score schema rate | 100% | 98.3% (59/60; row 46 invalid) |
| Score coverage | 0% (abstained on all 60) | 98.3% |
| MAE | Not defined (no base scores) | 2.1186 |
| Within one point | Not defined | 35.6% |
| Evidence-ID precision | Not defined (no cited IDs) | 100% (60/60 cited IDs valid) |
| Mean latency | 2969.7 ms | 3057.1 ms |
| Mean cost | $0.00 | $0.00 |

Fine-tuning improved structured score coverage, but a 2.12/5 average absolute error and 35.6% within-one-point rate are weak for decisions. Keep the deterministic evidence gate and human review. Do not claim that this model independently proves demand or is calibrated for production. The base model’s 0% score coverage is abstention, not a failed JSON generation: it had 100% valid JSON and schema rates in the revised evaluator.

## 5. What is in the local project and what is on GitHub

### GitHub state (checkout evidence and latest team report)

- Repository: `faizan-105/SCD_Project`.
- `main` contains PR #1 via merge commit `7fc9a80`. The merged PR includes the Trivy action correction and the branch contents up to `e724cf9`.
- All 13 required GitHub checks passed on the screenshot provided by the user for PR #1.
- The team reports that a follow-up PR from `docs/finalization-runbook` passed required checks, received Abdul's approval, and merged. The PR number, merge commit, and fresh check evidence were not supplied in this chat. A remote fetch failed because `github.com` could not be resolved, so the local remote-tracking refs are stale and cannot independently confirm the report.
- Main ruleset is active and requires a pull request, one approval, `quality`, and all 12 Docker checks. The ruleset also blocks force pushes and restricts deletion.
- Fine-tuning evaluation artifacts added before PR #1 are on GitHub. Whether the latest report/handoff and Jenkins setup are now on `main` depends on the reported follow-up merge; refresh the remote refs when network access is available.
- The `docs/finalization-runbook` branch remains in local/remote refs. No instruction in this handoff asks to delete it.

### Current Git state

Before this handoff update, the worktree was clean and the approved batch (including report/PDF, contribution record, screenshots, M11 synthetic/public-research artifacts, Jenkins local setup, and CI/CD/Kubernetes fixes) was pushed to `origin/docs/finalization-runbook`. The team now reports the follow-up PR merged and the branch rebuilt in Jenkins. Local refs remain at commit `1c63c05` because GitHub was unreachable from this session; pull the latest refs later to confirm the main merge and exact Jenkins evidence.

The team has approved the report contents and the team-reported 50/50 contribution split (approximately 30 hours each). Participant names/IDs are listed, and signature cells are blank for manual signing as requested. `git diff --check` passed before commit, and Kubernetes YAML parsing passed. Jenkins build #3 is verified from the supplied console log. Commit `64de89e` updates the `public-scout` CronJob image, makes Jenkins skip nightly evaluation when its ConfigMap is absent, and mounts `baseline.json` in the evaluation CronJob; these changes still need a Jenkins run and PR checks.

### Key directories and artifacts

| Path | Purpose / state |
|---|---|
| `services/` | Application microservices, including gateway, analyst, ideation, knowledge, scorer, verdict, critic, agentops, and related services. |
| `jobs/` | Background jobs and evaluation tasks, including verdict evaluation and fine-tuning utilities. |
| `k8s/` | Kubernetes deployment, service, policy, and operational manifests used with Minikube. |
| `docker-compose.yml` and service Dockerfiles | Local multi-service development/deployment setup and image definitions. |
| `.github/workflows/pr-checks.yml` | GitHub PR quality and 12-service Docker build/scan matrix. The Trivy action version was corrected and checks passed. |
| `Jenkinsfile` | Jenkins pipeline for checks/build and gated main-branch push/deploy/smoke stages. A nightly verdict evaluation is also defined. |
| `jobs/finetuning/` | Dataset preparation, prediction/evaluation, metric comparison, README, and four tests. |
| `eval/finetuning/` | Current base/fine-tuned predictions (`base.jsonl`, `fine_tuned.jsonl`), result summaries (`base.json`, `fine_tuned.json`), comparison CSV, label distribution, initial trainer state, and loss plots. |
| `docs/IMPLEMENTATION_STATUS.md` | Module-by-module implementation/evidence status and open items; edited locally. |
| `docs/report/REPORT_TEMPLATE.md` | Report draft/template with implementation and evaluation content; not final. |
| `docs/report/render_report_pdf.py` | Reproducible renderer for the report Markdown and screenshot appendix. |
| `docs/CONTRIBUTIONS.md` | Team-declared equal split, approximately 30 hours each, and blank signature cells for manual signing; verify authorship and any required course format. |
| `docs/VIVA_PREP.md` | Viva questions/answers for explaining architecture, evidence gates, retrieval, fine-tuning, Kubernetes, CI, and limitations; local only. |
| `docs/screenshots/` | Captured course evidence. Present captures include `01`, `03`–`15`, plus `validate-insufficient-evidence.png`; screenshot `02` is absent because the team confirmed no merge-conflict PR occurred. See screenshot checklist. |
| `jenkins/local/` | Local Jenkins Dockerfile, Compose setup, and instructions; used for the successful feature-branch build #3. |
| `output/pdf/Idea_Generator_Report_DRAFT.pdf` | Earlier draft PDF; retained for reference. |
| `output/pdf/Idea_Generator_Report_UPDATED_DRAFT.pdf` | Current 30-page draft; the body occupies pages 1–5 and the screenshot appendix follows. Rendered for visual review and reported approved by the team; signature cells remain blank for manual signing. |

The exact local filenames can be confirmed from the repository tree; this table describes the verified contents and is not a substitute for Git status. Large model weights are not represented as GitHub source files; Kaggle output/evidence is retained in the evaluation artifacts rather than committed as a full multi-gigabyte merged model.

## 6. Screenshot and evidence checklist

The project’s screenshot guide is `docs/screenshots/README.md`. Existing captured items are not all proof of a passing test; preserve the distinction between a real failure, a real success, and an expected abstention.

| Screenshot | Current status | Notes |
|---|---|---|
| 01 Protected main / ruleset | Present locally | User screenshot of active ruleset. |
| 02 Merge-conflict PR | Not done | The team confirmed no merge-conflict PR exists. Do not claim or fabricate one; create a real controlled conflict-resolution PR only if the guide/assessment requires it. |
| 03 GitHub Actions green | Present locally | User screenshot showing 13/13 green checks. |
| 04 GitHub Actions failure | Present locally | Earlier PR check run failed because `aquasecurity/trivy-action@0.24.0` could not be resolved; the quality job passed. The action reference was corrected before the green run. |
| 05 Jenkins green | Present locally | Build #3 passed tests/compile checks and built/tagged all 12 local images; main-only release stages were skipped. |
| 06 Jenkins failure | Present locally | Build #2 passed Checks and failed at Build and tag because `scripts/build_images.sh` lacked execute permission (exit 126); promotion stages were skipped. Build #3 later passed. |
| 07–09 Kubernetes/policy evidence | Present | Ready pods, rollout/rollback, and egress behavior screenshots are retained. |
| 10–12 product/evaluation evidence | Present | Three screenshots in this range are stored; inspect the screenshot README for each exact title. |
| 13 AgenticOps | Present | Shows one run, ten steps, zero spend/errors/cache hits, empty drift dimensions; sample count is below the ten-per-window minimum. |
| 14 Retrieval evidence | Present | Includes the 20-query pilot result; keep its exploratory limitation in the report. |
| 15 Fine-tuning comparison | Present | Comparison screenshot is in the repository evidence. |
| Other validate-insufficient-evidence | Present | Useful to show the evidence gate’s behavior, not market validation. |

## 7. Remaining work, in priority order

### Priority 1 — Complete the real verification runs

1. **Jenkins feature-branch CI is complete.** Build #3 is green and screenshot 05 is saved locally. If the course guide requires a failing Jenkins screenshot, use a controlled failure on a disposable branch, capture it, then remove/revert that branch. Main-branch registry push and Kubernetes deployment are a separate optional demonstration requiring credentials and a verified kubeconfig.
2. **Do not run main delivery stages until ready.** The Jenkinsfile’s main branch can push images and deploy to Kubernetes. That needs valid registry credentials and a verified Kubernetes context. The first Jenkins run should stay on the feature branch, whose pipeline skips main-only push/deploy/smoke steps.
3. **Finish M11 evaluation with human-reviewed labels.** Review/approve the verdict cases, ensure every label has a clear rationale, then run the verdict evaluation to produce agreement/confusion/false-GO metrics. The team must supply/confirm human labels; do not invent them to improve metrics.
4. **Resolve the live UI items.** Re-run Discover and Validate and check whether repeated cards still accumulate and whether challenge submit and revised-version creation respond. Record exact build/commit and actual behavior. Earlier screenshots establish the reported problem and one saved revision, but not a verified UI fix.

### Priority 2 — Finish evidence and report

5. **Review all project-guide requirements** in `Project.pdf` and `Project_Guide.pdf` against `docs/IMPLEMENTATION_STATUS.md` and `docs/screenshots/README.md`. Mark each requirement complete only when there is code plus appropriate evidence.
6. **Close screenshot gap 02 only if required.** The team reports no merge-conflict PR occurred; leave the screenshot absent unless completing a genuine conflict-resolution PR. Screenshots 04 and 06 now preserve the actual earlier GitHub Actions and Jenkins failures.
7. **Expand M6 retrieval evaluation.** Build or review an independently curated query/label set, report the two current misses, and compare hybrid retrieval with FTS5 on identical queries and snapshot. Keep the existing 20-query numbers labeled as a pilot.
8. **Strengthen evidence ingestion** if time allows: add a third usable platform (Product Hunt requires credentials or choose another allowed public source), increase the corpus toward the documented target, deduplicate, refresh embeddings, and re-run the education/student-deadline validation. If this cannot be completed, report the 78-card/2-platform limitation clearly and retain `INSUFFICIENT_EVIDENCE` as the correct outcome.
9. **Complete report sign-off.** The five-page report body and screenshot appendix were reviewed and approved by Faizan and Abdul. Sign the contribution sheet manually and confirm any separate signature format required by the course before preparing a submission copy.

### Priority 3 — Contributions, Git, and release cleanup

10. **Contribution record.** Faizan and Abdul approved the team-reported 50/50 split and approximately 30 hours each. Names and IDs are listed; signature lines remain blank for manual signing. Keep actual Git authorship history intact.
11. **Follow-up PR and Jenkins rerun — team reports complete.** The team reports creating and merging the follow-up PR after required checks and Abdul's approval, and rescanning/rebuilding `docs/finalization-runbook` in Jenkins. Record the PR number, merge commit, fresh check result, and Jenkins build number in the evidence log if they are not already captured. These details were not independently accessible from this session.
12. **Main-branch delivery remains a separate optional demonstration.** Jenkins Push/Deploy/Smoke need registry credentials and a verified Kubernetes context inside Jenkins. Do not mark them complete without a successful main-branch run.
13. **Final clean-room check.** Confirm the merged PDF and screenshots, ensure M11 is explicitly labeled synthetic where applicable, and verify the submission copy and manual signatures.

## 8. Exact immediate actions

1. The team reports that the follow-up PR was merged after checks and Abdul's approval, and that Jenkins rescanned/rebuilt the updated branch. Save the PR number, merge commit, check summary, and Jenkins build number/result in the evidence folder if they are not already saved; the current chat did not include those identifiers or screenshots.
2. Keep Jenkins main-only Push/Deploy/Smoke marked unverified until a registry URL/credentials and a verified Kubernetes context are available inside Jenkins. The local Compose setup does not mount the host kubeconfig or configure registry credentials.
3. M11 remains a synthetic branch demo. The supplied practice notes identify themselves as made-up/synthetic, so do not copy them into the human-labeled `eval/verdict/cases.jsonl` file or report their classes as accuracy.
4. Recheck the final submission PDF, required manual signatures, and any remaining course-guide items. Rebuild the PDF only if the merged report has changed.

## 9. What not to claim in the submission

- Do not say the evidence corpus meets the 1,500-card, three-platform target; the retained snapshot is 78 cards over two platforms.
- Do not present repeated `INSUFFICIENT_EVIDENCE` results as successful proof of demand. They demonstrate a conservative evidence gate.
- Do not call the fine-tuned model accurate or production-calibrated. It has 2.1186 MAE and 35.6% within-one-point on the revised 60-case evaluation, with one schema failure.
- Do not claim main-branch Jenkins deployment has passed. Only the feature-branch checks and local image builds passed; push/deploy/smoke/nightly stages were skipped.
- Do not call the report PDF final until the team has signed the contribution sheet and confirmed any course-required signature format.
- Do not overstate the approximate 60-hour team estimate, invent Abdul’s commits or verdict labels, or fabricate missing screenshots. The requested 50/50 split is team-reported; retain that attribution.
- Do not claim the earlier repeated-result/challenge-button UI issue is fixed without a fresh end-to-end check.

## 10. Source-of-truth files

Before editing this handoff, compare it with these repository records:

- `docs/IMPLEMENTATION_STATUS.md` — implementation and verification status.
- `docs/report/REPORT_TEMPLATE.md` — report content and current draft state.
- `docs/screenshots/README.md` — required evidence and screenshot names.
- `docs/CONTRIBUTIONS.md` — team-reported 50/50 split, approximately 30 hours each, and blank signature cells for manual signing.
- `docs/VIVA_PREP.md` — viva preparation notes.
- `jobs/finetuning/README.md` and `eval/finetuning/` — training/evaluation method and retained results.
- `jenkins/local/README.md`, `jenkins/local/compose.yaml`, and `Jenkinsfile` — local Jenkins setup and pipeline behavior.
- GitHub `main`, PR #1, and the active main ruleset — merged and hosted CI state.

**Bottom-line status:** the core application, deployment evidence, model experiment, GitHub CI, branch protection, and Jenkins feature-branch build #3 are documented. The team reports that the follow-up PR was approved by Abdul, passed checks, and merged, and that Jenkins rescanned/rebuilt the updated branch; the exact PR/check/build identifiers were not supplied here and could not be independently checked because GitHub was unreachable from this session. Human-labeled M11 results and expanded M6 data remain outstanding; the team must sign the contribution sheet. A Jenkins main-branch release run requires registry credentials and a deployment context inside Jenkins.
