# Finalization runbook

Run these steps in order to avoid rebuilding the stack or repeating evaluations. All project data and screenshots stay under this repository; `.env` and `data/` are ignored by Git. Keep reviewed evaluation outputs under `eval/` so they can support the report. Never paste API keys into the report or screenshots.

## 1. Update and rebuild only changed services

From PowerShell, in the repository root:

```powershell
git switch docs/finalization-runbook
git pull --ff-only
docker compose build gateway scorer ideation critic orchestrator
docker compose up -d gateway scorer ideation critic orchestrator
docker compose ps
```

For a no-hosted-cost run, keep `HOSTED_FALLBACK_ENABLED=false` in the ignored `.env` file (the default). The gateway will not request paid-model approval, and M10/M5 will block hosted scoring calls.

Open `http://localhost:8000`, sign in, save a profile, and try Discover, Generate, Validate, challenge, and what-if. Ollama should already be running with `llama3.2:3b` and `nomic-embed-text:latest`.

## 2. Collect source data

Keep any credentials in the ignored project `.env` file. The public Stack Exchange source needs no API token. For a bounded full-volume collection through the first 15 Stack Exchange pages:

```powershell
docker compose run --build --rm ingestion
docker compose run --rm ingestion python ingest_public.py --max-items 1 --stackoverflow-items 1500
```

For a quick local UI seed batch before the full collection, pass the script and its arguments explicitly because the Compose service defines a default command:

```powershell
docker compose run --rm ingestion python ingest_public.py --max-items 25
```

The collector routes Stack Exchange reads through M5 and stores question titles/metadata with author attribution and canonical URLs; it does not copy answer bodies. Anonymous Stack Exchange paging is capped at page 25. Product Hunt remains optional and is included only when a token is configured and `PRODUCT_HUNT_ENABLED=true`.

Save the per-source added/duplicate/error counts. The measured 2026-12-06 snapshot and run metrics are tracked under `eval/ingestion/`; the authoritative live counts are available from the knowledge service `/stats` endpoint. The raw SQLite database remains in the ignored `data/` directory.

## 3. Review retrieval quality

After ingestion, review the results for every query in `eval/retrieval/queries.jsonl` and fill `relevant_card_ids` with real card IDs. Keep at least 20 reviewed queries. Then run:

```powershell
docker compose --profile evaluation run --build --rm retrieval-eval
```

Save the Recall@5/MRR output and note the retrieval mode, embedding model, date, and reviewers. Do not report results until every query has reviewed labels.

## 4. M11 tuning record and Jenkins nightly input

The team-reviewed 38-case aggregate comparison and threshold decision are recorded in [`eval/verdict/VERDICT_TUNING.md`](../eval/verdict/VERDICT_TUNING.md). The current decision keeps T_go=70, T_no=50, and floor=1.5. The supplied files do not include the raw per-case request rows or before/after result JSON; `eval/verdict/cases.jsonl` is empty. The report records this limitation. Do not copy the separate synthetic fixtures into `cases.jsonl`.

Jenkins can deploy the existing m11-verdict-evaluation CronJob, but its nightly stage will skip until Kubernetes ConfigMap m11-evaluation-cases contains reviewed cases.jsonl rows and baseline.json. Once those raw inputs are available, follow [`eval/verdict/README.md`](../eval/verdict/README.md) to create the ConfigMap. The aggregate markdown is report evidence; it is not a runnable evaluation input.

## 5. M10 hosted-model comparison (team decision: omit)

Per the team's decision, do not run a hosted model. Keep the report explicit that the required three-way comparison is incomplete. The base/fine-tuned results remain the only measured comparison; do not fill hosted metrics with estimates.

## 6. Deploy to Minikube and capture platform evidence

Use the Calico Minikube sequence in [`README.md`](../README.md#minikube-deployment) only after the local run and data snapshot are saved. Deploy all project images, then capture the required pod, rollout/rollback, and enforcing-NetworkPolicy evidence from [`screenshots/README.md`](screenshots/README.md). Measure `kubectl top pods -n idea-validator` and use those observations to justify resource requests/limits; do not call the current estimates measured values.

## 7. Pull request, CI, report, and team evidence

Open the [project pull request](https://github.com/faizan-105/SCD_Project/pull/new/docs/finalization-runbook), let GitHub Actions finish, and capture both real green and failing runs. Configure protected `main`; complete the planned conflict-resolution PR and Jenkins success/failure exercises without merging a deliberately failing change. Capture all filenames listed in [`screenshots/README.md`](screenshots/README.md).

Keep [`report/REPORT_TEMPLATE.md`](report/REPORT_TEMPLATE.md) aligned with measured results, keep its body within 10 pages, and put screenshots after the body. The contribution table records the team's confirmed 50/50 split, approximate hours, work areas, and requested initials; retain actual Git authorship history. Keep the AI-use log accurate.

## 8. Team exercise evidence and remaining release demo

### Merge-conflict PR — completed per team

The team reports that the conflict was resolved and the PR merged. Screenshot `docs/screenshots/02-merge-conflict-pr.png` records the genuine conflict before resolution. The completed resolution leaves `docs/merge-conflict-exercise.md` with a joint completion line.

The following steps describe the exercise that was performed, for audit context:

Use two branches and change the same sentence in a disposable documentation file. This creates a real, reviewable conflict without risking application code.

1. Faizan creates `task/faizan/conflict-demo` from the latest `main`, adds `docs/merge-conflict-exercise.md` with one sentence (for example, `Conflict exercise owner: Faizan.`), commits, pushes, and opens a PR to `main`. Do not merge it yet.
2. Abdul creates `task/abdul/conflict-demo` from that same latest `main`, adds the same file and same line but with different wording (for example, `Conflict exercise owner: Abdul.`), commits, pushes, and opens a second PR to `main`.
3. Merge Faizan's PR after its required approval and checks pass. The second PR should now show that it conflicts with `main`.
4. On Abdul's branch, merge the latest `main`, resolve the conflict while noting both members' contributions, then commit and push. The second PR should become mergeable; get its required review/checks and merge it.
5. Capture the second PR while GitHub shows the conflict and again after resolution. Save the conflict screenshot as `docs/screenshots/02-merge-conflict-pr.png`; keep both captures factual and unedited.

Example local resolution commands on Abdul's branch:

```powershell
git fetch origin
git switch task/abdul/conflict-demo
git merge origin/main
# Edit docs/merge-conflict-exercise.md to resolve the conflict.
git add docs/merge-conflict-exercise.md
git commit -m "docs: resolve contribution exercise conflict"
git push
```

### Jenkins release demonstration

The feature-branch build already demonstrates Checks and local image builds. The Jenkinsfile deliberately skips Push, Deploy, and Smoke outside `main`. A main run pushes 12 images and updates workloads in `idea-validator`; capture the current Minikube state first and use the team's test registry/context.

1. Confirm `main` is protected, the desired code is merged to `main`, and all required GitHub checks passed.
2. Configure a registry reachable by the Jenkins Docker-in-Docker daemon. Store registry credentials in Jenkins credentials, never in the repository. Set the Jenkins `REGISTRY` value to the registry namespace used for `idea-*` images. Log in through the Jenkins Docker daemon and confirm a disposable test image can be pushed before the release.
3. Use a Jenkins agent with `docker`, `kubectl`, and network access to both the registry and Minikube API. Provide its Kubernetes context through a Jenkins secret-file credential or protected agent-side kubeconfig. Verify `kubectl get pods -n idea-validator` from that agent first. A kubeconfig that points to `127.0.0.1` or references local certificate paths may not work inside a Jenkins container; configure a reachable API endpoint and embedded certificates.
4. Scan the multibranch pipeline and run the discovered `main` job. Observe Checks, Build and tag, Push, Deploy to test, and Smoke. Confirm the tag matches the checked-out commit SHA and that rollout statuses and the smoke check pass.
5. Capture the successful Jenkins stage/console view, resulting image tags, and `kubectl get pods -n idea-validator`. Claim only stages that actually ran.
6. For a failing Jenkins demonstration, use a throwaway feature branch with a reversible intentional check failure. Capture its failed Checks stage and discard the branch. Never add a deliberate failure to `main` or run a deliberately failing release against the test deployment.

The current local Jenkins Compose service does not mount a Kubernetes context, and the release job needs `kubectl` available on its agent. If either prerequisite is missing, configure a suitable agent/context before running `main`; do not claim release success until Push, Deploy, rollout checks, and Smoke have passed.
