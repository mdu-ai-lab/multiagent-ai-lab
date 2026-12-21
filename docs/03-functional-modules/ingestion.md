# Module: Ingestion

| Field | Value |
|---|---|
| Purpose | Specification of the ingestion module |
| Status | Proposed |
| Last updated | 2026-12-21 |
| Source of truth | [WORK_PLAN.md](../WORK_PLAN.md) v1.10 |
| Related documents | [Modules index](../03-functional-modules/README.md), [Traceability](../12-project-management/requirements-traceability.md) |

> Implementation status: see docs/WORK_PLAN.md, section 1 (current state). Test results are in docs/HANDOVER.md.

| Item | Detail |
|---|---|
| Purpose | Turn uploaded files into structured elements and page images |
| Actors | Member, worker |
| Functional requirements | FR-ING-001 to FR-ING-006 |
| Business rules | BR-VER-001 |
| Planned files | jobs.py, worker.py and versioning.py (3.1). parse.py (3.2) |
| Models and tools | Docling, OCR engine (chosen in 3.3) |
| Data entities | User, collection, document, document version, element, job |
| API endpoints | POST /v1/documents, GET /v1/documents, DELETE /v1/documents/{document_id}, GET /v1/jobs/{job_id} (see the [endpoint catalog](../06-api/endpoint-catalog.md)) |
| Input validation | 50 MB max (MRAG_MAX_UPLOAD_MB), checked before and while the file arrives. The file type check by content and the 1,000 page limit come with parsing (3.2) (NFR-SEC-004) |
| Expected outputs | Elements with page, heading path and box. Page images |
| Error conditions | Unsupported type, parse failure, OCR failure, crash mid-job |
| Events and notifications | Job status changes |
| Security considerations | Malicious files, hidden instructions in text |
| Testing requirements | Parse each type, kill-and-resume, duplicate and version tests |
| Acceptance criteria | AT-3.1 to AT-3.5 |
| Plan and paper references | Phase 3 [Chakravorty, Sec 7.3.1, p. 22]; [Journal, Sec 4.1, p. 9] |
| Permissions | See [role permission matrix](../02-users-and-permissions/role-permission-matrix.md) |
| Current implementation status | Partly implemented: upload, versions, duplicates, delete, the job queue and the worker (3.1). Parsing, OCR and records come in 3.2 to 3.4 |
| Known gaps | The worker command and real parsing come in 3.2. Failure reasons from the worker are English only until 3.2 |
