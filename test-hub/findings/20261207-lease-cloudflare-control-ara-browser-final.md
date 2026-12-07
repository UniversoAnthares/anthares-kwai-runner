# Lease — ARA public browser finalization

STATUS: RUNNING
AREA: cloudflare-control
DATE: 2026-12-07
COMMIT: cf59ce5f82dc1763b91b9768326c8e042e86729e
OWNER: Codex / Anthares
EXPIRATION: 30 minutes after merge

BASELINE_PROVEN: PR #2784 has public media acquisition/OCI transfer and MCP catalog source changes. Live OCI test and readback were completed in previous lease.
FAILED_AVOIDED: No destructive changes to production agent, personal profiles, or shared services. No paid capacity.
SUCCESS_SIGNAL: Protected persistent OCI config, owned isolated browser/CDP job implementation and testable MCP operations added to PR #2784.
FAILURE_SIGNAL: Missing safe secret provisioning contract or browser runtime, unexpected service ownership, failing isolation tests.
TEST_VALIDITY: Any production activation remains behind approved PR and official deployment process. Deployment itself needs independent MCP verification.
