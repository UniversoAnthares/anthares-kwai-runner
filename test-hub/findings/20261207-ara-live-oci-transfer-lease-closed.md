# ARA real OCI transfer verification

STATUS: PROVEN
AREA: cloudflare-control
DATE: 2026-12-07
COMMIT: 6eccce8d0e13d1b6e193f453a03a832aad217ed8
SUPERSEDES: 20261207-lease-cloudflare-control-ara-oci-live-qa.md

The lease is closed. Two temporary read/write OCI PARs were created for the dedicated prefix with listing denied. Go transfer and independent Python readback matched both original SHA-256 values listed in draft #2784, for 6,794,079 and 9,500,335 bytes respectively. Both QA objects were deleted and both temporary PARs revoked. No secret URLs were recorded. The evidence covers live storage only. Persistent service provisioning, MCP consumers and production cutover remain pending.
