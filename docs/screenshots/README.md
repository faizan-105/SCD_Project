# Required screenshots

Save original screenshots in this directory. Use the filenames below and add the matching one-line caption to the report. Capture the actual project and CI/cluster state; do not recreate or edit a screenshot to imply a result that did not occur. Keep credentials, tokens, passwords, and personal data out of frame.

| File | Capture | Caption to use in report |
|---|---|---|
| `01-protected-main-pr.png` | GitHub main branch protection and a pull request with required checks | `Protected main requires the configured checks and a teammate review before merge.` |
| `02-merge-conflict-pr.png` | The intentional merge-conflict pull request and its resolution | `The team resolved the planned merge conflict in a reviewed pull request.` |
| `03-github-actions-green.png` | Successful GitHub Actions checks | `GitHub Actions completed the required checks successfully.` |
| `04-github-actions-failing.png` | A real failing GitHub Actions run | `GitHub Actions blocked this change after a required check failed.` |
| `05-jenkins-green.png` | Successful Jenkins delivery/evaluation run | `Jenkins completed the configured delivery stages successfully.` |
| `06-jenkins-failing.png` | A real failing Jenkins run | `Jenkins stopped promotion after the failing stage.` |
| `07-kubernetes-pods.png` | `kubectl get pods -n idea-validator` showing the deployed workloads ready | `All required project workloads reached Ready state in Minikube.` |
| `08-rollout-rollback.png` | A deployment rollout followed by a rollback | `The team demonstrated a rollout and restored the previous version with rollback.` |
| `09-network-policy.png` | External request blocked from a non-M5 pod and successful from M5 | `The cluster policy blocked external egress outside M5 and allowed the M5 request.` |
| `10-profile-discover-live.png` | Profile, Discover results, and the retained live agent/tool/spend trace | `The signed-in profile drives discovery while the UI records agent activity and spend as the run proceeds.` |
| `11-verdict-challenge-whatif.png` | Verdict card, evidence links, challenge result, and version 2 | `The verdict exposes its evidence and challenge review, then records an applied what-if as version 2.` |
| `12-insufficient-evidence.png` | An input that produces INSUFFICIENT_EVIDENCE with missing gate reasons | `The system abstained and identified the missing evidence required for a verdict.` |
| `13-trace-dashboard-drift.png` | Agent trace, AgenticOps dashboard, and drift report | `AgenticOps shows the validation trace, aggregate metrics, and the drift window sample requirement.` |
| `14-retrieval-evaluation.png` | Retrieval results and reviewed Recall@5/MRR output | `The corpus-specific M6 pilot measured Recall@5 0.9000 and MRR@5 0.8167.` |
| `15-finetuning-comparison.png` | Revised base and fine-tuned model comparison on the same 60 hand-checked evaluation rows; hosted model omitted because no zero-cost provider was verified | `The base model abstained on all rows; fine-tuning achieved 98.3% score coverage, MAE 2.1186, and 35.6% within one point. One output failed schema validation. Hosted evaluation was omitted to avoid cost.` |

Before submission, confirm every file exists, its caption matches the observed state, and no screenshot exposes credentials. The report body is limited to 10 pages; place the screenshots after the report body as the assignment specifies.
