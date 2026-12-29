# Cycle 3 R1-B — Presenter, receipt, and GUI acknowledgement review

This is stage B of one independent Codex review (R1), not a separate review cycle. Follow the master assignment in `PROMPT_CODEX_AUTONOMOUS_PLATFORM_CYCLE3_R1_REVIEW.md` first. Review only; do not edit code, tests, documentation, or reports.

## Immutable target
- Repository: `2255845/atm`
- Implementation commit: `73406b2d81fae7aae478b33d3884ca44431ae998`
- Expected baseline: `1244b2b1457f0b0612eb329e4edf19f1770d077d`
- T1 report commit: `3704c1672c97306348a8ef767edcb79f9a5b5b7d`
- Review the exact implementation tree. If branch ancestry changes unexpectedly, stop.

## Scope
Review R2-02/R2-03 across `app/atm_app/presenter.py`, `gui.py`, `store.py`, and all related tests.

Trace the entire report lifecycle from persisted operation records through Presenter, Surface rendering, receipt issuance, Store validation, acknowledgement commit, and UI unlock.

Verify:
1. A receipt is bound to the exact report content and exact final operation identities, not merely caller-provided text or reusable tokens.
2. Receipts cannot be replayed after a later presentation, another report, another operation set, or a new window/session.
3. Changing text and restoring it, hiding/showing the window, replacing the Surface, partial rendering, refresh failure, and exceptions at each render step cannot create a stale or false acknowledgement.
4. Store independently validates the persisted operation state and receipt identity inside the correct transaction.
5. In-memory state changes and GUI unlock happen only after successful durable COMMIT.
6. Partial startup rendering leaves the UI safely locked and pending operations unacknowledged.
7. An ordinary application path cannot obtain or misuse Presenter/receipt capabilities in a way that defeats the intended contract.
8. The implementation does not claim that a receipt proves a human actually saw, read, or understood the report.

For each check, identify the exact function and branch. Examine adversarial sequences as application-level misuse tests, but do not claim protection against arbitrary hostile code running in the same process unless the code actually provides such a boundary.

Provide minimal synthetic reproductions for defects and identify missing tests. Separate a correctness defect from a limitation of what software can prove.

## Stage output
Keep findings and evidence for the final consolidated R1 report. Do not publish a separate review verdict or modify repository files. After completing this stage, continue to R1-C as directed by the master assignment.
