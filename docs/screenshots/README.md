# Required screenshots

Save original screenshots in this directory. Use the filenames below and add the matching one-line caption to the report. Capture the actual project and CI/cluster state; do not recreate or edit a screenshot to imply a result that did not occur. Keep credentials, tokens, passwords, and personal data out of frame.

| File | Capture | Caption to use in report |
|---|---|---|
| `01-protected-main-pr.png` | Active `main` ruleset requiring a pull request, one approval, quality, and all 12 Docker checks | `The active main ruleset requires a pull request, one approval, the quality check, and all 12 Docker checks.` |
| `02-merge-conflict-pr.png` | Abdul's PR showing the genuine conflict with `main`; the team reports it was resolved and merged afterward | `The second documentation PR conflicted with the first on the same line; the team resolved and merged it after review.` |
| `03-github-actions-green.png` | Successful GitHub Actions checks | `GitHub Actions completed the required checks successfully.` |
| `04-github-actions-failing.png` | PR check run #2; all 12 Docker matrix jobs failed because `aquasecurity/trivy-action@0.24.0` could not be resolved; quality passed | `This earlier CI run failed because the pinned Trivy action version could not be resolved; the quality job passed. The action reference was corrected before the successful run.` |
| `05-jenkins-green.png` | Successful Jenkins feature-branch checks and local image build | `Jenkins passed the checks and built all 12 local images; main-only push, deployment, smoke, and nightly stages were skipped on this feature branch.` |
| `06-jenkins-failing.png` | Jenkins multibranch build #2, failed during Build and tag; its console log reports `scripts/build_images.sh: Permission denied` (exit 126) | `Jenkins build #2 passed Checks but failed at Build and tag because the image script lacked execute permission; promotion stages were skipped.` |
| `07-kubernetes-pods.png` | `kubectl get pods -n idea-validator` showing the deployed workloads ready | `All required project workloads reached Ready state in Minikube.` |
| `08-rollout-rollback.png` | A deployment rollout followed by a rollback | `The team demonstrated a rollout and restored the previous version with rollback.` |
| `09-network-policy.png` | External request blocked from a non-M5 pod and successful from M5 | `The cluster policy blocked external egress outside M5 and allowed the M5 request.` |
| `10-profile-discover-live.png` | Profile, Discover results, and the retained live agent/tool/spend trace | `The signed-in profile drives discovery while the UI records agent activity and spend as the run proceeds.` |
| `11-verdict-challenge-whatif.png` | Verdict card, evidence links, challenge result, and version 2 | `The verdict exposes its evidence and challenge review, then records an applied what-if as version 2.` |
| `12-insufficient-evidence.png` | An input that produces INSUFFICIENT_EVIDENCE with missing gate reasons | `The system abstained and identified the missing evidence required for a verdict.` |
| `13-trace-dashboard-drift.png` | Agent trace, AgenticOps dashboard, and drift report | `AgenticOps shows the validation trace, aggregate metrics, and the drift window sample requirement.` |
| `14-retrieval-evaluation.png` | Historical 78-card retrieval pilot results | `The earlier 78-card M6 pilot measured Recall@5 0.9000 and MRR@5 0.8167; the expanded-corpus comparison is reported separately in Section 4.` |
| `15-finetuning-comparison.png` | Revised base and fine-tuned model comparison on the same 60 hand-checked evaluation rows; hosted model omitted because no zero-cost provider was verified | `The base model abstained on all rows; fine-tuning achieved 98.3% score coverage, MAE 2.1186, and 35.6% within one point. One output failed schema validation. Hosted evaluation was omitted to avoid cost.` |
| `16-jenkins-main-release.png` | Jenkins main build #4 stage view | `Jenkins main build #4 pushed the 12 images, deployed to Minikube, and passed Smoke; the nightly M11 evaluation skipped because the raw-case ConfigMap is absent.` |

Before submission, confirm every file exists, its caption matches the observed state, and no screenshot exposes credentials. The report body is limited to 10 pages; place the screenshots after the report body as the assignment specifies.
