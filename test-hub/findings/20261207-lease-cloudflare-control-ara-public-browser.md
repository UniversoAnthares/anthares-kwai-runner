# Lease request — ARA public browser

STATUS: RUNNING
AREA: cloudflare-control
DATE: 2026-12-07
COMMIT: 27f55ebacb5b6a6ad311c45892c3aa3189aa8c0a
OWNER: Codex / Anthares
EXPIRATION: 30 minutes after acquisition on main; reacquire if scope or baseline changes.

## BASELINE_PROVEN
The live MCP catalog lacks public browser tools. The shell filter rejects quoted launch-shaped text before execution.

## FAILED_AVOIDED
Keep the shell policy, desktop isolation, and authenticated profiles intact.

## SUCCESS_SIGNAL
A dedicated branch with a reviewable public-browser implementation and focused tests.

## FAILURE_SIGNAL
Conflicting lease, rejected repository write, or failing contract test.

## TEST_VALIDITY
Production cutover requires approved code and separate coordination. Reconcile current HEAD and active leases immediately after acquisition.
