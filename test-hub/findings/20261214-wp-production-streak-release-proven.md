# WordPress release promotion and streak fix
STATUS: PARTIAL
AREA: wordpress
DATE: 2026-12-14
LEASE_CLOSED: test-hub/findings/20261214-lease-wp-production-sync.md
RUN: none
JOB: f708e3a4fc152a8733e4f563be6f88a8
COMMIT: f75ebb562f0a3c29100c587bd91926fc218cad53

## Verified production deployment
Native cron runs every five minutes; the old release gate intentionally matched site-production and approved SHA fcc2e3af2873f44c565d574c17add477ca7d070e (14 November). On 14 December main was ahead by 172 commits, with 118 already installed, 59 pending and 5 divergent plugin files. Promoted only the streak notice via release candidate f75ebb562f0a3c29100c587bd91926fc218cad53; WordPress PR #437 merged with ancestry into main bcb7a44e5d2e0edebf57b1f203834eecaa11dc81 and no tree changes relative to previous main. Production ref fast-forward and approved SHA CAS checked. Host PHP lint PASS. At 21:10:39 UTC WP_SAFE_SYNC=PASS applied=1 conflicts=0. Live blob fd872282fc20bb31684e5610d4b77933284d8d70 confirmed twice. Authenticated visual rendering not verified.

## Remaining automation
An hourly promotion supervision task was created; future scheduled execution remains unverified. It preserves approval gate and only promotes explicitly requested, validated changes; no blanket production release. 58 pending files and 5 conflicts remain from original comparison; CORTES Facebook cap 10 live vs 15 main deliberately untouched, other conflicts Studio docs/tests. No PC storage or changes to publishers, no paid services. Native cron is not the failure cause. Full backlog reconciliation remains pending.
