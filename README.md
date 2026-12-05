# Idea Generator with Go / No-Go

A student project decision-support system for discovering ideas and validating them with traceable evidence. Model-generated scores are advisory; the verdict is computed by deterministic rules in M11.

## Current implementation

- `services/verdict`: deterministic gates, weighted scores, confidence, sensitivity, and what-if suggestions; FastAPI endpoints at `/verdict`, `/health`, and `/ready`.
- `services/tool_layer`: HTTPS allow-list for official Hacker News, GitHub, and Product Hunt APIs, per-domain pacing, and Redis-backed response caching with an in-memory fallback.
- `services/knowledge`: deduplicating SQLite card store, basic instruction-text sanitization, optional Ollama embeddings, hybrid rank fusion, local reranking, Redis retrieval caching, and evidence IDs.
- `services/analyst`: transparent niche clusters, publication-month counts, six-month rising/flat/declining/saturated-proxy labels, keyword signals, and explicitly qualified opportunity gaps (M7).
- `services/ideation`: optional local Ollama ideator/gap-analyst/skeptic debate capped at three rounds, citation validation against M6, and M12 semantic filtering of evidence-supported objections that undermine a core assumption; uses an explicit template fallback when local generation is unavailable (M8).
- `jobs/ingestion`: repeatable collector for official HN/GitHub APIs and optional Product Hunt API (configure `PRODUCT_HUNT_TOKEN`).
- `services/agentops`: append-only JSONL traces, cost/step caps, recorded tool-result replay, run metrics, and scorer metadata for the signed-in drift dashboard. The monitor abstains until both windows have enough scorer calls.
- `services/scorer`: six versioned rubrics, four specialist roles (market insights, product strategy, delivery, risk), Ollama local scoring with bounded concurrency, evidence-ID validation, retry, and optional hosted fallback routed through M5. Hosted fallback is disabled by default.
- Local Discover assesses candidates one at a time by default, while M10 allows two simultaneous local rubric calls; tune `DISCOVERY_CANDIDATE_CONCURRENCY` and `LOCAL_SCORER_CONCURRENCY` for the available hardware.
- `services/orchestrator`: evidence retrieval, parallel scoring, deterministic verdict call, and per-step trace writes.
- `services/critic`: input-injection rail, local Ollama evidence-entailment review, a confidence threshold, and a visible lexical fallback when the model is unavailable.
- `services/gateway`: browser UI/API with route, service, repository, and database layers; account and profile storage, Discover/Generate/Validate/history/compare/challenge/what-if workflows, targeted duplicate/risk clarification, and live M13 trace progress during Validate.
- Gateway persistence uses PostgreSQL in Compose and Kubernetes, with SQLite retained as a lightweight fallback when `DATABASE_URL` is unset.
- M5 public-fetch, M6 retrieval and M11 verdict results use Redis caches with in-memory fallbacks; verdict keys include the full request, profile, rubric version, and current engine configuration. Increment `RUBRIC_SET_VERSION` when rubric files change so old verdicts cannot be reused.
- `docker-compose.yml`: local development stack for these services. The authenticated gateway exposes `POST /generate` to retrieve cards, call M7 analysis, and return M8 hypotheses; generated ideas can then go through `POST /validate`.
- `k8s/base`: initial namespace, verdict and knowledge workloads, persistent storage, and egress policies.
- `.github/workflows/pr-checks.yml` and `Jenkinsfile`: initial checks and delivery pipeline.

## GitHub branch and review workflow

The `pr-checks` workflow runs the `quality` job and a 12-image Docker build/scan matrix on pull requests. Create a topic branch for each change and open a pull request into `main`:

```powershell
git switch main
git pull --ff-only
git switch -c feat/short-change-name
# make and review the change
git add <changed-files>
git commit -m "Describe the change"
git push -u origin feat/short-change-name
```

In GitHub repository settings, protect `main`: require pull requests, one approving teammate review, resolved review conversations, the `quality` check, and every Docker matrix check produced by the workflow. Open a pull request first so GitHub has run the workflow and lists the current check names. Disable force pushes and branch deletion for `main`. See [GitHub's branch protection documentation](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches).

Each teammate should push while signed in to their own GitHub account and set the local Git author name and email to match that account. Keep code attribution tied to the person who made the change; a collaborator's access does not make a different person's commit their work.

Knowledge retrieval has an FTS5 baseline and optional Ollama embedding search with reciprocal-rank fusion and a deterministic lexical reranker. Set `EMBEDDING_MODEL` in `.env` to an installed Ollama embedding model to enable vectors; use the backfill endpoint for existing cards. A 20-query Recall@5/MRR runner is prepared; hand-judged relevant card IDs and measured results remain pending. M11 has a team-label evaluation runner that reports before/after confusion matrices and false-GO rate, plus Compose, Kubernetes CronJob, and Jenkins nightly paths; reviewed labels and measured results remain pending. M7 uses transparent heuristics; M8 runs up to three local debate rounds and uses a local semantic critic with a lexical fallback; debate and critic-quality evaluation remain pending. See [implementation status](docs/IMPLEMENTATION_STATUS.md).
- The assignment description and setup guide are in the parent workspace as `Project.pdf` and `Project_Guide.pdf`.

## Run the verdict service locally

```powershell
cd services/verdict
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn src.main:app --reload
```

Open `http://localhost:8000/docs`. Run the engine checks with `pytest` from `services/verdict`.

## Run the current local stack

```powershell
docker compose up --build
```

- Web app and gateway API: `http://localhost:8000` and `http://localhost:8000/docs`

The project defaults to the installed Ollama models `llama3.2:3b` for scoring/ideation and `nomic-embed-text:latest` for retrieval embeddings. Override `OLLAMA_MODEL` or `EMBEDDING_MODEL` in `.env` if you choose different installed models. M6 falls back to lexical retrieval if embedding calls are unavailable. The Docker Desktop connection defaults to `host.docker.internal`; Minikube uses `host.minikube.internal` from inside pods. Hosted fallback is disabled by default. To opt in, set `HOSTED_FALLBACK_ENABLED=true` and configure `HOSTED_MODEL_API_KEY`; otherwise scorer failures return without calling a paid service.

With hosted fallback explicitly enabled, Discover shows matched candidates and asks for approval before starting an assessment that could use the hosted model. The configured maximum is `$0.05` per candidate and the approval threshold is `$0.025`; a three-candidate request therefore shows at most `$0.15`. With the default local-only setting, the approval is skipped and M10 refuses any hosted call, so scoring has no hosted API cost. The approved or declined decision is recorded in AgenticOps metrics when fallback is enabled. Keep `MAX_RUN_COST_USD` consistent between the gateway and AgenticOps if changing the default.

To collect the assignment-sized public dataset, configure GitHub and Product Hunt credentials in `.env` (Product Hunt supplies the third source) and set `PRODUCT_HUNT_ENABLED=true`, then run `docker compose run --build --rm ingestion`. The API token stays in M5; the ingestion job receives only the enable flag. The one-shot job requests up to 500 records per source and prints added, duplicate, dropped, error, and elapsed-time counts by source. After signing in, query `GET /evidence/stats` to capture retained totals and per-source counts for the report.

Kubernetes includes a daily 02:00 Asia/Karachi `public-scout` CronJob, bounded to 50 records per source and 15 minutes. It refreshes Hacker News and GitHub through M5. To include Product Hunt, first configure its token in the `source-api-credentials` Secret, change `PRODUCT_HUNT_ENABLED` to `"true"` in `k8s/base/scout-cronjob.yaml` and `k8s/base/ingestion-job.yaml`, then re-apply the manifests. To run a one-off scout after deployment, use `kubectl create job --from=cronjob/public-scout manual-scout -n idea-validator`. Inspect its counts with `kubectl logs job/manual-scout -n idea-validator` and check signed-in `GET /evidence/stats` for cards retained. The CronJob uses `Forbid` concurrency and bounded retries/deadline so a slow run cannot overlap or continue indefinitely.

## Minikube deployment

The NetworkPolicy evidence requires a CNI that enforces Kubernetes policies. Minikube's default network plugin does not enforce them; start a cluster with Calico if creating a fresh cluster:

```powershell
minikube start --driver=docker --cni=calico
minikube addons enable metrics-server
docker compose build
docker compose --profile ingest build ingestion
minikube image load idea-verdict:dev
minikube image load idea-tool-layer:dev
minikube image load idea-knowledge:dev
minikube image load idea-analyst:dev
minikube image load idea-ideation:dev
minikube image load idea-ingestion:dev
minikube image load idea-verdict-eval:dev
minikube image load idea-agentops:dev
minikube image load idea-scorer:dev
minikube image load idea-critic:dev
minikube image load idea-orchestrator:dev
minikube image load idea-gateway:dev
kubectl apply -f k8s/base/namespace.yaml
kubectl create secret generic database-credentials -n idea-validator --from-literal=username=idea --from-literal=password='YOUR_URL_SAFE_PASSWORD' --from-literal=database-url='postgresql+psycopg://idea:YOUR_URL_SAFE_PASSWORD@postgres:5432/idea'
kubectl create secret generic source-api-credentials -n idea-validator --from-literal=github-token='YOUR_GITHUB_TOKEN' --from-literal=product-hunt-token='YOUR_PRODUCT_HUNT_TOKEN'
kubectl apply -k k8s/base
kubectl create configmap verdict-config -n idea-validator --from-file=verdict.yaml=config/verdict.yaml --dry-run=client -o yaml | kubectl apply -f -
kubectl rollout restart deployment/verdict -n idea-validator
kubectl get pods -n idea-validator
kubectl get hpa -n idea-validator
```

Set `ollama-model` in the `scorer-config` ConfigMap to a model listed by `ollama list`. In Minikube, the host Ollama service must accept connections from the cluster; verify access to `host.minikube.internal:11434` before launching scorer runs.

## Project layout

- `services/`: independently deployable modules
- `jobs/`: ingestion, fine-tuning, and evaluation jobs
- `rubrics/`, `config/`, `eval/`: versioned rubrics, engine parameters, and evaluation sets
- `schemas/data-contracts.schema.json`: shared JSON Schema definitions for cards, profiles, evidence, scores, verdicts, and traces; service request models also validate inputs at runtime
- `docs/screenshots/`: required screenshot names and report captions for the final local run-through
- `k8s/`: Kubernetes manifests
- `docs/`: decision records, AI-usage log, contribution table, and final report

For the deadline run-through, follow the ordered [finalization runbook](docs/FINALIZATION_RUNBOOK.md) and capture the files listed in `docs/screenshots/README.md`.

## Configuration and secrets

Copy `.env.example` to `.env` for local development. Its database password matches the Compose default and the existing project database; keep `.env` out of commits. The fetch/tool service is the only module permitted internet egress in Kubernetes.

Compose persists PostgreSQL, knowledge cards, gateway fallback data, and AgenticOps traces under the project’s ignored `data/` directory. This keeps application data with the project workspace without adding it to Git or container build contexts.

The gateway creates its PostgreSQL tables on startup. For an existing SQLite gateway file, copy it to the host and run `python jobs/migrations/sqlite_to_postgres.py path\to\gateway.sqlite3 --database-url "postgresql+psycopg://idea:YOUR_PASSWORD@localhost:5432/idea"` against the Compose database (bound to localhost only). For Minikube, first run `kubectl port-forward service/postgres 15432:5432 -n idea-validator` and use port `15432`. The migration is additive: existing PostgreSQL rows with matching primary keys are left intact.

## Status

The repository is being built incrementally against the assignment requirements. Data-source credentials, two-person contribution details, screenshots, cluster-specific measurements, and final report results must be supplied or collected during the team run-through.

## Retrieval evaluation

After ingestion, review the top results for each query in `eval/retrieval/queries.jsonl` and fill `relevant_card_ids` with the card IDs that a reviewer judges relevant. The evaluator refuses to run while any query is unlabeled, so it cannot silently report a fabricated score. With the Compose stack running, execute:

```powershell
docker compose --profile evaluation run --build --rm retrieval-eval
```

The runner prints macro Recall@5 and MRR@5 plus per-query results and records whether semantic embeddings were enabled. Set `EMBEDDING_MODEL` before collecting cards to index vectors as they arrive; use `POST /embeddings/backfill` on M6 for existing cards, repeating in batches until `remaining` is zero. `GET /stats` reports indexed-card coverage for the selected embedding model. Record the reviewed query set, retrieval mode, output, model, and collection date in the report. Compare FTS5 fallback and hybrid modes on the same 20+ reviewed queries.

## Verdict evaluation

Create at least 20 team-reviewed cases in `eval/verdict/cases.jsonl`; each case pairs the human verdict with its profile and six score inputs. Follow [the M11 evaluation instructions](eval/verdict/README.md) to compare the baseline with tuned weights and thresholds. The runner reports a confusion matrix and false-GO rate, and refuses to treat an empty or undersized dataset as a result. Keep `config/verdict.yaml`, `services/verdict/config.yaml`, and the Kubernetes `verdict-config` ConfigMap synchronized when adopting final tuning values. The report must include both matrices and reviewers' label process before the tuning claim is complete.
