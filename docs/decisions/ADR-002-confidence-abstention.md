# ADR-002: Abstain when evidence or confidence is insufficient

Status: Accepted

Context: A guessed verdict on thin evidence is misleading.

Options: Always return a directional verdict; return INSUFFICIENT_EVIDENCE when the evidence gate or confidence floor fails.

Decision: Require three independent sources on two platforms, cited evidence for each dimension, and confidence of at least 0.5.

Why: The output makes missing support visible and keeps the engine inside the project specification.

Cost: Early runs may abstain until source coverage improves.

AI use: Drafted by Codex; team review pending.
