# Lease — notificações WordPress
OWNER: ChatGPT / WP_NOTIF_20261225_1621
STATUS: CLOSED — DEPLOYED AND VERIFIED
START: 2026-12-25 16:21 America/Campo_Grande
TARGET: UniversoAnthares/anthares-wordpress
BASE: 3789b32c9b94a07674a01ef838cb44a8b34a6d37
SCOPE: anthares-pix-sales/includes/31-notificacoes.php, 65-leitura-beta.php and relevant existing regression test only. Preserve unrelated systems and historical notifications. GitHub canonical; GitLab main divergent b94147e36262ce406002db54e58f8ba1955c944e, matching notification target blob 6754fe0835a0ccac66ce573003e91469bc272589. Governance version 223433740e807a90. No PC staging. No direct production mutation until QA.

END: 2026-12-25
RESULT: Confirmed live notification module blob 6754fe0835a0ccac66ce573003e91469bc272589; two real records 29 seconds apart for same post, provisional and published permalink. Theme creates draft with approved=0; weekly uses pending=0; beta route initializes approval and emits submission hook. Root cause confirmed. GitHub WordPress draft PR #445 at a38b3810051a0104b9305f3022f454a964f10636 contains central key/lock, deferred state and regression tests. No production writes or historical deletion. WinRemote shell lock busy with other tasks; CI no runs returned. Do not promote without syntax/behavior/SQL migration and live verification; live beta file diverges from GitHub, preserve it. Generic events without explicit stable IDs still require producer migration for complete idempotency.

RESUMED: 2026-12-25, user explicitly requested deployment. PR WordPress #445 head a38b3810051a0104b9305f3022f454a964f10636, main 3789b32c9b94a07674a01ef838cb44a8b34a6d37. Production target blob confirmed unchanged. Scope: validate, merge through normal gates, deploy only verified target, reconcile data safely. Governance 223433740e807a90.

END RESUMED: 2026-12-25
RESULT: DEPLOYED AND VERIFIED. WordPress PR #445 merged 8fd95e1d07c02bc6941bb8eedaf3bb5be6c7670a. Live blob fb4f84ed3fff83b44a4fb88d9d3ab0b6f13928fa; schema 4; unique index user_evento(user_id,evento_chave). PHP lint and 18 backend regression checks passed; MariaDB 12 isolated checks passed; manifest 800/800; account contract zero critical. Broad QA baseline and final both report same 3 unrelated critical, 26 warnings, 4 info. Four provably false historical rejections backed up and removed, all four approvals preserved; final 1691 rows, zero duplicate event-key groups, home and account HTTP 200. Backup private on Hostinger; QA worktrees removed. Scope limitation: exact universal event dedup for legacy chat, financial and other repeatable producers still requires stable producer IDs; no claim of universal coverage beyond module and audited story flows.
