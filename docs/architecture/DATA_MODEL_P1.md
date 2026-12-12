# P1-C draft schema

Migration 0002 introduces nine version-scoped tables. All knowledge and courses are draft-only at DB level. The immutable filesystem manifest remains raw artifact authority; PostgreSQL stores the imported result and source locators. Repository APIs are local/trusted, not exposed over HTTP. Publication, RBAC, tenancy and review audit are P1-E/P9 work, not implemented.

```mermaid
erDiagram
 DOCUMENT_VERSIONS ||--o{ KNOWLEDGE_UNITS : contains
 DOCUMENT_VERSIONS ||--o{ COURSE_DOCUMENTS : linked
 COURSE_VERSIONS ||--o{ COURSE_DOCUMENTS : owns
 COURSE_VERSIONS ||--o{ SCENARIOS : defines
 SCENARIOS ||--o{ PROCEDURE_STEPS : contains
 PROCEDURE_STEPS ||--o{ STEP_PREREQUISITES : requires
 SCENARIOS ||--o{ COMMON_ERRORS : defines
 COMMON_ERRORS ||--o{ SCORING_RULES : maps
```

Composite foreign keys include course/version/scenario and document/version. Course-document membership also includes simulation_only; a synthetic course cannot silently link clinical content. Immutable version insertion uses PostgreSQL ON CONFLICT DO NOTHING, then compares canonical manifest/fixture hash. All rows for one import belong to the caller's transaction. Repository assumes validated in-process ingestion results; direct DB mutation is not a security boundary. No app endpoint accepts arbitrary manifests. Filesystem artifacts and DB transaction are not atomic across stores: failed DB writes can leave harmless unreferenced files. No automatic deletion. Historical schema_v1.py must remain frozen for reproducible migration.
