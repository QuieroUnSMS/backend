# Quickstart: Validate Active Session Logout

**Feature**: `003-user-logout` | **Date**: 2026-12-14

End-to-end validation guide against [spec.md](./spec.md), [data-model.md](./data-model.md), and [contracts/openapi.yaml](./contracts/openapi.yaml) (merged into repository-root [openapi.yaml](../../openapi.yaml) during implementation).

## Prerequisites

- Python 3.15.2 (`uv` environment synced)
- PostgreSQL 18.7 running locally (`docker compose up -d db`)
- `DATABASE_URL` and `TEST_DATABASE_URL` configured per [README.md](../../README.md)

## Setup (after implementation)

```bash
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --app-dir src
```

## TDD Workflow

Follow Red–Green–Refactor per user story P1 → P3 in [spec.md](./spec.md):

1. Write failing unit tests in `tests/unit/test_session_service.py` (update existing mock credential fixtures to set `revoked_at=None`; add tests for `resolve()` rejecting revoked credentials and `logout()` covering active, already-revoked idempotent, unknown token, and suspended identity).
2. Write failing integration tests in `tests/integration/test_identity_api.py` (or `tests/integration/test_session_logout_api.py`) covering US1–US3, multi-session isolation, fresh post-logout session bootstrap, concurrent logout safety, and OpenAPI contract parity.
3. Implement migration (`alembic/versions/005_add_session_revoked_at.py`), ORM column, repository protocol/implementation, `SessionService.logout` & `resolve` guard, and `DELETE /session` route.
4. Merge [contracts/openapi.yaml](./contracts/openapi.yaml) into root [openapi.yaml](../../openapi.yaml) in the same change set and verify `/docs` parity.

## Run Tests

```bash
uv run pytest tests/unit -q
export TEST_DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/quierounsms_test
uv run pytest tests/integration -q
```

## Manual Acceptance Scenarios (curl)

Set `TOKEN` from step 1 (`session_token`) and pass `Authorization: Bearer $TOKEN` where indicated.

| Step | Story | Action | Expected |
|------|-------|--------|----------|
| 1 | US1 | `POST /session` (no auth) | `201`, `session_token` (`TOKEN`), `guest` identity |
| 2 | US1 | `PUT /me/checkout-state` `{"state":{"step":"payment"}}` + `POST /me/purchase-history` `{"summary":"Order 1"}` | `200` and `201` |
| 3 | US1 | `POST /me/registration` `{"email":"logout-test@example.com"}` | `200`, `registered` |
| 4 | US1 | `DELETE /session` with `Bearer $TOKEN` | `204 No Content` |
| 5 | US1 | `GET /me`, `GET /me/checkout-state`, `GET /me/purchase-history`, `POST /me/registration`, `POST /session` with `Bearer $TOKEN` | `401` (`"Sesión no válida o ausente"`) on every call |
| 6 | US2 | `POST /session` (no auth) | `201`, brand-new `guest` identity with new `TOKEN_2`; `GET /me/purchase-history` returns `[]` |
| 7 | US1 | `POST /me/registration` with `Bearer $TOKEN_2` and `"logout-test@example.com"` | `409`, confirming prior registered identity & email reservation were preserved |
| 8 | US1 | `DELETE /session` with `Bearer $TOKEN_2` (guest logout) then `GET /me` with `Bearer $TOKEN_2` | `204`, then `401` |
| 9 | US3 | `DELETE /session` again with already-logged-out `Bearer $TOKEN` | `204` (idempotent retry); `GET /me` still `401` |
| 10 | US3 | `DELETE /session` with no header, malformed header, or unknown token | `401` (`"Sesión no válida o ausente"`) |
| 11 | US3 | Suspend an active identity in DB fixture, then `DELETE /session` with its bearer | `204`; identity remains `suspended_at IS NOT NULL`; subsequent `GET /me` returns `401` |
| 12 | US1 | Identity with two active session credentials (`A` and `B`): `DELETE /session` with `A` | `204`; `GET /me` with `A` returns `401`, `GET /me` with `B` still returns `200` and preserved checkout/history |

## Success Criteria Mapping

| ID | Validation |
|----|------------|
| SC-001 | Steps 4, 5, 8, 11 (immediate zero-grace-window rejection across guest, registered, and suspended sessions) |
| SC-002 | Steps 7, 11, 12 (identity, email uniqueness, suspension status, checkout state, and purchase history preserved) |
| SC-003 | Steps 9, 10 (idempotent `204` on already-logged-out token; `401` on missing/malformed/unknown credentials) |
| SC-004 | Step 6 (fresh isolated guest session after logout) |
| SC-005 | Steps 4, 8 (single `DELETE /session` action with immediate confirmation) |

## Accounts Compliance Checklist

- **Acceptable use**: Suspended identities may revoke their active session (`DELETE /session` → `204`) without lifting `identities.suspended_at` or exposing any profile/activity data; all protected operations continue denying access (`403` while active, `401` once revoked).
- **Data minimization**: Adds only a nullable `revoked_at` timestamp to `session_credentials`; collects zero new PII and returns `204 No Content` with an empty body.
- **Retention & deletion**: Preserves underlying identities (guest and registered) and owned activity (`FR-005`, consistent with `001-user-registration` `FR-013`). Revoked `session_credentials` rows store only hashed tokens and timestamps (no raw tokens or PII) to support idempotent logout retries (`FR-007`).
