# Lease — ARA public browser completion

STATUS: RUNNING
AREA: cloudflare-control
DATE: 2026-12-07
COMMIT: 6eccce8d0e13d1b6e193f453a03a832aad217ed8
OWNER: Codex / Anthares
EXPIRATION: 30 minutes from acquisition

BASELINE_PROVEN: PR #2784 contains working bounded OCI transfer with live source and independent storage readback.
FAILED_AVOIDED: No production deployment, service restart or new paid service in this lease. Preserve personal browser profiles and current ARA writer.
SUCCESS_SIGNAL: Reviewable implementation for temporary protected credentials, owned headless sessions/CDP and MCP tool routing, with isolation/cleanup tests.
FAILURE_SIGNAL: Existing agent/runtime control conflict, missing service secret-administration path, or safety test failure.
TEST_VALIDITY: Deploy and external chat acceptance remain separately gated. Record precisely which layers are live-tested vs simulated.
