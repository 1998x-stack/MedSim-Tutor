# P1 数据与课程

依赖：P0 Gate。任务：来源 manifest（URL、版本、许可、sha256）、下载或手工导入、PDF/HTML/Markdown 解析、表格与章节定位、文档版本/知识单元/课程/场景/步骤/错误/规则模型、审核发布、首批 50 golden cases、最小课程浏览 UI。

实施：先构建原创合成 fixture 及不可发布真实资料导入流程；原始文件 immutable，解析结果可重建，稳定 ID 与 provenance；发布要求明确审核身份及版本。只有审核通过的课程可进入正式医学知识库。没有教师时仅测试合成演示路径。下载限制、错误文档、扫描表格失败、重复导入、版本回滚需覆盖。外部资料不提交原文。

Gate：至少 2 份真实来源本地解析并人工抽查，50–100 知识单元目标；50 条评测案例区分合成与教师审核；未审核过滤通过，所有证据定位有效。无教师则医学发布 Gate BLOCKED。

## Implementation contract (planning only)

| Work package | Deliverable | Acceptance evidence |
|---|---|---|
| P1-A | Source manifest and immutable import | SHA256, byte size, original filename, license state, acquisition date; duplicate import idempotent |
| P1-B | Parser adapters (PDF/HTML/Markdown) | Stable source spans, page/heading/paragraph identifiers, table preservation; unsupported scan explicitly flagged |
| P1-C | Domain schema and migration | Course, scenario, step, error, rule, document/version, knowledge unit, review/publish relation; foreign keys and version isolation |
| P1-D | Synthetic course fixture | One fictional nonclinical simulator lesson with authored steps, error codes and scoring; explicit simulation_only |
| P1-E | Review and publication | Draft → reviewed → published → archived; server-side authorization; unpublished or revoked content excluded from retrieval |
| P1-F | Golden dataset | 50 cases with expected behavior and evidence IDs; synthetic separated from teacher-reviewed; frozen holdout |
| P1-G | Course browser | Read-only course/source UI, status and citation location visible; no unreviewed medical answer generation |

### Source contract
Required fields: source_id, version, canonical_url, acquired_at, sha256, media_type, byte_size, license_status, redistribution_status, local_path, language. Never store credentials in URL. Source paths must be within configured root; reject traversal and symlinks escaping root. Imported files are untrusted; no execution or unrestricted network access by parser. A source manifest entry is not permission to download or redistribute.

### Knowledge contract
knowledge_id, document_version_id, source_locator (page/section/paragraph), verbatim_content or approved transformation, content_hash, course_id, knowledge_type, review_status. Published revision immutable; edits create new version; evidence IDs must map back to frozen source. Draft/retired documents cannot enter active index. Explicit simulated fixtures use separate collection and labels.

### Gate split
Engineering Gate: synthetic fixtures and import/provenance/authorization tests. Real-data Gate: at least two authorized sources parsed and manually audited. Medical publication Gate: qualified teacher approval per course/version; blocked without review. None are claimed complete by this planning document.
