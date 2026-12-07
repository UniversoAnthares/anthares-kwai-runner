# ARA external media transfer checkpoint

STATUS: PARTIAL
AREA: cloudflare-control
DATE: 2026-12-07
COMMIT: 5294623f6a9adf3b6bf21eebd821fea56fdbcdd3
SUPERSEDES: 20261207-lease-cloudflare-control-ara-public-media-transfer.md

Draft #2784 implements bounded, credential-scoped OCI transfer, conditional creation and SHA-256 verification on readback. Go build and focused tests passed. Complete original Wikimedia PNG and WebM bytes were fetched over HTTPS, transferred to a simulated endpoint, and verified on readback. Independent source hashes and byte sizes are recorded in the draft. No real OCI write was attempted. ARA job c2450e6f04d59d646016a0305ae04b92 found neither dedicated OCI prefix configured. Browser Hub, CDP, MCP, live provider and independent consumer acceptance are pending. Lease closed; reacquire before further shared mutation.
