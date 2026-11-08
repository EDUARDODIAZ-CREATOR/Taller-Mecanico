---
name: backend-documentation
description: Document FastAPI backend modules, API contracts, SQLite persistence, authorization, auditing, and backend test evidence in this workshop-management repository. Use when creating or updating backend-facing project documentation; do not use for frontend-only documentation or implementation work.
---

# Backend Documentation

Produce documentation that is traceable to the actual FastAPI code and useful to
the next contributor. Write in Spanish unless the requester specifies otherwise.

## Scope and source of truth

Before documenting a backend change, read `plan.md`, the relevant routes in
`backend/app/main.py`, the involved domain module in `backend/app/`, and the
corresponding tests in `backend/tests/`. Treat these sources as authoritative;
do not describe planned endpoints or assumptions as implemented behavior.

Use the following repository conventions:

- `main.py` contains route registration, database initialization, migrations,
  and shared dependencies such as the current user and active branch.
- Domain modules such as `accounts.py`, `client_registration.py`, `vehicles.py`,
  and `workshops.py` own Pydantic DTOs, facade logic, observers, and audit events.
- SQLite is the current persistence layer. Document migrations, unique indexes,
  nullable relationships, or local upload paths only when the code proves them.

## Documenting a backend capability

For each changed write flow, record only the facts needed to use and maintain it:

1. Endpoint method and path, relevant request shape, response outcome, and
   meaningful status codes.
2. Authorization rule: eligible roles and active-branch isolation.
3. Validation and duplicate rules enforced by Pydantic or the persistence layer.
4. Audit event: action, actor, affected entity, timestamp, and relevant detail.
5. Verification evidence: exact test command and its observed result.

Prefer compact tables for endpoint contracts and bullet lists for rules. Preserve
identifiers exactly (`PUT /vehicles/{vehicle_id}`, `UPDATE`, `StaffUser`), but
explain surrounding behavior in plain Spanish.

## Synchronization rules

- Update `plan.md` after a completed scope with delivered behavior and tests.
- Update `README.md` only when local setup, runtime commands, or public usage
  change.
- Update `diagramas/README.md` when an Archify diagram is added or an existing
  diagram changes meaning; the diagram must be regenerated separately.
- Keep the documentation in `spec/` versioned. Increment its version whenever
  its guidance changes.
- Verify relative Markdown links after editing. Do not claim runtime behavior or
  test success without executing or receiving evidence for it.

## Boundaries

This skill documents backend behavior; it does not authorize code changes,
database mutations, service restarts, or front-end documentation work. When a
documented API affects Vue, state the contract and defer component details to
the frontend documentation skill.
