# Lease — ARA live OCI media QA

STATUS: RUNNING
AREA: cloudflare-control
DATE: 2026-12-07
COMMIT: df592197566a4651c4e7bd69c271d3384143868f
OWNER: Codex / Anthares
EXPIRATION: 30 minutes from merge

BASELINE_PROVEN: #2787 closed the simulated provider test. The authorized existing tenancy can read the private bucket and list PAR metadata.
FAILED_AVOIDED: No new service or paid capacity, no credential exposure, no agent restart or production cutover under this lease.
SUCCESS_SIGNAL: Separate prefix-scoped read/write PARs with no listing; full photo and video round trips with independent byte and hash checks; cleanup of owned QA resources.
FAILURE_SIGNAL: Unsupported permission, unexpected scope, quota, checksum mismatch or unverified cleanup.
TEST_VALIDITY: Current authorized identity, existing bucket, and actual Oracle endpoint. A live storage test is distinct from deployment and consumer MCP acceptance.
