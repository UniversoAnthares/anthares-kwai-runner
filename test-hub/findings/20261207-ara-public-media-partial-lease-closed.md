# ARA public browser implementation checkpoint

STATUS: PARTIAL
AREA: cloudflare-control
DATE: 2026-12-07
COMMIT: 0df5b359591f1adf23dabaeaadd2a13eda3b7723
SUPERSEDES: 20261207-lease-cloudflare-control-ara-public-browser.md

Lease closed as partial. [Draft implementation #2784](https://github.com/UniversoAnthares/anthares-kwai-runner/pull/2784) contains the gated Windows acquisition checksum. Five focused Go tests passed. The real original Wikimedia Commons Poe PNG was 6,794,079 bytes; the Go result matched a separate Node HTTPS read at SHA-256 574f0ec36b0399af9ca7a91ef043a938a91bba4732d6f26c1733fa9f1dfe86d6. Three general Windows tests failed on both this branch and the base in this environment.

Browser Hub, CDP, MCP integration and external storage verification remain pending. No production cutover. Reacquire the lease before the next shared mutation.
