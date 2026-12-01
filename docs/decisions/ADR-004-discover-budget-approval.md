# ADR-004: Require consent before potentially paid Discover scoring

**Status:** Proposed for team review
**Date:** 2026-12-01

## Context

Discover may assess up to three evidence-backed candidates. Each assessment fans out to six rubric calls. Ollama is the default scorer, but M10 can use the hosted fallback when local scoring fails. The user needs to see the maximum configured fallback budget and decide before those calls start.

## Options

1. Start the work immediately and report spend afterward.
2. Ask for consent whenever the maximum projected per-run cap exceeds a configured threshold.
3. Disable hosted fallback and require local scoring only.

## Decision

Use option 2. M1 first retrieves and displays the matching candidate names and source labels. If the candidate count multiplied by `MAX_RUN_COST_USD` exceeds `APPROVAL_COST_THRESHOLD_USD`, M1 creates a user-owned approval request and waits for an explicit approve or decline decision. The request expires after 15 minutes and cannot be replayed. Decisions are appended to M13's approval log; the dashboard reports requested, approved, declined, and expired counts. The default per-run cap is `$0.05`, and the default approval threshold is `$0.025`.

The user-visible amount is a worst-case ceiling based on the configured per-run budget, not a prediction of the final invoice. Ollama-only scoring costs `$0`; hosted fallback usage is traced. If a run reaches a token, page, step, or cost cap, that run stops rather than resuming automatically.

## Consequences

Users make a cost decision before hosted fallback can occur. The approval request stores the search query and candidate IDs, not full card text, while pending; it clears both when a decision is handled. The gateway and AgenticOps cost settings must stay aligned. Team review must confirm the cap and threshold before the final demonstration.

## AI use

Drafted by Codex; team to review the cost ceiling, TTL, and consent wording.
