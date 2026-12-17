# Data Model: Active Session Logout

**Feature**: `003-user-logout` | **Date**: 2026-12-14

Builds on the existing identity and session schema from `specs/001-user-registration/data-model.md`. Only `session_credentials` is modified; `identities`, `identity_checkout_states`, and `identity_purchase_history_entries` are unchanged.

## Entity: SessionCredential (updated)

Opaque bearer session binding to a single `Identity`. Gains a nullable revocation timestamp to distinguish active sessions from ended (logged-out) sessions.

| Field (logical) | Storage column | Type | Rules |
|-----------------|----------------|------|--------|
| Identifier | `id` | `UUID`, PK | Generated at insert (`uuid4`) |
| Identity FK | `identity_id` | `UUID`, FK → `identities.id`, NOT NULL | `ON DELETE RESTRICT`; indexed |
| Token hash | `token_hash` | `VARCHAR(64)`, NOT NULL, UNIQUE | SHA-256 hex digest of issued opaque token |
| Created at | `created_at` | `TIMESTAMPTZ`, NOT NULL | Server default `now()` |
| Last used at | `last_used_at` | `TIMESTAMPTZ`, NULL | Updated on active session resolution only; never updated for revoked sessions or logout |
| **Revoked at *(new)*** | **`revoked_at`** | **`TIMESTAMPTZ`, NULL** | **`NULL` = active; non-`NULL` = permanently ended (UTC timestamp of first logout)** |

### Validation & Invariants

- **Single-session isolation (`FR-004`)**: Revoking one `SessionCredential` sets `revoked_at` only on that row (`WHERE id = :id AND revoked_at IS NULL`); sibling `SessionCredential` rows for the same `identity_id` remain untouched.
- **Permanent invalidation (`FR-003`)**: Once `revoked_at` is non-`NULL`, it is never cleared or overwritten. A credential cannot transition back from `revoked` to `active`.
- **Idempotency (`FR-007`, `FR-011`)**: Logout of a known row where `revoked_at IS NOT NULL` is a no-op success and preserves the original `revoked_at` value.
- **Identity & activity preservation (`FR-005`)**: Revoking a `SessionCredential` never deletes or mutates `identities`, `identity_checkout_states`, or `identity_purchase_history_entries`.
- **Suspension independence on logout (`FR-009`)**: `SessionCredential.revoked_at` can be set regardless of `identities.suspended_at`; `identities.suspended_at` is never modified by logout.

## Entity: Identity (unchanged)

Included for relationship reference. Not altered by migration `005_add_session_revoked_at`.

- Holds `id`, `registration_status` (`guest` | `registered`), `email` (nullable, unique case-insensitively), `suspended_at` (nullable), `created_at`, `updated_at`.
- Remains intact after any or all of its `SessionCredential` rows are revoked.

## State Transitions (SessionCredential)

```text
[none]
  -- POST /session (no bearer) --> [active: revoked_at IS NULL]

[active: revoked_at IS NULL]
  -- Protected route or POST /session (active identity) --> [active] (200/201, last_used_at updated)
  -- Protected route or POST /session (suspended identity) --> [active] (403, identity remains suspended)
  -- DELETE /session (guest, registered, or suspended identity) --> [revoked: revoked_at IS NOT NULL] (204)

[revoked: revoked_at IS NOT NULL]
  -- DELETE /session --> [revoked] (204, idempotent no-op; revoked_at unchanged)
  -- Protected route or POST /session --> [revoked] (401, last_used_at unchanged)
```

## Database Migration

- **Revision**: `005_add_session_revoked_at`
- **Down revision**: `004_drop_identity_phone`
- **Upgrade**: `ALTER TABLE session_credentials ADD COLUMN revoked_at TIMESTAMPTZ NULL;`
- **Downgrade**: `ALTER TABLE session_credentials DROP COLUMN revoked_at;`
- **Indexes**: Existing PK on `id`, unique index on `token_hash`, and index on `identity_id` are sufficient; no new index needed.

## Relationships

```text
Identity (1) --- (*) SessionCredential [active: revoked_at IS NULL | revoked: revoked_at IS NOT NULL]
Identity (1) --- (0..1) IdentityCheckoutState
Identity (1) --- (*) IdentityPurchaseHistoryEntry
```

## Mapping to Layers

| Layer | Responsibility |
|-------|----------------|
| API (`src/app/api/routes/session.py`) | `DELETE /session` thin handler: require bearer header via `HTTPBearer(auto_error=False)`, raise `InvalidSessionError` if absent/blank, invoke `SessionService.logout(raw_token)`, return `204`. |
| Service (`src/app/services/session_service.py`) | `logout(raw_token)`: hash token, lookup credential without bumping `last_used_at`, raise `InvalidSessionError` if unknown, call `credentials.revoke(...)` if `revoked_at is None`, return cleanly if already revoked. `resolve(raw_token)`: reject (`InvalidSessionError`) if `credential is None or credential.revoked_at is not None` before checking `identity.suspended_at`. |
| Repository (`src/app/repositories/protocols.py`, `src/app/repositories/session_credential_repository.py`) | Extend `SessionCredentialRepositoryProtocol` with `revoke(credential_id, when)` (atomic conditional `UPDATE ... WHERE id = :id AND revoked_at IS NULL`) and guard `last_used_at` updates in `get_by_hash` to active credentials only (with `touch_last_used: bool = True`). |
| ORM (`src/app/models/identity.py`) | Add `revoked_at: Mapped[datetime | None]` column to `SessionCredential`. |
