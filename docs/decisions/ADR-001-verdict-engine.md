# ADR-001: Keep verdict decisions deterministic

Status: Accepted

Context: The assignment requires evidence-backed scores while the verdict itself must be repeatable and independent of language-model discretion.

Options: Let a model return the verdict; use fixed code rules over model-produced scores.

Decision: M11 applies gates, thresholds, confidence, and stability in ordinary code. Scorers cannot override it.

Why: Identical validated input can be replayed and audited, and gate/threshold behavior can be checked at boundaries.

Cost: Rules need explicit configuration and ongoing calibration against a separately labelled set.

AI use: Drafted by Codex; team review and rationale confirmation pending.
