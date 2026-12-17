# Implementation Plan: Active Session Logout

**Branch**: `003-user-logout` | **Date**: 2026-12-14 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/003-user-logout/spec.md`

## Summary

Add an authenticated, idempotent `DELETE /session` logout route that immediately and permanently revokes only the caller's active session credential (for guest, registered, or suspended identities) by recording a `revoked_at` timestamp on `session_credentials`, while preserving the underlying `Identity` and all owned activity (`IdentityCheckoutState`, `IdentityPurchaseHistoryEntry`) and leaving any sibling sessions untouched. Follow **TDD** (Red–Green–Refactor) and strict **API → service → repository → PostgreSQL** layering, and merge [contracts/openapi.yaml](./contracts/openapi.yaml) into repository-root `openapi.yaml` in the same change set.

## Technical Context

**Language/Version**: Python 3.15.2

**Primary Dependencies**: FastAPI (`>=0.115.0`), Pydantic v2 (`>=2.9.0`), SQLAlchemy 2.x (`>=2.0.36`), Alembic (`>=1.14.0`), `psycopg[binary]` (`>=3.2.0`), Uvicorn (`>=0.32.0`)

**Storage**: PostgreSQL 18.7 — add nullable `revoked_at` (`TIMESTAMPTZ`) column to existing `session_credentials` table via Alembic migration `005_add_session_revoked_at.py` (see [data-model.md](./data-model.md))

**Testing**: Pytest (`>=8.3.0`) + `httpx`; unit tests for `SessionService` with mocked repositories (`tests/unit/test_session_service.py`); integration tests against PostgreSQL test DB via `TEST_DATABASE_URL` (`tests/integration/`)

**Target Platform**: Linux server / Docker local development environment

**Project Type**: Web service (HTTP API)

**Performance Goals**: Single indexed lookup by `token_hash` + single PK conditional update; p95 < 200 ms on local PostgreSQL (consistent with `001-user-registration`)

**Constraints**: Thin routers; hashed opaque tokens only at rest; zero PII in session credentials; sync SQLAlchemy; atomic concurrency-safe revocation (`WHERE id = :id AND revoked_at IS NULL`); Spanish user-facing error messages; OpenAPI parity with root `openapi.yaml`

**Scale/Scope**: 1 column added to 1 existing table, 1 Alembic migration, 1 HTTP operation (`DELETE /session`), 1 service method (`SessionService.logout`) + 1 guard in `SessionService.resolve`, 3 user stories

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle / Constraint | Plan compliance |
|------------------------|-----------------|
| I. Test-Driven Development (NON-NEGOTIABLE) | Unit tests (mocked repositories) + integration tests (HTTP + PostgreSQL + concurrency + OpenAPI parity) written first per story P1 → P3; see [quickstart.md](./quickstart.md) |
| II. Layered Architecture with Service–Repository Pattern | Thin `DELETE /session` route handler → `SessionService.logout` / `resolve` → `SessionCredentialRepositoryProtocol` / `SqlAlchemySessionCredentialRepository` → PostgreSQL; zero SQL in routes or services |
| III. MVP-First Product Scope | Scoped strictly to single-session logout (`DELETE /session`); no multi-device revoke-all, no password/OTP sign-in, no account deletion |
| IV. Privacy and Minimal PII | Adds only `revoked_at` timestamp to hashed-token `session_credentials`; collects zero new PII; returns `204 No Content` with empty body |
| V. Legal Compliance and Acceptable Use | Suspended identities can revoke their device session without lifting `suspended_at` or exposing any profile/activity data; all other protected capabilities continue enforcing suspension/unauthenticated blocks |
| VI. OpenAPI Contract Parity | Feature contract in [contracts/openapi.yaml](./contracts/openapi.yaml); merged into root `openapi.yaml` in the same change set as implementation and verified against FastAPI `/docs` |
| Technical Stack Table | Python 3.15.2, FastAPI, OpenAPI 3.1 at root `openapi.yaml`, Pytest, Pydantic v2, PostgreSQL 18.7, SQLAlchemy 2.x, Spanish user-facing API messages |
| Accounts Compliance Checklist | Included below and in [quickstart.md](./quickstart.md) (acceptable use, data minimization, retention/deletion) |

**Pre-Phase 0 gate**: PASS — no violations or new dependencies required.

**Post-Phase 1 gate**: PASS — [research.md](./research.md), [data-model.md](./data-model.md), [contracts/openapi.yaml](./contracts/openapi.yaml), and [quickstart.md](./quickstart.md) satisfy all 6 Core Principles, Technical Constraints, and Development Workflow requirements with zero unjustified complexity.

## Accounts Compliance Checklist

- **Acceptable use**: Logout revokes only the caller's session credential and grants no platform capabilities. Suspended identities remain suspended (`identities.suspended_at` untouched) and cannot access any protected route (`403` while active, `401` once logged out).
- **Data minimization**: Only a single nullable UTC timestamp (`session_credentials.revoked_at`) is added. No raw tokens or PII are stored or returned.
- **Retention & deletion**: Underlying identities (guest and registered), email reservations, checkout state, and purchase history are preserved (`FR-005`, aligned with `001-user-registration` `FR-013`). Revoked `session_credentials` rows are retained in hashed form to support idempotent logout retries (`FR-007`) and remain clean candidates for any future session-cleanup policy (`WHERE revoked_at IS NOT NULL`).

## Project Structure

### Documentation (this feature)

```text
specs/003-user-logout/
├── plan.md              # This file (/speckit-plan command output)
├── research.md          # Phase 0 output (/speckit-plan command)
├── data-model.md        # Phase 1 output (/speckit-plan command)
├── quickstart.md        # Phase 1 output (/speckit-plan command)
├── contracts/
│   └── openapi.yaml     # Phase 1 output (merge into root openapi.yaml on implement)
├── checklists/
│   └── requirements.md  # Spec quality checklist
└── tasks.md             # Phase 2 output (/speckit-tasks command - NOT created by /speckit-plan)
```

### Source Code (repository root)

HTTP contract: merge `DELETE /session` from [contracts/openapi.yaml](./contracts/openapi.yaml) into `openapi.yaml` at repository root.

```text
openapi.yaml                                         # Merge DELETE /session & keep parity with /docs

alembic/versions/
└── 005_add_session_revoked_at.py                    # Add nullable revoked_at to session_credentials

src/app/
├── main.py                                          # Existing InvalidSessionError -> 401 Spanish handler (no change expected unless bumping app version with openapi.yaml)
├── api/
│   └── routes/
│       └── session.py                               # Add DELETE /session (204 / 401)
├── models/
│   └── identity.py                                  # Add revoked_at column to SessionCredential
├── repositories/
│   ├── protocols.py                                 # Extend SessionCredentialRepositoryProtocol (revoke + touch_last_used option)
│   └── session_credential_repository.py             # Conditional atomic revoke() + active-only last_used_at update
└── services/
    └── session_service.py                           # Add logout(raw_token); reject revoked credentials in resolve(raw_token)

tests/
├── unit/
│   └── test_session_service.py                      # Update existing mocks (revoked_at=None) + add resolve(revoked) & logout() tests
└── integration/
    └── test_identity_api.py                         # Add end-to-end logout, idempotency, suspended logout, multi-session, concurrency, and OpenAPI parity tests (or dedicated test_session_logout_api.py)
```

**Structure Decision**: Extend the existing single-package FastAPI backend under `src/app/` and existing Alembic/Pytest directories without introducing new packages, services, or external dependencies.

## Complexity Tracking

*(empty — no constitution violations requiring justification)*
