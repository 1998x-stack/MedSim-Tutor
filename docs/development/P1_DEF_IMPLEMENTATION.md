# P1-D/E/F candidate

P1-B/C baseline 24d2b4d passed push #20 and PR #21 (56 tests). P0 local Ollama/Compose still NOT RUN. Development remains stacked on PR #2.

## D: real data onboarding

Hand hygiene course template references NHC WS/T 313-2019 and Open RN Nursing Skills 2e. Official standard announcement: https://wsbz.nhc.gov.cn/wsbzw/article/7/2019/12/40288ad46ec42b1e016ec42da1470001.html ; effective 2020-06-01. Open RN is a comparison source, not automatically part of the Chinese normative curriculum. No original medical material or fabricated clinical steps/rules included. Verify rights, save authorized local files, inspect extraction and bind actual evidence before authoring a medical course. The template is a backlog contract, not a loadable course.

General import CLI adds --persist-db to store draft documents and spans transactionally after filesystem import. Use exact origin URL, real acquisition date, and new version for edits. No external download is automatic.

## E: synthetic-only publication

Separate release and audit tables in migration 0003; existing draft constraints and historical migration 0002 remain intact. LocalAuthority is trusted in-process configuration, not real authentication. Submit by author, independent reviewer approve/reject, independent publisher publish; revoke/archive terminal. Revision checks, row locks, frozen snapshot digest, audit events. Rejected versions require a new course version. Export is exact course/version, synthetic scope only, published only; revoked/archived releases export nothing. Real medical publication is hard-blocked in DB and service until qualified teacher identity, licensing and review workflow are available. Do not expose this local service to untrusted HTTP callers. Direct DB administrators remain trusted. Previously exported snapshots require downstream invalidation/recheck before use; P2 must implement that contract.

## F: evaluation

50 authored synthetic engineering cases, not 50 clinical cases. Evidence selectors are resolved against exact source version, raw digest and exact source lines. Refusal and exam-policy cases expect no evidence disclosure. Golden data does not enter the knowledge corpus. The holdout is a small development fixture, not an independent blinded clinical benchmark. No LLM evaluated yet.

## Gate

P1 real-data gate (two authorized documents parsed and manually checked) and medical review remain BLOCKED; P1-G UI pending. Tests must validate actual PostgreSQL state transitions, permission failures and retrieval export filters. Never claim production RBAC, medical safety, or a completed P1 gate.
