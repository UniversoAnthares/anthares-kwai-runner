# Notificações WordPress — correção em produção
STATUS: PROVEN
AREA: wordpress
DATE: 2026-12-25
RUN: https://github.com/UniversoAnthares/anthares-wordpress/pull/445
JOB: WP_NOTIF_20261225_1621
COMMIT: 8fd95e1d07c02bc6941bb8eedaf3bb5be6c7670a
SUPERSEDES: none

## Resultado e evidência
END RESUMED: 2026-12-25
RESULT: DEPLOYED AND VERIFIED. WordPress PR #445 merged 8fd95e1d07c02bc6941bb8eedaf3bb5be6c7670a. Live blob fb4f84ed3fff83b44a4fb88d9d3ab0b6f13928fa; schema 4; unique index user_evento(user_id,evento_chave). PHP lint and 18 backend regression checks passed; MariaDB 12 isolated checks passed; manifest 800/800; account contract zero critical. Broad QA baseline and final both report same 3 unrelated critical, 26 warnings, 4 info. Four provably false historical rejections backed up and removed, all four approvals preserved; final 1691 rows, zero duplicate event-key groups, home and account HTTP 200. Backup private on Hostinger; QA worktrees removed. Scope limitation: exact universal event dedup for legacy chat, financial and other repeatable producers still requires stable producer IDs; no claim of universal coverage beyond module and audited story flows.

## Consequência
Preservar a chave de evento por usuário e a distinção entre inicialização/decisão. Verificar os IDs estáveis de produtores repetíveis antes de declarar deduplicação universal. Nunca apagar histórico legítimo por mera coincidência textual. Não repetir a limpeza histórica sem conciliação.
