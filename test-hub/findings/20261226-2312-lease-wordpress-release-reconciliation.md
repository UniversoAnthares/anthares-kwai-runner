# WordPress production reconciliation lease
STATUS: RUNNING
AREA: wordpress
DATE: 2026-12-26
LEASE_OWNER: dot-wp-release-reconcile-20261226
SCOPE: align approved operational configuration with current live behavior, validate and reconcile production release under existing approval gate; preserve publishers, live data and independent histories.
START_UTC: 2026-12-26T23:12:00Z
EXPIRES_UTC: 2026-12-26T23:42:00Z
BASELINE: existing release gate retained; canonical GitHub and live file comparison completed read-only.
VALIDATION: explicit user-approved operational value, scoped diff, lint, QA manifest and runtime proof; stop on conflicts, stale base or failing gate. No blanket overwrite.
