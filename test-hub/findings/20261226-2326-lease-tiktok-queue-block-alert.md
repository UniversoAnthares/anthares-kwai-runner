# TikTok CORTES quota-block and incident delivery lease
STATUS: RUNNING
AREA: tiktok
DATE: 2026-12-26
LEASE_OWNER: dot-tiktok-queue-alert-repair
START_UTC: 2026-12-26T23:26:00Z
EXPIRES_UTC: 2026-12-26T23:56:00Z
SCOPE: read-only queue diagnosis, move readiness gate before browser allocation, deduplicate P0 incident reporting, preserve publication fences.
BASELINE_PROVEN: run 51995882447 failed before publish; both pacing ingress 500 and upstream SQL 402; central incident comment capacity reached 2500. No independent authoritative queue proved.
FAILED_AVOIDED: no retry of uncertain posts, no upload, no paid upgrade, do not disable existing publisher or bypass safety gate.
SUCCESS_SIGNAL: static tests pass, unavailable queue prevents browser allocation and publication, repeat incident reports update one issue without adding duplicate comments.
FAILURE_SIGNAL: any test fail, stale ref, unverified queue, or runnable publisher after failed preflight.
TEST_VALIDITY: no production publication may be used as a test.
