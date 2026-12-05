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

Keep credentials in the ignored project `.env` file. Add valid GitHub and Product Hunt API credentials and set `PRODUCT_HUNT_ENABLED=true`. Then run:

```powershell
docker compose run --build --rm ingestion
```

For a quick local UI seed batch before the full collection, pass the script and its arguments explicitly because the Compose service defines a default command:

```powershell
docker compose run --rm ingestion python ingest_public.py --max-items 25
```

This bounded run collects from Hacker News and GitHub without requiring extra credentials. Product Hunt is included only when its token is configured and `PRODUCT_HUNT_ENABLED=true`.

Save the per-source added/duplicate/error counts. Sign in to the UI and capture `GET /evidence/stats` through `http://localhost:8000/docs` for the retained card counts and date range. Keep the ingested snapshot in the ignored `data/` directory.

## 3. Review retrieval quality

After ingestion, review the results for every query in `eval/retrieval/queries.jsonl` and fill `relevant_card_ids` with real card IDs. Keep at least 20 reviewed queries. Then run:

```powershell
docker compose --profile evaluation run --build --rm retrieval-eval
```

Save the Recall@5/MRR output and note the retrieval mode, embedding model, date, and reviewers. Do not report results until every query has reviewed labels.

## 4. Tune and evaluate M11

Build at least 20 team-reviewed cases in `eval/verdict/cases.jsonl`, covering GO, PIVOT, NO-GO, and INSUFFICIENT_EVIDENCE. Keep actual evidence and the profile/score inputs; labels must be assigned by people, not copied from model outputs. Run the current Compose configuration:

```powershell
docker compose --profile evaluation run --build --rm verdict-eval --cases /eval/cases.jsonl --url http://verdict:8000 --output /eval/results-current.json
```

For before/after tuning, follow [`eval/verdict/README.md`](../eval/verdict/README.md) with the same cases and save both confusion matrices, agreement, and false-GO rate. Update the ConfigMap and report only after reviewers accept the tuning.

## 5. Fine-tune and compare M10

Use a supported free Colab/Kaggle GPU rather than downloading another large model to this laptop. Prepare at least 300 evidence-backed examples, hand-check at least 60, and split by idea as described in [`jobs/finetuning/README.md`](../jobs/finetuning/README.md). Train, export, import the adapter, and run the base/fine-tuned/hosted comparison on the same held-out rows. Save metrics and one case where fine-tuning did not help. If the team cannot complete training, report that as a limitation; do not invent a comparison.

## 6. Deploy to Minikube and capture platform evidence

Use the Calico Minikube sequence in [`README.md`](../README.md#minikube-deployment) only after the local run and data snapshot are saved. Deploy all project images, then capture the required pod, rollout/rollback, and enforcing-NetworkPolicy evidence from [`screenshots/README.md`](screenshots/README.md). Measure `kubectl top pods -n idea-validator` and use those observations to justify resource requests/limits; do not call the current estimates measured values.

## 7. Pull request, CI, report, and team evidence

Open the [project pull request](https://github.com/faizan-105/SCD_Project/pull/new/docs/finalization-runbook), let GitHub Actions finish, and capture both real green and failing runs. Configure protected `main`; complete the planned conflict-resolution PR and Jenkins success/failure exercises without merging a deliberately failing change. Capture all filenames listed in [`screenshots/README.md`](screenshots/README.md).

Fill [`report/REPORT_TEMPLATE.md`](report/REPORT_TEMPLATE.md) from saved measurements, keep its body within 10 pages, and put screenshots after the body. Complete [`CONTRIBUTIONS.md`](CONTRIBUTIONS.md) together after Abdul's actual commits and review; both members must confirm hours, ownership, and signatures. Keep the AI-use log accurate.
