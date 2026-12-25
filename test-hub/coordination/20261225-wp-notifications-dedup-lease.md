# Lease — notificações WordPress
OWNER: ChatGPT / WP_NOTIF_20261225_1621
STATUS: ACTIVE — validation and deployment resumed
START: 2026-12-25 16:21 America/Campo_Grande
TARGET: UniversoAnthares/anthares-wordpress
BASE: 3789b32c9b94a07674a01ef838cb44a8b34a6d37
SCOPE: anthares-pix-sales/includes/31-notificacoes.php, 65-leitura-beta.php and relevant existing regression test only. Preserve unrelated systems and historical notifications. GitHub canonical; GitLab main divergent b94147e36262ce406002db54e58f8ba1955c944e, matching notification target blob 6754fe0835a0ccac66ce573003e91469bc272589. Governance version 223433740e807a90. No PC staging. No direct production mutation until QA.

END: 2026-12-25
RESULT: Confirmed live notification module blob 6754fe0835a0ccac66ce573003e91469bc272589; two real records 29 seconds apart for same post, provisional and published permalink. Theme creates draft with approved=0; weekly uses pending=0; beta route initializes approval and emits submission hook. Root cause confirmed. GitHub WordPress draft PR #445 at a38b3810051a0104b9305f3022f454a964f10636 contains central key/lock, deferred state and regression tests. No production writes or historical deletion. WinRemote shell lock busy with other tasks; CI no runs returned. Do not promote without syntax/behavior/SQL migration and live verification; live beta file diverges from GitHub, preserve it. Generic events without explicit stable IDs still require producer migration for complete idempotency.

RESUMED: 2026-12-25, user explicitly requested deployment. PR WordPress #445 head a38b3810051a0104b9305f3022f454a964f10636, main 3789b32c9b94a07674a01ef838cb44a8b34a6d37. Production target blob confirmed unchanged. Scope: validate, merge through normal gates, deploy only verified target, reconcile data safely. Governance 223433740e807a90.
