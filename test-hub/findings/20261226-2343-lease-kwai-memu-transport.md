# Kwai MEmu transport recovery and queue preflight lease
STATUS: RUNNING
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
