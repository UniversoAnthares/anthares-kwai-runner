# Kwai MEmu transport recovery and queue preflight lease
STATUS: CLOSED_PARTIAL
AREA: kwai-login
DATE: 2026-12-26
LEASE_OWNER: dot-kwai-priority-repair
START_UTC: 2026-12-26T23:43:00Z
EXPIRES_UTC: 2026-12-27T00:13:00Z
SCOPE: isolate competing recoveries, recover existing MEmu4 transport and verify account without publishing; gate device recovery on the canonical queue in daemon.
BASELINE_PROVEN: owner confirms authenticated MEmu session and disconnected physical device; two daemon recovery loops timeout; MEmu ADB offline/absent; canonical queue stats 503; local ACK records terminal, no worker or device lock at inspection.
FAILED_AVOIDED: no blind repeated start/reconnect, no app data reset, no account switch, no uncertain requeue, no alternate backend or paid service.
SUCCESS_SIGNAL: both daemon processes honor queue preflight or serialized maintenance fence; one existing launcher recovery yields real running VM/ADB/boot and read-only account proof.
FAILURE_SIGNAL: active upload/lock, transport still offline, or queue unavailable; no publish.

RESULT: 2026-12-26T23:55Z; queue-first guard and shared device lock implemented in PR #2832, merged 909f3a2e82df9059166a49852f8be34346e45807; invariant CI run 52027323693 success. Local candidate SHA256 54aa0164f0204f54bc149ca2f21826a937567ca5616ebdd4cab1d2464fb8d815, four offline cases passed. Both daemon accounts restarted (PIDs 4856/11432) and independently logged QUEUE_BLOCKED reason=queue_backend_unavailable no_publication_attempted=1; maintenance owner marker removed, task running. Existing interactive launcher timed out (code 3), official MEmuManage startvm MEmu_4 --type headless succeeded at 23:52:24 UTC, VM running but guest ADB remains offline on both existing 5037/5038 paths; guest boot and account authentication not proven. Restored original 5037 primary connection, no data reset, no posting, no uncertain replay. Queue backend Neon quota reset expected 2027-01-01T00:00Z; monitor recovery without spending. No competing daemon recoveries during outage; no new work lease.
