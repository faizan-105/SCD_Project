# Viva preparation notes

Use these notes to explain what the project does and what the team actually measured. Keep implementation claims separate from evaluation results and limitations.

## Short project explanation

Idea Generator helps a student explore a course or startup idea using public evidence. It retrieves source-linked cards, scores six dimensions with rubric-guided local models, and applies deterministic rules to return GO, PIVOT, NO-GO, or INSUFFICIENT EVIDENCE. The verdict engine, not an LLM, applies the final decision gates. The application has a browser UI, service-based backend, persistent profile/run storage, local Ollama inference, and Compose/Minikube deployment paths.

## Likely questions

### Why does the system require public evidence?

Idea assessment should be traceable to sources rather than unsupported model claims. The UI returns evidence links and IDs; M10 requires cited evidence, and M11 abstains when the evidence gate is not met. The current corpus is still small, so the app does not claim that its current evidence proves market demand.

### What happens during a validation run?

M1 accepts the idea and profile. M3 retrieves evidence from M6, checks whether enough independent sources and platforms exist, and skips rubric scoring when that gate fails. With sufficient evidence, the six rubric dimensions are scored, then M11 applies the configured gates and weights. M13 records the trace, step counts, and spend.

### What are the six scoring dimensions?

Demand pain, competition, differentiation, feasibility, risk, and learning. They use versioned rubrics. M10 returns structured scores and evidence IDs; M11 calculates the final verdict using deterministic configuration.

### Why use a deterministic verdict engine after model scoring?

The model can summarize evidence and propose dimension scores, but the GO/NO-GO decision needs explicit, inspectable rules. M11 applies source coverage, available hours, legal/safety, duplicate, confidence, and score-threshold rules consistently. Its thresholds are design defaults and still need evaluation against a team-reviewed verdict-label set.

### What prevents the model from making unsupported claims?

The scoring schema checks evidence IDs against supplied cards. M12 reviews claims against cited evidence using local Ollama, with a clearly reported lexical fallback when semantic review is unavailable. These controls reduce unsupported output, but the team has not completed a broad semantic-calibration evaluation.

### How does retrieval work, and what did you measure?

M6 combines semantic candidates, reciprocal-rank fusion, and deterministic lexical reranking; FTS5 remains a fallback. All 1,581 cards in the three-source corpus have embeddings. On the same 20 carried-forward queries and 1,581-card snapshot, hybrid measured Recall@5 0.8750 / MRR@5 0.8167; FTS5-only measured 0.7250 / 0.7100. These labels were not independently re-reviewed for the expanded corpus, so this is an exploratory engineering comparison, not an independent benchmark. See `eval/retrieval/README.md` for the method and per-query results.

### What did the fine-tuning experiment show?

The team fine-tuned Qwen2.5-1.5B-Instruct using LLaMA-Factory QLoRA on Kaggle GPUs. The revised idea-isolated split contained 240 training rows and 60 evaluation rows. On those same 60 prompts, the base model abstained on every row. The fine-tuned model had 98.3% score coverage, 98.3% valid score schema, MAE 2.1186/5, 35.6% within one point, and 100% evidence-ID precision. One output failed schema validation. Inference cost was $0. The score accuracy is weak, so the fine-tuned model should not be presented as a production-ready scorer.

### Why was the split changed?

An audit found that the first split placed all three learning-dimension score-4 examples in evaluation and none in training. The split generator was changed to retain at least one training example for each observed dimension/score label while keeping ideas isolated between train and evaluation. The revised metrics are recorded separately from the first run.

### What did you test in Kubernetes?

The team observed all 12 project pods reach Ready in Minikube, restarted and rolled back the analyst deployment, and smoke-tested Calico egress policy: the gateway was blocked from external HTTPS while M5 reached the GitHub API. A low-activity `kubectl top` snapshot was captured; it is not a peak-load test.

### What does AgenticOps monitor?

M13 stores run traces and replay records, enforces per-run step/token/page/cost caps, tracks approval decisions, and exposes aggregate metrics and a two-window drift endpoint. The captured dashboard had one run, ten steps, zero recorded cost, zero errors, and too few samples for a meaningful drift assessment.

### What is still incomplete?

The retained corpus is 1,581 cards from Stack Overflow, GitHub, and Hacker News, meeting the volume/source target; all cards have embeddings. Product Hunt remains disabled. Jenkins main build #4 passed Push, Deploy to test, and Smoke. The M11 team-reviewed aggregate and merge-conflict evidence are recorded. The team reports around 30 hours each, split across Faizan's Kubernetes/Docker and Abdul's GitHub Actions/CI/CD work, and confirms FA/AM as manual signatures. Remaining work is final course-guide evidence verification and the final PDF check/submission. Optional nightly M11 evaluation needs the raw reviewed cases and baseline ConfigMap; this is distinct from the completed aggregate review. The report is exploratory where labels are carried forward and omits hosted-model comparison by team decision.

## Viva response checklist

- Say “implemented” for code paths and “measured” only for observed results.
- State the sample size and limitations with every metric.
- Explain why the evidence gate returns INSUFFICIENT EVIDENCE instead of forcing a score.
- Do not claim that weak fine-tuned scores improved model quality or that the 78-card pilot proves market demand.
- Keep credentials private; hosted model fallback was disabled and the comparison cost was $0.
