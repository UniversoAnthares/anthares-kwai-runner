# Lease — ARA public media transfer

STATUS: RUNNING
AREA: cloudflare-control
DATE: 2026-12-07
COMMIT: 4ed95b15fadd5fd79dec36cfcd80c035ce0827c8
OWNER: Codex / Anthares
EXPIRES: 2026-12-07T15:20:00Z

BASELINE_PROVEN: Draft #2784 ingests original Wikimedia media with SHA-256. Previous lease closed by #2785.
FAILED_AVOIDED: Keep the desktop, profile, shell and private network protections in place. No deployment under this lease.
SUCCESS_SIGNAL: Transfer and independent consumer readback of complete bytes with equal SHA-256, with an exact result and scope in the draft.
FAILURE_SIGNAL: Active conflict, missing authorized store, byte mismatch or inability to complete tests.
TEST_VALIDITY: No local media files; any real storage validation uses existing approved capacity and distinct QA objects.
