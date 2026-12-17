# Research: Active Session Logout

**Feature**: `003-user-logout` | **Date**: 2026-12-14

## 1. HTTP route, method, and status code

- **Decision**: Expose `DELETE /session` (`operationId: logoutSession`, tag `session`, security `bearerAuth`) returning **204 No Content** on success and **401 Unauthorized** (`ErrorDetail`, Spanish `detail: "Sesión no válida o ausente"`) when the bearer token is missing, malformed, or unknown.
- **Rationale**:
  - Matches the strict resource-oriented REST convention already established in root `openapi.yaml` (`POST /session`, `POST /me/registration`, `GET`/`PUT /me/checkout-state`, `GET`/`POST /me/purchase-history` — no action verbs in URIs).
  - HTTP `DELETE` is formally idempotent (RFC 9110 §9.2.2), aligning directly with clarified `FR-007` and `FR-011` (repeated and concurrent logouts of an already-ended session succeed cleanly).
  - `204 No Content` confirms termination in a single action with zero risk of leaking identity fields or internal state (`FR-012`), while `401` reuses the existing Spanish `InvalidSessionError` handler in `src/app/main.py`.
- **Alternatives considered**:
  - `POST /session/logout` — rejected because existing routes avoid action verbs in URLs and `POST` does not convey idempotent resource termination as naturally as `DELETE /session`.
  - `200 OK` with a JSON confirmation message (e.g., `{"detail": "Sesión cerrada"}`) — rejected because `204 No Content` is the standard FastAPI/REST response for `DELETE`, requires no extra response schema, and prevents payload drift while keeping Spanish messages on all error responses.

## 2. Persistence of session revocation (soft-revocation vs. row deletion)

- **Decision**: Add nullable `revoked_at: TIMESTAMPTZ` column to `session_credentials` (Alembic migration `005_add_session_revoked_at.py`, `down_revision = "004_drop_identity_phone"`). Active sessions have `revoked_at IS NULL`; ended sessions have `revoked_at IS NOT NULL`.
- **Rationale**:
  - Required by clarified `FR-007` and `FR-008`: to succeed idempotently (`204`) on repeated logout of an already-ended token while still rejecting unknown/fabricated tokens (`401`), the database MUST retain a record that the token hash was previously issued and revoked.
  - Preserves zero-downtime backward compatibility: all existing rows default to `revoked_at = NULL` (active).
  - Stores zero PII (only `token_hash` and timestamps) and leaves `identities`, `identity_checkout_states`, and `identity_purchase_history_entries` untouched (`FR-005`).
- **Alternatives considered**:
  - Hard `DELETE` from `session_credentials` — rejected because an already-logged-out token would become indistinguishable from an unknown token, breaking idempotent repeated logout (`FR-007`).
  - Separate `revoked_session_tokens` denylist table — rejected as unnecessary duplication since `session_credentials` already stores the unique `token_hash` per session.

## 3. Repository & concurrency semantics

- **Decision**:
  - Update `SqlAlchemySessionCredentialRepository.get_by_hash(token_hash)` so it updates `last_used_at` **only** when `credential.revoked_at is None` (or expose an explicit read without side effects for logout, e.g., `get_by_hash(token_hash, *, touch_last_used: bool = True)` so `resolve()` updates `last_used_at` only for active sessions and `logout()` never bumps `last_used_at`).
  - Add `revoke(credential_id: uuid.UUID, when: datetime) -> None` to `SessionCredentialRepositoryProtocol` and `SqlAlchemySessionCredentialRepository`, implemented with an atomic conditional update:
    `UPDATE session_credentials SET revoked_at = :when WHERE id = :id AND revoked_at IS NULL`.
- **Rationale**:
  - Guaranteeing `WHERE id = :id AND revoked_at IS NULL` ensures concurrent logout requests (`FR-011`) serialize cleanly at the PostgreSQL row lock, never overwrite the original revocation timestamp, never fail with a conflict error, and return `204` idempotently.
  - Scoping strictly by the credential's `id` guarantees single-session logout (`FR-004`): other `session_credentials` rows for the same `identity_id` remain active (`revoked_at IS NULL`).
  - Keeping `SessionService.logout(raw_token)` operating exclusively through repository protocols preserves Constitution Principle II (layered service–repository architecture) and straightforward unit testing with mocked repositories.
- **Alternatives considered**:
  - ORM read-modify-write (`credential.revoked_at = when; session.commit()`) without a `WHERE revoked_at IS NULL` guard — rejected because concurrent requests could overwrite the original `revoked_at` timestamp.
  - `SELECT ... FOR UPDATE` on every logout — unnecessary when a conditional `UPDATE ... WHERE revoked_at IS NULL` achieves atomic idempotency in a single statement.

## 4. Session resolution & suspended identity behavior

- **Decision**:
  - In `SessionService.resolve(raw_token)`: check `if credential is None or credential.revoked_at is not None: raise InvalidSessionError()` **before** loading the identity or checking `identity.suspended_at`.
  - In `SessionService.logout(raw_token)`: hash `raw_token`, fetch credential without touching `last_used_at`; if `None`, raise `InvalidSessionError`; if `credential.revoked_at is None`, call `self._credentials.revoke(credential.id, datetime.now(timezone.utc))`; if already revoked, return immediately. Do **not** check `identity.suspended_at` and do **not** return identity data.
  - In `DELETE /session` route handler: extract bearer via `HTTPBearer(auto_error=False)`; if missing or blank, raise `InvalidSessionError`; otherwise call `service.logout(credentials.credentials)` and return `Response(status_code=204)`. Do **not** depend on `get_current_identity`.
- **Rationale**:
  - Directly satisfies `FR-006` (revoked credentials fail with `401` on all protected routes and `POST /session`, even if the underlying identity is suspended, without leaking suspension status on a revoked token).
  - Directly satisfies `FR-009` (suspended identities can still log out and revoke their device session, while `identities.suspended_at` remains untouched).
  - Keeps route handler thin (`API → SessionService → SessionCredentialRepository`) per Constitution Principle II.
- **Alternatives considered**:
  - Reusing `get_current_identity` on `DELETE /session` — rejected because it rejects suspended identities with `403` (violating `FR-009`) and rejects already-revoked tokens with `401` (violating `FR-007`).

## 5. Indexing & existing test suite impact

- **Decision**:
  - No new index is required on `session_credentials.revoked_at`; all runtime queries look up by the existing unique index on `token_hash` or primary key `id`.
  - Existing unit tests in `tests/unit/test_session_service.py` construct `MagicMock(identity_id=guest.id)` for credentials. Because `MagicMock().revoked_at` evaluates to a truthy child `MagicMock` (not `None`), those existing fixtures must explicitly specify `revoked_at=None` when updating `SessionService.resolve` under TDD.
- **Rationale**: Avoids unnecessary index write overhead on `session_credentials` and prevents false-negative unit test failures when adding the `revoked_at is not None` guard in `SessionService.resolve`.
- **Alternatives considered**: Adding a partial index on `(token_hash) WHERE revoked_at IS NULL` — unnecessary because `token_hash` is already unique and logout needs to find both active and already-revoked rows by `token_hash`.

## 6. OpenAPI contract parity

- **Decision**: Author the feature contract delta in `specs/003-user-logout/contracts/openapi.yaml` during Phase 1, and merge `DELETE /session` (plus updated `401` description on `POST /session` and protected paths where appropriate) into repository-root `openapi.yaml` in the same change set as implementation, verified by a contract parity test comparing `app.openapi()` paths/methods/status codes against root `openapi.yaml`.
- **Rationale**: Satisfies Constitution Principle VI (OpenAPI Contract Parity) and prevents drift between FastAPI `/docs` and committed `openapi.yaml`.

## Resolved clarifications

All Technical Context fields in [plan.md](./plan.md) are resolved; no outstanding `NEEDS CLARIFICATION` items remain.
