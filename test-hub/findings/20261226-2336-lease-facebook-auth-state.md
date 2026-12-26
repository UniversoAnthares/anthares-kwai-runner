# Facebook CORTES authorization-state reconciliation
STATUS: RUNNING
AREA: wordpress
DATE: 2026-12-26
LEASE_OWNER: dot-facebook-auth-state
START_UTC: 2026-12-26T23:36:00Z
EXPIRES_UTC: 2026-12-27T00:06:00Z
SCOPE: ensure existing expired-token handling is invoked when the initial page credential fails with confirmed Meta code 190; preserve all enabled flags, publication guards and account identity.
BASELINE_PROVEN: live read-only identity request returned error 190 subcode 463 while stored operational status remained ready. Three authorized dedicated profiles redirected to the login page.
FAILED_AVOIDED: no token exposure, no replacement credential without authorized login, no publication or upload, no changes to cap or queue.
SUCCESS_SIGNAL: scoped code lint and mocked expired/valid/other-error paths, release gate retained, verified expired status without changing enabled flags.
