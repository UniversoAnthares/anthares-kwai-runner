# Lease — single Short upload: As referências à crucificação

STATUS: RUNNING
AREA: youtube-publish / continuation of PR #2794 by same holder
OWNER: ChatGPT / Anthares
EXPIRATION: 30 minutes after merge
BASELINE_PROVEN: calendar audit 48174739621 scanned 1348 videos; 15 Dec 2026 free; eight existing Old Man and the Sea Shorts verified; owner explicitly authorized only the additional Crucifixion Short. Source OCI object shorts-v2/08-referencias-a-crucificacao.mp4 sha256 97a06f5c0a86361c22dfa756ee28448d73c8c7ea547c9bd151aaccfd1d2348d5.
SCOPE: one cloud-only isolated workflow using existing official YouTube publisher and existing OAuth secrets; exact-object short-lived OCI read grant passed as unique private repository secret; remove grant and secret after terminal state. No main or production deployment. Serialize publication, recheck identity/calendar and duplicate, no retries on uncertain effect.
SUCCESS_SIGNAL: exact YouTube ID with owner channel UCFULP5E-7_hKIv5jdBcba9g, private scheduled publishAt 2026-12-15T13:00:00Z verified by API. Preserve eight originals.
FAILURE_SIGNAL: quota, authorization denial, conflict, duplicate, incomplete verification. Cancel/reconcile, no retries after insert begins.
